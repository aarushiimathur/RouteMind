"""Optional live integration check using public city names and configured providers."""

import asyncio
import time
from urllib.parse import parse_qs, urlparse

from backend.app.main import ChatRequest, process


async def check():
    start = time.monotonic()
    result = await process(
        ChatRequest(
            message="Drive from Bengaluru to Madikeri via Mysuru. Include a lunch stop on the way."
        ),
        lambda s: print("progress", round(time.monotonic() - start, 1), len(s)),
    )
    print("Elapsed seconds", round(time.monotonic() - start, 1))
    plan = result["itinerary"]
    if not plan:
        print("No itinerary", result["reply"][:240])
        return False
    stops = [s for d in plan["days"] for s in d["stops"]]
    print(
        plan["route"],
        plan["stats"],
        [(s["kind"], s["name"]) for s in stops],
        plan.get("traffic"),
    )
    assert any(s.get("via") and "mys" in s["name"].lower() for s in stops)
    assert any(s["kind"] == "LUNCH" and s.get("category") == "foods" for s in stops)
    q = parse_qs(urlparse(plan["mapsUrl"]).query)
    assert q["waypoints"][0].split("|") == [
        f"{p['lat']},{p['lon']}" for p in stops[:-1]
    ]
    return True


if __name__ == "__main__":
    try:
        ok = asyncio.run(check())
    except Exception as error:  # noqa: BLE001 - avoid logging provider URLs containing keys
        print(type(error).__name__, getattr(error, "code", ""))
        ok = False
    raise SystemExit(0 if ok else 1)
