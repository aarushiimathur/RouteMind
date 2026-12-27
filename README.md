# RouteMind

RouteMind plans road trips in India. It combines conversational planning with ordered waypoints, selected food and rest stops, daily driving estimates and Google Maps directions.

| Directory | Contents |
| --- | --- |
| [backend/app](backend/app) | FastAPI, Gemini, place search and routing |
| [backend/tests](backend/tests) | Offline tests and an optional live provider check |
| [frontend](frontend) | React client, map and Supabase integrations |
| [frontend/supabase](frontend/supabase) | Original project metadata and database migrations |
| [tools](tools) | Standalone test interface and retired modules |
| [docs](docs) | Setup, architecture, API and deployment |

## Run locally

Follow [setup and tests](docs/SETUP.md) first. From the project root, run the following in separate terminals.

```powershell
python -m uvicorn main:app --host 127.0.0.1 --port 8000
npm.cmd run dev --prefix frontend
```

The root main.py and requirements.txt keep existing startup and installation commands working. The application code and dependencies live under backend.

[Architecture](docs/ARCHITECTURE.md) · [API](docs/API.md) · [Deployment](docs/DEPLOYMENT.md)
