from unittest.mock import patch

from pydantic import ValidationError

from backend.app.models.schemas import Revision
from backend.app.routing.navigation import preview, suggestions

from .helpers import OfflineCase, point, route


class StopEditorTests(OfflineCase):
    def setUp(self):
        super().setUp()
        self.enterContext(patch("backend.app.routing.navigation.get_route", route))
        self.plan = {
            "origin": point(0),
            "days": [
                {
                    "index": 1,
                    "stops": [
                        dict(point(1), kind="LUNCH"),
                        dict(point(2), kind="OPTIONAL", via=True, required=True),
                        dict(point(3), kind="OVERNIGHT", required=True),
                    ],
                },
                {"index": 2, "stops": [dict(point(4), kind="ARRIVAL", required=True)]},
            ],
        }

    def edit(self, action, index=0, **options):
        return Revision(plan=self.plan, day=0, index=index, action=action, **options)

    async def test_alternatives(self):
        with patch(
            "backend.app.routing.navigation.get_nearby_pois",
            return_value=[point(1), point(2), point(6), point(6)],
        ) as query:
            self.assertEqual(await suggestions(self.edit("suggest")), [point(6)])
            self.assertEqual(query.await_args.args[2], "foods")
            await suggestions(self.edit("suggest", kind="FUEL"))
            self.assertEqual(query.await_args.args[2], "fuel")

    async def test_add(self):
        plan, delta = await preview(self.edit("add", 1, kind="FUEL", place=point(6)))
        self.assertEqual(delta, 10)
        stops = plan["days"][0]["stops"]
        self.assertEqual([s["name"] for s in stops], ["1", "6", "2", "3"])
        self.assertEqual(stops[1]["kind"], "FUEL")
        self.assertIn("6.0%2C76.0", plan["mapsUrl"])
        self.assertIn("6.0%2C76.0", plan["days"][0]["sections"][0]["url"])
        self.assertIn("6.0,76.0", stops[1]["mapsUrl"])

    async def test_hotel_handoff(self):
        plan, delta = await preview(self.edit("replace", 2, place=point(7)))
        self.assertEqual(delta, 0)
        self.assertTrue(plan["days"][0]["stops"][-1]["required"])
        self.assertEqual(plan["days"][1]["route"], "7 → 4")

    async def test_protected(self):
        for action, index in [("toggle", 2), ("replace", 1), ("toggle", 1)]:
            with self.assertRaises(ValueError):
                await preview(self.edit(action, index, place=point(6)))
        with self.assertRaises(ValidationError):
            self.edit("add", place=point(100))

    async def test_replace_excluded(self):
        self.plan["days"][0]["stops"][0]["selected"] = False
        plan, delta = await preview(self.edit("replace", place=point(6)))
        self.assertEqual(delta, 10)
        self.assertEqual(plan["days"][0]["stops"][0]["kind"], "LUNCH")
