import asyncio
import json
import os
import re

import httpx
from google import genai
from google.genai import types
from google.genai.errors import APIError

from ..ai.tools import (
    tool_geocode,
    tool_get_route_summary,
    tool_get_traffic_delta,
    tool_search_pois,
)
from ..places.preferences import food_rank, prefers_veg
from ..routing.navigation import finish_available, legacy, recovery_days
from .prompts import SYSTEM_PROMPT

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

if not GEMINI_API_KEY:
    raise RuntimeError("GEMINI_API_KEY is missing from the .env file.")

MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

client = genai.Client(api_key=GEMINI_API_KEY)


FUNCTION_DECLARATIONS = [
    types.FunctionDeclaration(
        name="geocode_place",
        description=(
            "Convert a place name into latitude and longitude "
            "coordinates. Use this only when a location needs "
            "to be resolved."
        ),
        parameters_json_schema={
            "type": "object",
            "properties": {
                "place_name": {
                    "type": "string",
                    "description": (
                        "Exact place, address, hotel, landmark, or location name."
                    ),
                }
            },
            "required": ["place_name"],
        },
    ),
    types.FunctionDeclaration(
        name="get_route_summary",
        description=(
            "Get the driving distance, driving duration, "
            "origin and destination coordinates, Google Maps "
            "route URL, recommended number of breaks, and "
            "break options sampled along the actual driving "
            "route. Break options contain fuel, food and "
            "washroom POIs."
        ),
        parameters_json_schema={
            "type": "object",
            "properties": {
                "via_names": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Every required via location in user order, empty if none.",
                },
                "origin_name": {
                    "type": "string",
                    "description": ("Exact starting location provided by the user."),
                },
                "destination_name": {
                    "type": "string",
                    "description": ("Exact destination provided by the user."),
                },
            },
            "required": [
                "origin_name",
                "destination_name",
            ],
        },
    ),
    types.FunctionDeclaration(
        name="get_traffic_delta",
        description=(
            "Get live traffic-adjusted driving duration and "
            "delay between two named places. Use this only "
            "after the main route has been established."
        ),
        parameters_json_schema={
            "type": "object",
            "properties": {
                "origin_name": {
                    "type": "string",
                },
                "destination_name": {
                    "type": "string",
                },
            },
            "required": [
                "origin_name",
                "destination_name",
            ],
        },
    ),
    types.FunctionDeclaration(
        name="search_pois",
        description=(
            "Find nearby points of interest around a coordinate. "
            "Each POI result includes a Google Maps URL. "
            "kind must be fuel, foods, accomodations, or toilets."
        ),
        parameters_json_schema={
            "type": "object",
            "properties": {
                "lat": {
                    "type": "number",
                },
                "lon": {
                    "type": "number",
                },
                "kind": {
                    "type": "string",
                    "enum": [
                        "fuel",
                        "foods",
                        "accomodations",
                        "interesting_places",
                        "toilets",
                    ],
                },
                "radius_m": {
                    "type": "integer",
                },
            },
            "required": [
                "lat",
                "lon",
                "kind",
            ],
        },
    ),
]


FUNCTION_DECLARATIONS.append(
    types.FunctionDeclaration(
        name="finish_trip",
        description="Build navigation from verified stops, in driving order.",
        parameters_json_schema={
            "type": "object",
            "required": ["days"],
            "properties": {
                "days": {
                    "type": "array",
                    "items": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "required": ["kind", "name"],
                            "properties": {
                                "kind": {
                                    "type": "string",
                                    "enum": [
                                        "OVERNIGHT",
                                        "LUNCH",
                                        "FUEL",
                                        "WASHROOM",
                                        "OPTIONAL",
                                    ],
                                },
                                "name": {"type": "string"},
                            },
                        },
                    },
                }
            },
        },
    )
)

TOOLS = [types.Tool(function_declarations=FUNCTION_DECLARATIONS)]


# =========================================================
# TOOL EXECUTION
# =========================================================


async def execute_tool(function_name: str, arguments: dict):

    try:
        if function_name == "geocode_place":
            return await tool_geocode(arguments["place_name"])

        if function_name == "get_route_summary":
            return await tool_get_route_summary(
                arguments["origin_name"],
                arguments["destination_name"],
                arguments.get("via_names", []),
            )

        if function_name == "get_traffic_delta":
            return await tool_get_traffic_delta(
                arguments["origin_name"],
                arguments["destination_name"],
            )

        if function_name == "search_pois":
            return await tool_search_pois(
                arguments["lat"],
                arguments["lon"],
                arguments["kind"],
                arguments.get("radius_m", 5000),
            )

        return {"error": f"Unknown tool: {function_name}"}

    except (httpx.HTTPError, ValueError, TypeError, KeyError, IndexError):
        return {"error": "Place or service unavailable. Ask for clarification."}


# =========================================================
# CONVERT HISTORY
# =========================================================


def convert_history(messages: list):

    contents = []

    for message in messages:
        role = message.get("role")

        content = message.get("content")

        if role == "system":
            continue

        if role == "user" and content:
            contents.append(
                types.Content(
                    role="user",
                    parts=[types.Part.from_text(text=content)],
                )
            )

        elif role == "assistant" and content:
            contents.append(
                types.Content(
                    role="model",
                    parts=[types.Part.from_text(text=content)],
                )
            )

    return contents


# =========================================================
# MAIN CHAT LOOP
# =========================================================


