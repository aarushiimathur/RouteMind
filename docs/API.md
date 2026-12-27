# HTTP API

FastAPI publishes the complete request schemas at /docs and /openapi.json.

| Method | Path | Behavior |
| --- | --- | --- |
| GET | /health | Reports server availability |
| GET | / | Serves tools/test.html |
| POST | /chat | Sends a chat turn or edits an itinerary |

Use the signed-in user’s Supabase access token in the Authorization header with the Bearer scheme. The publishable key is not a user access token. The per-process limit is 20 requests per user per minute.

```json
{"message":"Bengaluru to Madikeri via Mysuru with lunch","history":[],"stream":false}
```

The response includes conversation_id, reply and an optional structured itinerary. With stream enabled, read newline-delimited JSON status events until a final response or error arrives. The caller supplies up to 30 prior messages. The conversation ID alone cannot restore history.

To edit, include revision with the returned plan, zero-based day and index, action (toggle, replace or add), and name for a new place. Add inserts before the index. A successful response contains the recalculated plan. The React app saves edits to the corresponding message or saved trip.
