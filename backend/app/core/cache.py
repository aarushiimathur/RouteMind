import json
from collections import OrderedDict
from functools import wraps
from time import monotonic


def cached(seconds, limit):
    def decorate(fn):
        items = OrderedDict()

        @wraps(fn)
        async def wrapper(*args, **kwargs):
            key = json.dumps([args, kwargs], sort_keys=True)
            if key in items and monotonic() < items[key][0]:
                items.move_to_end(key)
                return items[key][1]
            value = await fn(*args, **kwargs)
            items[key] = (monotonic() + seconds, value)
            if len(items) > limit:
                items.popitem(last=False)
            return value

        return wrapper

    return decorate
