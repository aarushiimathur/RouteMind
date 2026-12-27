from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

from backend.app.routing.navigation import calculate, finish

from .helpers import OfflineCase, point, route


class NavigationTests(OfflineCase):
    @patch("backend.app.routing.navigation.get_route", route)
    async def test_days(self):
        summary = {
            "origin": point(0),
            "destination": point(4),
            "via": [point(1), point(3)],
            "break_options": [],
        }

        def stop(i):
            return {"kind": "OPTIONAL", "name": str(i)}

        plan = await finish(
            summary,
            [[stop(1), {"name": "2", "kind": "OVERNIGHT"}], [stop(3)]],
            [point(2)],
        )
        self.assertEqual(plan["days"][1]["route"], "2 → 4")
        self.assertEqual(
            parse_qs(urlparse(plan["mapsUrl"]).query)["waypoints"], ["1,71|2,72|3,73"]
        )
        for bad in [[stop(3), stop(1)], [stop(1)], [stop(9)]]:
            with self.assertRaises((ValueError, KeyError)):
                await finish(summary, [bad], [])

    @patch("backend.app.routing.navigation.get_route", route)
    async def test_edits(self):
        from types import SimpleNamespace

        from backend.app.routing.navigation import revise

        plan = {
            "origin": point(0),
            "days": [
                {
                    "index": 1,
                    "stops": [
                        dict(point(1), kind="FUEL"),
                        dict(point(3), via=True, kind="OPTIONAL"),
                        dict(point(4), kind="ARRIVAL"),
                    ],
                }
            ],
        }
        edit = SimpleNamespace(day=0, index=0, plan=plan, action="toggle", name="2")
        await revise(edit)
        self.assertEqual(plan["stats"].split()[0], "3.0")
        self.assertNotIn("1%2C71", plan["mapsUrl"])
        await revise(edit)
        self.assertIn("1%2C71", plan["mapsUrl"])
        with patch(
            "backend.app.routing.navigation.geocode_place", return_value=point(2)
        ):
            for edit.action in ["replace", "add"]:
                await revise(edit)
                self.assertIn("2%2C72", plan["mapsUrl"])
        edit.action = "toggle"
        for edit.index in [2, 3]:
            with self.assertRaises(ValueError):
                await revise(edit)

    @patch("backend.app.routing.navigation.get_route", route)
    async def test_estimates(self):
        from backend.app.places.geocode import geocode_place

        self.assertEqual((await geocode_place("12.66, 77.1"))["lon"], 77.1)
        with self.assertRaises(ValueError):
            await geocode_place("91,0")
        plan = await calculate(
            {
                "origin": point(0),
                "days": [
                    {
                        "stops": [dict(point(i), kind="FUEL") for i in range(1, 4)]
                        + [dict(point(4), kind="ARRIVAL")]
                    }
                ],
            }
        )
        self.assertEqual(plan["days"][0]["path"], [[0, 70], [1, 71]])
        self.assertIn("30 minutes", plan["days"][0]["warning"])
        self.assertIn("1h 10m", plan["days"][0]["stops"][-1]["detail"])
