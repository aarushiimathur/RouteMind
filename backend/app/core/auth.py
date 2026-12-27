import os
from collections import defaultdict, deque
from time import monotonic

import httpx
from fastapi import HTTPException, Request

usage = defaultdict(deque)


def limit(key):
    now = monotonic()
    bucket = usage[key]
    while bucket and bucket[0] < now - 60:
        bucket.popleft()
    if len(bucket) >= 20:
        raise HTTPException(429, "Please wait a minute before sending more requests.")
    bucket.append(now)


async def identity(request: Request):
    url = os.getenv("SUPABASE_URL", "").rstrip("/")
    key = os.getenv("SUPABASE_PUBLISHABLE_KEY")
    if not url or not key:
        if (
            os.getenv("ROUTEMIND_LOCAL") == "1"
            and request.client
            and request.client.host in {"127.0.0.1", "::1"}
        ):
            limit("local")
            return "local"
        raise HTTPException(503, "Set up Supabase authentication on the backend.")
    token = request.headers.get("authorization", "")
    if not token.startswith("Bearer "):
        raise HTTPException(401, "Please sign in.")
    try:
        async with httpx.AsyncClient(timeout=8) as client:
            user = await client.get(
                url + "/auth/v1/user", headers={"authorization": token, "apikey": key}
            )
        if user.status_code != 200:
            raise HTTPException(401, "Please sign in again.")
        uid = user.json()["id"]
    except (httpx.HTTPError, ValueError, KeyError):
        raise HTTPException(503, "Sign-in service unavailable.")
    limit(uid)
    return uid
