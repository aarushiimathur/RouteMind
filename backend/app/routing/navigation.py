import httpx

from ..places.geocode import geocode_place
from ..places.opentripmap import build_google_maps_poi_url, get_nearby_pois
from ..routing.osrm import directions, get_route, sections
from ..routing.tomtom import TOMTOM_KEY, get_traffic_route

KINDS = {"LUNCH", "FUEL", "WASHROOM", "OPTIONAL", "OVERNIGHT", "ARRIVAL"}


BREAKS = {
    "LUNCH": 40,
    "FUEL": 10,
    "WASHROOM": 10,
    "OPTIONAL": 30,
    "LODGING": 30,
    "ARRIVAL": 0,
    "OVERNIGHT": 0,
}


def stats(legs, pauses):
    km = sum(x["distance"] for x in legs) / 1000
    minutes = round(sum(x["duration"] for x in legs) / 60)
    return f"{km:.1f} km • {minutes // 60}h {minutes % 60}m driving • ~{pauses}m breaks • ~{(minutes + pauses) // 60}h {(minutes + pauses) % 60}m total"


async def calculate(plan):
    start = plan["origin"]
    points = [start]
    legs = []
    total_pauses = 0
    plan.pop("traffic", None)
    for day in plan["days"]:
        if any(s.get("required") and not s.get("selected", True) for s in day["stops"]):
            raise ValueError("Cannot deselect required stops")
        active = [s for s in day["stops"] if s.get("selected", True)]
        if not active or active[-1]["kind"] not in {"OVERNIGHT", "ARRIVAL"}:
            raise ValueError("Missing day end")
        path = [start, *active]
        result = await get_route(start, active[-1], active[:-1])
        if len(result["legs"]) != len(active):
            raise ValueError("Incomplete routing")
        elapsed = pauses = 0
        for leg, stop in zip(result["legs"], active):
            elapsed += leg["duration"] / 60
            pause = 0 if stop.get("via") else BREAKS[stop["kind"]]
            stop["detail"] = (
                f"~{round(elapsed) // 60}h {round(elapsed) % 60}m from day start"
            )
            if pause:
                stop["detail"] += f" · {pause} min stop"
            elapsed += pause
            pauses += pause
        total_pauses += pauses
        legs.extend(result["legs"])
        if TOMTOM_KEY and len(points) == 1:
            try:
                live = await get_traffic_route(start, active[-1], active[:-1])
                plan["traffic"] = (
                    f"Day 1 current TomTom delay through selected stops: {live['traffic_delay_min']} min. Roads may differ."
                )
            except (httpx.HTTPError, ValueError, KeyError):
                plan["traffic"] = "Live traffic unavailable."
        mandatory = [s for s in active[:-1] if s.get("required")]
        if len(mandatory) < len(active) - 1:
            baseline = await get_route(start, active[-1], mandatory)
            extra = round(
                (
                    sum(l["duration"] for l in result["legs"])
                    - sum(l["duration"] for l in baseline["legs"])
                )
                / 60
            )
            if extra > 20:
                day["warning"] = (
                    f"Selected optional stops add about {extra} minutes of driving."
                )
            else:
                day.pop("warning", None)
        else:
            day.pop("warning", None)
        geometry = result["geometry"]
        stride = max(1, len(geometry) // 1200)
        day["path"] = [[lat, lon] for lon, lat in geometry[:-1:stride] + geometry[-1:]]
        day.update(
            route=f"{start['name']} → {active[-1]['name']}",
            drivingMinutes=round(sum(leg["duration"] for leg in result["legs"]) / 60),
            stats=stats(result["legs"], pauses),
            sections=sections(path),
        )
        points.extend(active)
        start = active[-1]
    plan.update(
        route=f"{points[0]['name']} → {start['name']}",
        stats=stats(legs, total_pauses),
        mapsUrl=directions(points),
        longRoute=len(points) > 5,
    )
    return plan


def assemble(summary, days):
    required = summary["via"]
    stops = [s for day in days for s in day["stops"]]
    if [s["name"] for s in stops if s.get("via")] != [s["name"] for s in required]:
        raise ValueError("Missing or reordered via")
    dest = summary["destination"]
    days[-1]["stops"].append(dict(dest, kind="ARRIVAL", required=True))
    return {"origin": summary["origin"], "days": days}


async def finish(summary, selections, places):
    places = list(places)
    for group in summary["break_options"]:
        for key in ("food_options", "fuel_options", "washroom_options"):
            places.extend(group[key])
    choices = {}
    ambiguous = set()
    for p in places:
        key = p["name"].strip().casefold()
        if key in choices and (choices[key]["lat"], choices[key]["lon"]) != (
            p["lat"],
            p["lon"],
        ):
            ambiguous.add(key)
        choices[key] = p
    for name in ambiguous:
        choices.pop(name, None)
    choices.update({p["name"].casefold(): dict(p, via=True) for p in summary["via"]})
    days = []
    for i, selected in enumerate(selections, 1):
        stops = []
        for item in selected:
            kind = item["kind"]
            if kind not in KINDS - {"ARRIVAL"}:
                raise ValueError("Unknown type")
            point = choices[item["name"].strip().casefold()]
            if point.get("via") and kind not in {"OPTIONAL", "OVERNIGHT"}:
                raise ValueError("A via is not a service stop")
            category = {
                "LUNCH": "foods",
                "FUEL": "fuel",
                "WASHROOM": "toilets",
                "OVERNIGHT": "accomodations",
            }.get(kind)
            if category and point.get("category", category) != category:
                raise ValueError("Wrong service category")
            stops.append(
                dict(
                    point,
                    kind=kind,
                    required=bool(point.get("via") or kind == "OVERNIGHT"),
                    mapsUrl=build_google_maps_poi_url(point["lat"], point["lon"]),
                )
            )
        if any(
            stop["kind"] == "OVERNIGHT"
            for stop in (stops if i == len(selections) else stops[:-1])
        ):
            raise ValueError("Overnight must end a non-final day")
        days.append({"index": i, "stops": stops})
    return await calculate(assemble(summary, days))


def legacy(plan):
    lines = ["TRIP", plan["route"], plan.get("stats", "Driving itinerary")]
    if plan["mapsUrl"] and not plan["longRoute"]:
        lines.append("LINK: " + plan["mapsUrl"])
    for day in plan["days"]:
        lines.extend([f"DAY {day['index']}", day["route"], day["stats"]])
        for s in day["stops"]:
            if s.get("selected", True):
                lines.extend([s["kind"], s["name"]])
                if s.get("mapsUrl"):
                    lines.append("LINK: " + s["mapsUrl"])
    return "\n".join(lines)


CATEGORIES = {
    "LUNCH": "foods",
    "FUEL": "fuel",
    "WASHROOM": "toilets",
    "OPTIONAL": "interesting_places",
    "LODGING": "accomodations",
    "OVERNIGHT": "accomodations",
}


async def suggestions(change):
    target = change.plan["days"][change.day]["stops"][change.index]
    kind = change.kind or target["kind"]
    places = await get_nearby_pois(
        target["lat"], target["lon"], CATEGORIES[kind], radius_m=10000, limit=30
    )
    seen = {
        (round(s["lat"], 5), round(s["lon"], 5))
        for day in change.plan["days"]
        for s in day["stops"]
    }
    result = []
    for p in places:
        key = (round(p["lat"], 5), round(p["lon"], 5))
        if key not in seen and p["name"].strip() and len(p["name"]) <= 180:
            choice = {k: p[k] for k in ("name", "lat", "lon")}
            if isinstance(p.get("distanceM"), (int, float)):
                choice["distanceM"] = round(p["distanceM"])
            result.append(choice)
            seen.add(key)
    return result


async def preview(change):
    day = change.plan["days"][change.day]
    previous = day.get("drivingMinutes")
    if previous is None:
        # Older saved trips do not have numeric driving times.
        start = (
            change.plan["days"][change.day - 1]["stops"][-1]
            if change.day
            else change.plan["origin"]
        )
        active = [s for s in day["stops"] if s.get("selected", True)]
        before = await get_route(start, active[-1], active[:-1])
        previous = round(sum(leg["duration"] for leg in before["legs"]) / 60)
    plan = await revise(change)
    return plan, plan["days"][change.day]["drivingMinutes"] - previous


async def revise(change):
    plan = change.plan
    stops = plan["days"][change.day]["stops"]
    old = stops[change.index]
    hotel_swap = (
        old["kind"] == "OVERNIGHT" and not old.get("via") and change.action == "replace"
    )
    if (
        change.action != "add"
        and not hotel_swap
        and (
            old.get("required")
            or old.get("via")
            or old["kind"] in {"OVERNIGHT", "ARRIVAL"}
        )
    ):
        raise ValueError("Required stop")
    if change.action == "toggle":
        old["selected"] = not old.get("selected", True)
    elif change.action in {"replace", "add"}:
        if change.action == "add" and len(stops) >= 30:
            raise ValueError("Too many stops")
        kind = (
            (getattr(change, "kind", None) or "OPTIONAL")
            if change.action == "add"
            else old["kind"]
        )
        if kind not in CATEGORIES or (kind == "OVERNIGHT" and not hotel_swap):
            raise ValueError("Invalid stop category")
        if getattr(change, "place", None):
            p = change.place.model_dump()
        elif change.name.strip():
            p = await geocode_place(change.name.strip())
        else:
            raise ValueError("Missing place")
        stop = dict(
            p,
            kind=kind,
            required=hotel_swap,
            mapsUrl=build_google_maps_poi_url(p["lat"], p["lon"]),
        )
        stops[change.index : change.index + int(change.action == "replace")] = [stop]
    else:
        raise ValueError("Unknown edit")
    return await calculate(plan)
