import asyncio
import json
import os
import uuid

import httpx
from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from google.genai.errors import APIError

from .ai.gemini_client import run_chat_turn
from .core.auth import identity
from .core.config import ROOT
from .models.schemas import ChatRequest
from .routing.navigation import legacy, preview, revise, suggestions

app = FastAPI()


@app.get("/")
def home():
    return FileResponse(ROOT / "tools" / "test.html")


# Allow the temporary test UI to communicate with FastAPI
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv(
        "FRONTEND_ORIGINS",
        "http://localhost:5173,http://localhost:8080,http://localhost:3000",
    ).split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/api/chat")
@app.post("/chat")
async def chat(req: ChatRequest, uid: str = Depends(identity)):
    if req.revision:
        plan = req.revision.plan
        try:
            days = plan["days"]
            if not 1 <= len(days) <= 15:
                raise ValueError
            for day in days:
                if not 1 <= len(day["stops"]) <= 30:
                    raise ValueError
            for p in [plan["origin"], *(s for d in days for s in d["stops"])]:
                if not (-90 <= p["lat"] <= 90 and -180 <= p["lon"] <= 180):
                    raise ValueError
        except (KeyError, TypeError, ValueError):
            raise HTTPException(422, "Invalid itinerary")

    if req.stream:
        return StreamingResponse(events(req), media_type="application/x-ndjson")
    return await process(req)


async def events(req):
    queue = asyncio.Queue()

    async def run():
        try:
            queue.put_nowait(
                await process(req, lambda status: queue.put_nowait({"status": status}))
            )
        except (
            APIError,
            httpx.HTTPError,
            TimeoutError,
            ValueError,
            KeyError,
            TypeError,
            IndexError,
        ):
            queue.put_nowait({"error": "Planning failed or timed out. Please retry."})

    task = asyncio.create_task(run())
    task.add_done_callback(
        lambda _: queue.put_nowait({"error": "Planner interrupted. Please retry."})
    )
    try:
        while True:
            item = await queue.get()
            yield json.dumps(item) + "\n"
            if "status" not in item:
                break
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)


async def process(req, progress=None):
    conversation_id = req.conversation_id or str(uuid.uuid4())
    history = [m.model_dump() for m in req.history if m.role in ("user", "assistant")]

    if req.revision:
        try:
            delta = None
            if req.revision.action == "suggest":
                return {
                    "conversation_id": conversation_id,
                    "reply": "",
                    "places": await suggestions(req.revision),
                }
            if req.revision.action in {"replace", "add"}:
                plan, delta = await preview(req.revision)
            else:
                plan = await revise(req.revision)
        except (ValueError, KeyError, IndexError, TypeError, httpx.HTTPError):
            raise HTTPException(
                422, "Could not verify this change. Try a more specific place."
            )
        return {
            "conversation_id": conversation_id,
            "reply": legacy(plan),
            "delta": delta,
            "itinerary": plan,
        }

    history = history + [{"role": "user", "content": req.message}]

    updated = await asyncio.wait_for(run_chat_turn(history, progress), timeout=75)

    # Get the latest assistant response.
    # This prevents raw tool results from being returned.
    reply = ""

    for message in reversed(updated):
        if message.get("role") == "assistant":
            content = message.get("content")

            if content:
                reply = content
                break

    return {
        "conversation_id": conversation_id,
        "reply": reply,
        "itinerary": updated[-1].get("itinerary"),
    }
