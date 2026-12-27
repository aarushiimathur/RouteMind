# Architecture

The React client authenticates with Supabase and persists chats and saved trips there. It sends travel requests only to FastAPI. The trip timeline reads structured routeMind records and supports the older plain-text format.

1. backend/app/main.py validates requests using models/schemas.py and core/auth.py.
2. ai/gemini_client.py uses ai/prompts.py and ai/tools.py to identify required locations and select stops.
3. places/geocode.py and places/opentripmap.py resolve places and search for nearby services.
4. routing/osrm.py calculates driving legs, geometry and Google Maps URLs. routing/navigation.py validates stop order, handles edits and estimates daily timing. routing/tomtom.py provides optional first-day traffic.
5. The Leaflet preview displays simplified geometry. Each Maps section includes up to three intermediate stops. The desktop link supports up to nine. Open each section manually. Google Maps can recalculate roads.

Estimated breaks are 40 minutes for meals, 10 for fuel or toilets and 30 for optional sightseeing. Overnight stays are excluded. A warning appears above 20 minutes of additional driving per day. Current traffic is separate from the estimate.
