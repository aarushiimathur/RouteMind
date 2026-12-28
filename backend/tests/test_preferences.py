from types import SimpleNamespace
from unittest.mock import Mock, patch

from backend.app.places.opentripmap import washrooms
from backend.app.places.preferences import dietary_status, prefers_veg
from backend.app.routing.navigation import finish_available, recovery_days, revise

from .helpers import OfflineCase, point, route


class PreferenceTests(OfflineCase):
    def test_evidence(self):
        self.assertTrue(prefers_veg("pure veg food"))
        self.assertFalse(prefers_veg("non-vegetarian restaurants"))
        for name in ["Pure Veg", "Vegetarian Cafe", "Sarvodaya Veg"]:
            self.assertEqual(dietary_status(name), "likely")
        for name in ["Non Veg Cafe", "Non-Vegetarian Cafe", "Vegas Cafe"]:
            self.assertEqual(dietary_status(name), "unknown")
        self.assertEqual(dietary_status("Veg", {"diet:vegetarian": "no"}), "no")
        self.assertEqual(dietary_status("Cafe", {"cuisine": "vegetarian"}), "confirmed")

    async def test_mapped_venues(self):
        with patch("backend.app.places.opentripmap.httpx.AsyncClient") as client:
            get = client.return_value.__aenter__.return_value.get
            get.return_value = Mock()
            get.return_value.json.return_value = {
                "elements": [
                    dict(
                        point(1),
                        tags={
                            "name": "Court",
                            "amenity": "food_court",
                            "diet:vegetarian": "yes",
                            "toilets": "yes",
                        },
                    ),
                    dict(
                        point(2),
                        tags={
                            "name": "Pump",
                            "amenity": "fuel",
                            "toilets": "yes",
                            "toilets:access": "customers",
                        },
                    ),
                    dict(point(3), tags={"highway": "rest_area"}),
                    dict(point(4), tags={"highway": "rest_area", "toilets": "yes"}),
                ]
            }
            food, pump, rest = await washrooms(1, 71, 5000, 5, include_services=True)
            self.assertEqual(food["dietary"], "confirmed")
            self.assertEqual(food["washroom"], "confirmed")
            self.assertEqual(pump["washroom"], "restricted")
            self.assertEqual(rest["category"], "toilets")

    @patch("backend.app.routing.navigation.get_route", route)
    async def test_preference_and_replacement(self):
        options = [
            dict(point(1), name="Cafe", category="foods"),
            dict(point(2), name="Veg Cafe", category="foods"),
            dict(
                point(3),
                name="Court",
                category="foods",
                dietary="confirmed",
                washroom="confirmed",
                osm=True,
            ),
        ]
        summary = {
            "origin": point(0),
            "destination": point(4),
            "via": [],
            "break_options": [
                {
                    "food_options": options,
                    "fuel_options": [],
                    "washroom_options": [],
                    "approx_distance_from_origin_km": 30,
                }
            ],
        }
        request = "vegetarian restaurant and washroom"
        days = recovery_days(summary, [], request)
        plan = await finish_available(summary, days, [], request)
        stop = plan["days"][0]["stops"][0]
        self.assertEqual(stop["name"], "Court")
        self.assertNotIn("outro", plan)
        self.assertEqual(stop["washroom"], "confirmed")
        self.assertIn("3%2C73", plan["mapsUrl"])
        change = SimpleNamespace(
            plan=plan,
            action="replace",
            day=0,
            index=0,
            place=SimpleNamespace(model_dump=lambda: dict(point(2), name="Pure Veg")),
        )
        edited = await revise(change)
        replacement = edited["days"][0]["stops"][0]
        self.assertEqual(replacement["dietary"], "likely")
        self.assertEqual(replacement["washroom"], "unknown")
        self.assertNotIn("osm", replacement)
        self.assertIn("2%2C72", edited["mapsUrl"])
