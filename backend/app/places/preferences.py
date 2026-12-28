import re

VEG = re.compile(r"\bveg(?:etarian)?s?\b", re.IGNORECASE)
NON_VEG = re.compile(r"\bnon[\s-]*veg(?:etarian)?s?\b", re.IGNORECASE)


def prefers_veg(request):
    return bool(VEG.search(NON_VEG.sub("", request)))


def dietary_status(name, tags=None):
    tags = tags or {}
    value = tags.get("diet:vegetarian")
    if value == "no":
        return "no"
    if (
        value in {"yes", "only"}
        or tags.get("diet:vegan") in {"yes", "only"}
        or tags.get("cuisine") in {"vegetarian", "vegan"}
    ):
        return "confirmed"
    if VEG.search(name) and not NON_VEG.search(name):
        return "likely"
    return "unknown"


def food_rank(place):
    status = place.get("dietary") or dietary_status(place["name"])
    return {"confirmed": 0, "likely": 1, "unknown": 2, "no": 3}.get(status, 2)


def decorate(stop, vegetarian, washrooms):
    if vegetarian and stop["kind"] == "LUNCH":
        stop.setdefault("dietary", dietary_status(stop["name"]))
    else:
        stop.pop("dietary", None)
    if washrooms and stop["kind"] in {"FUEL", "LUNCH", "WASHROOM"}:
        stop.setdefault("washroom", "unknown")
    else:
        stop.pop("washroom", None)
