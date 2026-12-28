from unittest.mock import patch

from backend.app.routing.navigation import finish

from .helpers import OfflineCase, point, route


class ChatTests(OfflineCase):
    @patch("backend.app.routing.navigation.get_route", route)
    async def test_chat(self):
        from types import SimpleNamespace as NS
        from unittest.mock import AsyncMock

        from backend.app.ai.gemini_client import missing_via, run_chat_turn, types

        self.assertTrue(missing_via("A to B via C and D", ["D", "C"]))
        self.assertFalse(missing_via("A to B via C and D", ["C", "D"]))

        def call(name, **args):
            return NS(
                function_calls=[NS(name=name, args=args)],
                candidates=[NS(content=types.Content(role="model"))],
            )

        history = [{"role": "user", "content": "0 to 3 via 2"}]
        summary = {
            "origin": point(0),
            "destination": point(3),
            "distance_km": 1,
            "via": [point(2)],
            "break_options": [],
        }
        generate = AsyncMock(
            side_effect=[
                call("get_route_summary", origin_name="0", destination_name="3"),
                call(
                    "get_route_summary",
                    origin_name="0",
                    destination_name="3",
                    via_names=["2"],
                ),
                call("finish_trip", days=[[{"kind": "OPTIONAL", "name": "2"}]]),
                NS(function_calls=[], text="Hi"),
            ]
        )
        with (
            patch("backend.app.ai.gemini_client.client") as client,
            patch(
                "backend.app.ai.gemini_client.execute_tool", return_value=summary
            ) as tool,
        ):
            client.aio.models.generate_content = generate
            result = await run_chat_turn(history)
            tool.assert_awaited_once()
            self.assertIn("2%2C72", result[-1]["itinerary"]["mapsUrl"])
            self.assertEqual(
                (await run_chat_turn([{"role": "user", "content": "Hi"}]))[-1][
                    "content"
                ],
                "Hi",
            )

    async def test_events(self):
        import json

        from backend.app import main

        async def turn(history, progress):
            progress("Routing")
            return [{"role": "assistant", "content": "ok"}]

        with patch("backend.app.main.run_chat_turn", turn):
            events = [
                json.loads(line)
                async for line in main.events(main.ChatRequest(message="go"))
            ]
            self.assertEqual(events[0]["status"], "Routing")
            self.assertEqual(events[-1]["reply"], "ok")

    async def test_stream(self):
        from unittest.mock import AsyncMock

        from backend.app.ai.gemini_client import run_chat_turn, types

        async def chunks():
            for text in ["Hello", " there"]:
                yield types.GenerateContentResponse(
                    candidates=[
                        types.Candidate(
                            content=types.Content(
                                role="model", parts=[types.Part(text=text)]
                            )
                        )
                    ]
                )

        status = []
        with patch("backend.app.ai.gemini_client.client") as client:
            client.aio.models.generate_content_stream = AsyncMock(return_value=chunks())
            out = await run_chat_turn(
                [{"role": "user", "content": "Hi"}], status.append
            )
            self.assertEqual(status, ["Hello", "Hello there"])
            self.assertEqual(out[-1]["content"], "Hello there")

    async def test_via_is_not_lunch(self):
        summary = {
            "origin": point(0),
            "destination": point(2),
            "break_options": [],
            "via": [point(1)],
        }
        with self.assertRaises(ValueError):
            await finish(summary, [[{"name": "1", "kind": "LUNCH"}]], [])

    @patch("backend.app.routing.navigation.get_route", route)
    async def test_recover_services(self):
        from backend.app.routing.navigation import finish_available, recovery_days

        summary = {
            "origin": point(0),
            "destination": point(4),
            "via": [
                dict(point(1), distance_from_origin_km=20),
                dict(point(2), distance_from_origin_km=80),
            ],
            "distance_km": 400,
            "break_options": [
                {
                    "approx_distance_from_origin_km": 100,
                    "fuel_options": [dict(point(3), category="fuel")],
                    "food_options": [],
                    "washroom_options": [],
                }
            ],
        }
        places = [dict(point(2.001), category="accomodations")]
        request = "two-day trip with washroom and fuel"
        days = recovery_days(summary, places, request)
        days[0][0]["kind"] = "WASHROOM"
        days[1].append({"name": "unknown", "kind": "WASHROOM"})
        plan = await finish_available(summary, days, places, request)
        self.assertEqual(
            [s["kind"] for d in plan["days"] for s in d["stops"]],
            ["OPTIONAL", "OPTIONAL", "OVERNIGHT", "FUEL", "ARRIVAL"],
        )
        self.assertNotIn("outro", plan)
        self.assertEqual(plan["days"][1]["stops"][0]["washroom"], "unknown")
        self.assertEqual(
            [s["name"] for s in plan["days"][0]["stops"]], ["1", "2", "2.001"]
        )

    async def test_washrooms(self):
        from unittest.mock import Mock

        import httpx

        from backend.app.places.opentripmap import washrooms

        with patch("backend.app.places.opentripmap.httpx.AsyncClient") as client:
            get = client.return_value.__aenter__.return_value.get
            get.return_value = Mock()
            get.return_value.json.return_value = {
                "elements": [{"center": point(2)}, point(1)]
            }
            results = await washrooms(1, 71, 5000, 1)
            self.assertEqual(results[0]["lat"], 1)
            self.assertEqual(results[0]["category"], "toilets")
            get.side_effect = httpx.ReadTimeout("slow")
            self.assertEqual(await washrooms(1, 71, 5000, 1), [])

    @patch("backend.app.routing.navigation.get_route", route)
    async def test_timeout_after_route(self):
        from types import SimpleNamespace as NS
        from unittest.mock import AsyncMock

        from backend.app.ai.gemini_client import run_chat_turn, types

        summary = {
            "origin": point(0),
            "destination": point(3),
            "distance_km": 200,
            "via": [point(2)],
            "break_options": [],
        }
        response = NS(
            function_calls=[NS(name="get_route_summary", args={"via_names": ["2"]})],
            candidates=[NS(content=types.Content(role="model"))],
        )
        with (
            patch("backend.app.ai.gemini_client.client") as client,
            patch(
                "backend.app.ai.gemini_client.execute_tool", side_effect=[summary, []]
            ) as tool,
        ):
            client.aio.models.generate_content = AsyncMock(
                side_effect=[response, response, TimeoutError()]
            )
            result = await run_chat_turn(
                [{"role": "user", "content": "two-day trip from 0 to 3 via 2"}]
            )
            plan = result[-1]["itinerary"]
            self.assertEqual(tool.await_count, 2)
            self.assertEqual(len(plan["days"]), 2)
            self.assertIn("Partial route", plan["outro"])
            self.assertIn("2%2C72", plan["mapsUrl"])
