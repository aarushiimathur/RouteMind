from urllib.parse import urlencode

import httpx

from ..core.cache import cached

OSRM_BASE_URL = "https://router.project-osrm.org/route/v1/driving"


def directions(points):
    if not 2 <= len(points) <= 11:
        return None
    coords = [f"{p['lat']},{p['lon']}" for p in points]
    params = {
        "api": 1,
        "origin": coords[0],
        "destination": coords[-1],
        "travelmode": "driving",
    }
    if len(coords) > 2:
        params["waypoints"] = "|".join(coords[1:-1])
    url = "https://www.google.com/maps/dir/?" + urlencode(params)
    return url if len(url) <= 2048 else None


def sections(points):
    return [
        {"url": directions(group), "label": f"{group[0]['name']} → {group[-1]['name']}"}
        for i in range(0, len(points) - 1, 4)
        for group in [points[i : i + 5]]
    ]


async def get_route(origin, destination, via=()):
    return await _route(
        [{"lon": p["lon"], "lat": p["lat"]} for p in [origin, *via, destination]]
    )


@cached(600, 24)
async def _route(points):
    coords = ";".join(f"{p['lon']},{p['lat']}" for p in points)
    url = f"{OSRM_BASE_URL}/{coords}"

    params = {
        "overview": "full",
        "geometries": "geojson",
    }

    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.get(url, params=params)

        resp.raise_for_status()

        data = resp.json()

    if data.get("code") != "Ok" or not data.get("routes"):
        raise ValueError("OSRM could not compute a route")

    route = data["routes"][0]

    maps_url = directions(points)
    return {
        "distance_km": round(route["distance"] / 1000, 1),
        "duration_min": round(route["duration"] / 60, 1),
        "legs": route["legs"],
        "geometry": route["geometry"]["coordinates"],
        "maps_url": maps_url,
    }
