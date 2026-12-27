from unittest.mock import patch

from .helpers import OfflineCase


class AuthTests(OfflineCase):
    async def test_api(self):
        import os
        from types import SimpleNamespace as NS
        from unittest.mock import AsyncMock

        import httpx

        from backend.app.core.auth import usage
        from backend.app.main import app

        usage.clear()
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as api:
            data = {
                "message": "via Pune",
                "history": [{"role": "user", "content": "Mumbai to Goa"}],
            }
            with patch.dict(
                os.environ,
                SUPABASE_URL="https://example.org",
                SUPABASE_PUBLISHABLE_KEY="anon",
            ):
                self.assertEqual((await api.post("/chat", json=data)).status_code, 401)
                self.assertEqual((await api.post("/api/chat", json=data)).status_code, 401)
                api.headers["Authorization"] = "Bearer test"
                with (
                    patch(
                        "httpx.AsyncClient.get",
                        return_value=NS(status_code=200, json=lambda: {"id": "user"}),
                    ),
                    patch(
                        "backend.app.main.run_chat_turn", new_callable=AsyncMock
                    ) as turn,
                ):
                    turn.return_value = [{"role": "assistant", "content": "Ready"}]
                    response = await api.post("/chat", json=data)
                    self.assertEqual(response.json()["reply"], "Ready")
                    self.assertEqual(
                        turn.await_args.args[0][0]["content"], "Mumbai to Goa"
                    )
                    streamed = await api.post("/api/chat", json={**data, "stream": True})
                    self.assertEqual(streamed.status_code, 200)
                    self.assertIn("application/x-ndjson", streamed.headers["content-type"])
                    self.assertEqual(streamed.json()["reply"], "Ready")
                    for _ in range(18):
                        await api.post("/chat", json=data)
                    self.assertEqual(
                        (await api.post("/chat", json=data)).status_code, 429
                    )
        usage.clear()

    async def test_entrypoints(self):
        import httpx

        import main
        from backend.app.main import app

        self.assertIs(main.app, app)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as api:
            self.assertEqual((await api.get("/health")).json(), {"status": "ok"})
            self.assertEqual((await api.get("/api/health")).json(), {"status": "ok"})
            self.assertIn("/api/chat", app.openapi()["paths"])
            response = await api.get("/")
            self.assertEqual(response.status_code, 200)
            self.assertIn("sendMessage", response.text)
            self.assertIn("/chat", app.openapi()["paths"])
