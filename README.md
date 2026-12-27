# Route Agent — AI Road Trip Planner

Route Agent is an AI-powered road-trip planning assistant designed for India. It converts natural-language travel requests into personalized, multi-day itineraries using Google Gemini, external routing services, traffic information, and points of interest (POIs).

## Features

- Conversational trip planning with follow-up questions for missing details.
- Gemini-powered reasoning and function calling.
- Geocoding and driving distance, duration, and route geometry.
- Traffic-adjusted travel duration and delay using TomTom.
- Discovery of food, fuel, accommodation, and washroom stops.
- Multi-day itineraries with optional sightseeing stops.
- Visual day cards and stop timelines in a chat-based interface.
- In-memory conversation history, loading animation, and duplicate-request protection.

## Tech Stack

| Technology | Purpose |
| --- | --- |
| Python | Backend and service integration |
| FastAPI | REST API |
| Google Gemini | AI reasoning and tool calling |
| OpenTripMap | Geocoding and POI discovery |
| OSRM | Driving routes, distance, duration, and geometry |
| TomTom | Traffic-aware routing |
| HTML, CSS, JavaScript | Test frontend and itinerary rendering |

## System Architecture

```mermaid
flowchart TD
    A[User] --> B[Chat Interface - test.html]
    B --> C[FastAPI - POST /chat]
    C <--> D[In-memory Conversation Store]
    C <--> E[Gemini Agent]
    E <--> F[Tool Router]
    F <--> G[OpenTripMap Geocoding]
    F <--> H[OSRM Routing]
    F <--> I[TomTom Traffic]
    F <--> J[OpenTripMap POI Search]
    C --> K[Structured Itinerary Response]
    K --> B
```

## Project Files

The following modules are documented in the current project report; their exact directory layout may vary.

| File | Description |
| --- | --- |
| `main.py` | FastAPI entry point, CORS, health and chat endpoints |
| `groq_client.py` | Gemini integration, system prompt, function declarations, tool-call loop, and fallback handling. The legacy filename is retained. |
| `tools.py` | Tool schemas and routing to external services |
| `conversation_store.py` | UUID-based in-memory conversation management |
| `geocode.py` | Place-name to coordinate conversion |
| `osrm.py` | Driving distance, duration, and route geometry |
| `tomtom.py` | Traffic-adjusted duration and delay |
| `opentripmap_poi.py` | Nearby POI discovery |
| `test.html` | Chat interface and visual itinerary parser |

## How It Works

1. The user enters a natural-language road-trip request.
2. The agent checks the origin, destination, traveler count/type, and trip duration, asking for missing information when necessary.
3. FastAPI creates or retrieves the conversation and sends its history to Gemini.
4. Gemini selects tools for geocoding, routing, traffic, and POI discovery.
5. Tool results are returned to Gemini to generate a day-by-day itinerary.
6. The backend returns the conversation ID and assistant reply.
7. The frontend parses the labelled response and renders trip summaries, day cards, and stop timelines.

## Getting Started

### Prerequisites

- Python and pip
- Google Gemini API key
- OpenTripMap API key
- TomTom API key for traffic information

### Installation

Clone the repository and navigate to its root directory. Create a virtual environment:

```bash
python -m venv .venv
```

Activate it on Windows:

```bat
.venv\Scripts\activate
```

Or on macOS/Linux:

```bash
source .venv/bin/activate
```

Install the project's dependencies using its dependency manifest, if available:

```bash
pip install -r requirements.txt
```

### Environment Variables

Configure the following environment variables (or use a local `.env` file if supported by the application):

```dotenv
GEMINI_API_KEY=your_gemini_api_key
OPENTRIPMAP_API_KEY=your_opentripmap_api_key
TOMTOM_API_KEY=your_tomtom_api_key
```

Never commit real API keys or local secrets to GitHub.

### Run Locally

From the directory containing `main.py`, a standard FastAPI startup command is:

```bash
uvicorn main:app --reload
```

- API: http://127.0.0.1:8000
- Swagger documentation (if enabled): http://127.0.0.1:8000/docs
- Open `test.html` in a browser and ensure its API URL matches the running backend.

The installation and startup commands are suggested conventions; the exact dependency manifest and import path should be checked against the repository.

## API Endpoints

| Method | Endpoint | Description |
| --- | --- | --- |
| GET | `/health` | Backend health check |
| POST | `/chat` | Process a trip request or conversational follow-up |

The chat endpoint returns a JSON object containing `conversation_id` and `reply`. The conversation ID allows subsequent messages to continue the same conversation.

## Example Trip Request

> Plan a three-day road trip from Varca, South Goa, to Bellandur, Bengaluru, for a family of four. Include lunch stops, fuel stations, overnight accommodation, and optional sightseeing.

The itinerary uses predictable labels such as `TRIP`, `DAY`, `LUNCH`, `FUEL`, `WASHROOM`, `OPTIONAL`, `OVERNIGHT`, `TRAFFIC`, and `ARRIVAL`, which the frontend converts into visual components.

## Current Status and Limitations

Route Agent is a working AI assistant prototype. The project report demonstrates visual itinerary rendering for a three-day Goa-to-Bengaluru trip.

- Itinerary planning is currently driven by Gemini rather than a deterministic route-optimization engine.
- Conversation history is stored in memory and does not persist across backend restarts.
- The frontend is a temporary test interface.
- Routing, traffic, and POI availability depend on external services.
- Suggested stops and travel conditions should be independently verified before departure.

## Future Enhancements

The following are proposed improvements, not implemented features:

- Deterministic route segmentation and itinerary validation.
- Route-corridor POI filtering and stop ranking.
- Interactive maps and route visualization.
- User authentication and persistent conversation storage.
- Production-ready, mobile-first frontend.
- Automated testing, caching, and improved error handling.
- Cloud deployment.

