import os
import time

import httpx


def configured_key():
    key = os.getenv("TOMTOM_API_KEY")
    # A copy/paste error must never forward another provider's key.
    for name in ("OPENTRIPMAP_API_KEY", "GEMINI_API_KEY", "SUPABASE_PUBLISHABLE_KEY"):
        if key and key == os.getenv(name):
            return None
    return key


TOMTOM_KEY = configured_key()


_retry_after = 0.0


async def get_traffic_route(origin: dict, destination: dict, via=()) -> dict:
    """Returns duration (min) including live traffic."""
    global _retry_after
    if not TOMTOM_KEY or time.monotonic() < _retry_after:
        raise ValueError("Traffic unavailable")
    coords = ":".join(f"{p['lat']},{p['lon']}" for p in [origin, *via, destination])
    url = f"https://api.tomtom.com/routing/1/calculateRoute/{coords}/json"
    params = {"key": TOMTOM_KEY, "traffic": "true"}

    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.get(url, params=params)
        if resp.status_code in (401, 403, 429):
            _retry_after = time.monotonic() + 300
        resp.raise_for_status()
        data = resp.json()

    if not data.get("routes"):
        raise ValueError("TomTom could not compute a route")

    summary = data["routes"][0]["summary"]
    return {
        "duration_min": round(summary["travelTimeInSeconds"] / 60, 1),
        "traffic_delay_min": round(summary.get("trafficDelayInSeconds", 0) / 60, 1),
    }
