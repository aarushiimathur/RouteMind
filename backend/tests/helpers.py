from unittest import IsolatedAsyncioTestCase
from unittest.mock import patch


class OfflineCase(IsolatedAsyncioTestCase):
    def setUp(self):
        # Never use the live traffic quota in routine tests.
        self.enterContext(patch("backend.app.routing.navigation.TOMTOM_KEY", None))
        self.enterContext(patch.dict("os.environ", GEMINI_API_KEY="test"))


def point(i):
    return {"name": str(i), "lat": i, "lon": 70 + i}


async def route(a, b, via=()):
    return {
        "legs": [{"distance": 1500, "duration": 600}] * (1 + len(via)),
        "geometry": [[70, 0], [71, 1]],
    }
