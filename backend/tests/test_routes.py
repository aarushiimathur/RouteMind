from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

from backend.app.routing.osrm import directions, get_route, sections

from .helpers import OfflineCase, point


class RoutesTests(OfflineCase):
    def test_links(self):
        for n in range(2, 35):
            pts = list(map(point, range(n)))
            self.assertEqual(bool(directions(pts)), n <= 11)
            seen = []
            for section in sections(pts):
                q = parse_qs(urlparse(section["url"]).query)
                mids = q["waypoints"][0].split("|") if "waypoints" in q else []
                self.assertLessEqual(len(mids), 3)
                if seen:
                    self.assertEqual(seen[-1], q["origin"][0])
                else:
                    seen.extend(q["origin"])
                seen.extend(mids + q["destination"])
            self.assertEqual(seen, [f"{i},{70 + i}" for i in range(n)])

    async def test_osrm(self):
        with patch("httpx.AsyncClient.get") as call:
            from httpx import Request, Response

            call.return_value = Response(
                200,
                request=Request("GET", "https://example.org"),
                json={
                    "code": "Ok",
                    "routes": [
                        {
                            "distance": 100,
                            "duration": 50,
                            "legs": [],
                            "geometry": {"coordinates": []},
                        }
                    ],
                },
            )
            await get_route(point(0), point(3), [point(1), point(2)])
            self.assertTrue(call.call_args.args[0].endswith("/70,0;71,1;72,2;73,3"))

    async def test_performance(self):
        import asyncio

        import httpx

        from backend.app.ai.tools import _find_break_options
        from backend.app.core.cache import cached

        count = active = peak = 0

        @cached(60, 4)
        async def search(*args, **kwargs):
            nonlocal count, active, peak
            count += 1
            active += 1
            peak = max(peak, active)
            await asyncio.sleep(0.01)
            active -= 1
            if args[2] == "fuel":
                raise httpx.ReadTimeout("slow")
            return [point(1)]

        with patch("backend.app.ai.tools.get_nearby_pois", search):
            for _ in range(2):
                groups = await _find_break_options([[70, 0], [73, 3]], 2)
                self.assertEqual(groups[0]["fuel_options"], [])
                self.assertEqual(len(groups[1]["food_options"]), 1)
        self.assertEqual(count, 8)
        self.assertEqual(peak, 4)

    def test_traffic_key_isolation(self):
        from backend.app.routing.tomtom import configured_key

        with patch.dict(
            "os.environ", TOMTOM_API_KEY="duplicate", OPENTRIPMAP_API_KEY="duplicate"
        ):
            self.assertIsNone(configured_key())
        with patch.dict(
            "os.environ", TOMTOM_API_KEY="distinct", OPENTRIPMAP_API_KEY="duplicate"
        ):
            self.assertEqual(configured_key(), "distinct")