def missing_via(text, names):
    # Catch omitted or reordered literal "via X, Y" clauses before routing.
    match = re.search(
        r"\bvia\s+(.+?)(?=[.!?;\n]|\s+(?:for|with|in|on|to|by|from|and then|and stop)\b|$)",
        text,
        re.IGNORECASE,
    )
    if not match:
        return False
    clause = re.split(
        r",\s*(?=(?:\d|one |two |three |with |for |prefer |avoid |no |please |I ))",
        match[1],
        flags=re.IGNORECASE,
    )[0]
    words = [
        x.strip().casefold() for x in re.split(r",|\band\b|→", clause) if x.strip()
    ]
    it = iter(names)
    return any(
        not any(
            word in name.casefold() or (len(name) > 2 and name.casefold() in word)
            for name in it
        )
        for word in words
    )


async def run_chat_turn(messages, progress=None):
    contents = convert_history(messages)
    config = types.GenerateContentConfig(
        system_instruction=SYSTEM_PROMPT, tools=TOOLS, temperature=0.2
    )
    summary = None
    places = []
    cache = {}
    answer = "Route planning didn’t finish. Please retry in a moment."
    for _ in range(6):
        try:
            async with asyncio.timeout(15 if summary else 35):
                if progress:
                    stream = await client.aio.models.generate_content_stream(
                        model=MODEL, contents=contents, config=config
                    )
                    collected = []
                    prose = ""
                    async for chunk in stream:
                        if not chunk.candidates or not chunk.candidates[0].content:
                            continue
                        for part in chunk.candidates[0].content.parts or []:
                            collected.append(part)
                            if part.text and not part.thought and not summary:
                                prose += part.text
                                progress(prose)
                    response = types.GenerateContentResponse(
                        candidates=[
                            types.Candidate(
                                content=types.Content(role="model", parts=collected)
                            )
                        ]
                    )
                else:
                    response = await client.aio.models.generate_content(
                        model=MODEL, contents=contents, config=config
                    )
        except (APIError, httpx.HTTPError, TimeoutError):
            if not summary:
                raise
            break
        if not response.function_calls:
            if response.text and (not summary or "?" in response.text):
                answer = response.text
            break
        contents.append(response.candidates[0].content)
        parts = []
        for call in response.function_calls:
            args = dict(call.args or {})
            if call.name == "finish_trip":
                if summary:
                    try:
                        plan = await finish_available(
                            summary, args["days"], places, messages[-1]["content"]
                        )
                        return [
                            *messages,
                            {
                                "role": "assistant",
                                "content": legacy(plan),
                                "itinerary": plan,
                            },
                        ]
                    except (
                        ValueError,
                        KeyError,
                        IndexError,
                        TypeError,
                        httpx.HTTPError,
                    ):
                        answer = (
                            "I found the route but couldn't verify the selected stops."
                        )
                result = {
                    "error": "Use OPTIONAL for vias. Use a separate verified foods POI for LUNCH. Check exact names and overnight endpoints."
                }
            elif call.name == "get_route_summary" and missing_via(
                messages[-1]["content"], args.get("via_names", [])
            ):
                summary = None
                result = {"error": "Include every via from the user in order."}
            else:
                if progress:
                    progress(
                        "Finding stops…"
                        if call.name == "search_pois"
                        else "Checking your route…"
                    )
                key = json.dumps([call.name, args], sort_keys=True)
                if (
                    summary
                    and call.name == "search_pois"
                    and args.get("kind") == "toilets"
                    and not any(g["washroom_options"] for g in summary["break_options"])
                ):
                    cache[key] = {
                        "error": "No mapped washrooms along route. Finish now without WASHROOM."
                    }
                if key not in cache:
                    cache[key] = await execute_tool(call.name, args)
                    if call.name == "search_pois" and isinstance(cache[key], list):
                        places.extend(cache[key])
                result = cache[key]
                if call.name == "get_route_summary":
                    summary = result if "distance_km" in result else None
                    if summary:
                        request = messages[-1]["content"]
                        for group in summary["break_options"]:
                            if re.search(
                                "washroom|toilet|restroom", request, re.IGNORECASE
                            ):
                                for key in ("food_options", "fuel_options"):
                                    group[key].sort(
                                        key=lambda p: p.get("washroom") != "confirmed"
                                    )
                            if prefers_veg(request):
                                group["food_options"].sort(key=food_rank)
                            for key in ("food_options", "fuel_options"):
                                group[key] = group[key][:8]

            parts.append(
                types.Part.from_function_response(
                    name=call.name, response={"result": result}
                )
            )
        contents.append(types.Content(role="user", parts=parts))
    if summary:
        request = messages[-1]["content"]
        days = recovery_days(summary, places, request)
        if len(days) == 2 and not any(
            p.get("category") == "accomodations" for p in places
        ):
            city = next(p for p in summary["via"] if p["name"] == days[0][-1]["name"])
            hotels = await execute_tool(
                "search_pois",
                {"lat": city["lat"], "lon": city["lon"], "kind": "accomodations"},
            )
            if isinstance(hotels, list):
                places.extend(hotels)
        try:
            plan = await finish_available(summary, days, places, request)
        except (ValueError, KeyError, IndexError, TypeError, httpx.HTTPError):
            answer = "I found the route but couldn't verify the daily directions. Please retry."
        else:
            plan["outro"] = "Partial route with the verified waypoints. " + plan.get(
                "outro", ""
            )
            return [
                *messages,
                {"role": "assistant", "content": legacy(plan), "itinerary": plan},
            ]
    return [*messages, {"role": "assistant", "content": answer}]
