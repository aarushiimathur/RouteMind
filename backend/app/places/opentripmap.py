import os

import httpx

from ..core.cache import cached
from .preferences import dietary_status

OPENTRIPMAP_KEY = os.getenv("OPENTRIPMAP_API_KEY")

BASE_URL = "https://api.opentripmap.com/0.1/en/places/radius"


def build_google_maps_poi_url(lat: float, lon: float) -> str:
    """
    Build a Google Maps single-location URL
    using latitude and longitude.
    """

    return f"https://www.google.com/maps/search/?api=1&query={lat},{lon}"


@cached(900, 256)
async def get_nearby_pois(
    lat: float, lon: float, kinds: str, radius_m: int = 3000, limit: int = 5
) -> list:

    if kinds == "route_facilities":
        return await washrooms(lat, lon, radius_m, limit, include_services=True)
    if kinds == "toilets":
        return await washrooms(lat, lon, radius_m, limit)

    params = {
        "radius": radius_m,
        "lon": lon,
        "lat": lat,
        "kinds": kinds,
        "limit": limit,
        "apikey": OPENTRIPMAP_KEY,
    }

    async with httpx.AsyncClient(timeout=10) as client:
        resp = await client.get(BASE_URL, params=params)

        resp.raise_for_status()

        data = resp.json()

    results = []

    for feature in data.get("features", []):
        props = feature["properties"]

        coords = feature["geometry"]["coordinates"]

        poi_lat = coords[1]
        poi_lon = coords[0]

        if not (props.get("name") or "").strip():
            continue
        results.append(
            {
                "name": props.get("name", "Unnamed"),
                "category": kinds,
                "distanceM": props.get("dist"),
                "kind": props.get("kinds", ""),
                "lon": poi_lon,
                "lat": poi_lat,
                "maps_url": build_google_maps_poi_url(poi_lat, poi_lon),
            }
        )

    return results


async def washrooms(lat, lon, radius, limit, *, include_services=False):
    # OpenTripMap does not accept toilets. Use mapped amenities, excluding restricted sites.
    radius = max(1, min(int(radius), 15000))
    area = f"(around:{radius},{float(lat)},{float(lon)})"
    public = '["access"!~"^(private|no|customers|permit)$"]'
    query = f'[out:json][timeout:5];(nwr{area}["amenity"="toilets"]{public};'
    if include_services:
        query += f'nwr{area}["amenity"~"^(restaurant|food_court|fast_food|fuel)$"]["name"][~"^(diet:vegetarian|diet:vegan|toilets|cuisine)$"~"."]{public};nwr{area}["highway"~"^(rest_area|services)$"]{public};'
    query += ");out center 100;"
    try:
        async with httpx.AsyncClient(timeout=7) as client:
            response = await client.get(
                "https://overpass-api.de/api/interpreter",
                params={"data": query},
                headers={
                    "Accept": "application/json",
                    "User-Agent": "RouteMind/1.0 (https://routemindapp.vercel.app)",
                },
            )
            response.raise_for_status()
            elements = response.json()["elements"]
    except (httpx.HTTPError, ValueError, KeyError):
        return []
    results = []
    for item in elements:
        p = item.get("center", item)
        if "lat" not in p or "lon" not in p:
            continue
        y, x = p["lat"], p["lon"]
        tags = item.get("tags", {})
        name = tags.get("name", "").strip()
        status = {"yes": "confirmed", "no": "no"}.get(tags.get("toilets"), "unknown")
        if tags.get("toilets:access") in {"private", "no", "customers", "permit"}:
            status = "restricted"
        place = {
            "lat": y,
            "lon": x,
            "maps_url": build_google_maps_poi_url(y, x),
            "osm": True,
        }
        if include_services and tags.get("amenity") in {
            "restaurant",
            "food_court",
            "fast_food",
            "fuel",
        }:
            if not name:
                continue
            category = "fuel" if tags["amenity"] == "fuel" else "foods"
            place.update(name=name, category=category, washroom=status)
            if category == "foods":
                place["dietary"] = dietary_status(name, tags)
        else:
            rest = tags.get("highway") in {"rest_area", "services"}
            if status in {"restricted", "no"} or (rest and status != "confirmed"):
                continue
            label = name or ("Rest area" if rest else "Washroom")
            place.update(
                name=f"{label} ({y:.4f}, {x:.4f})",
                category="toilets",
                washroom="confirmed",
            )
        results.append(place)
    results.sort(key=lambda p: (p["lat"] - lat) ** 2 + (p["lon"] - lon) ** 2)
    if include_services:
        return results
    return results[:limit]
