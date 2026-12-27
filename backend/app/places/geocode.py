import os

import httpx

from ..core.cache import cached

OPENTRIPMAP_KEY = os.getenv("OPENTRIPMAP_API_KEY")
BASE_URL = "https://api.opentripmap.com/0.1/en/places/geoname"


@cached(3600, 256)
async def geocode_place(place_name: str) -> dict:
    """Returns {'name', 'lat', 'lon'} for a place name."""
    import re

    pair = re.fullmatch(r"\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*", place_name)
    if pair:
        lat, lon = map(float, pair.groups())
        if abs(lat) > 90 or abs(lon) > 180:
            raise ValueError("Invalid coordinates")
        return {"name": place_name, "lat": lat, "lon": lon}
    params = {"name": place_name, "apikey": OPENTRIPMAP_KEY}
    async with httpx.AsyncClient(timeout=10) as client:
        resp = await client.get(BASE_URL, params=params)
        resp.raise_for_status()
        data = resp.json()

    if data.get("country", "IN") not in ("India", "IN"):
        raise ValueError("Please specify an Indian location")
    if "lat" not in data or "lon" not in data:
        raise ValueError(f"Could not geocode '{place_name}'")

    return {
        "name": data.get("name", place_name),
        "lat": data["lat"],
        "lon": data["lon"],
    }
