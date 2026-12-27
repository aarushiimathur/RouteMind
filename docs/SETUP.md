# Development setup

Use Python 3.11+ and Node 22.18+ with npm. Run from the repository root.

```powershell
python -m pip install -r backend/requirements.txt
npm.cmd ci --prefix frontend
```

Use the two .env.example files as templates for missing .env files. Keep real values out of source control. Backend settings are loaded from the process, backend/.env and finally the original root .env in that order.

- backend/.env needs GEMINI_API_KEY and OPENTRIPMAP_API_KEY. TOMTOM_API_KEY is optional. Traffic is disabled if it duplicates a key from another provider. Set SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY for authenticated requests.
- frontend/.env needs VITE_API_URL=http://localhost:8000 and the matching VITE_SUPABASE_URL and VITE_SUPABASE_PUBLISHABLE_KEY. Only publishable values belong here.
- Confirm that the intended project contains the tables and policies in frontend/supabase/migrations. Restart both processes after changing settings.

Run the commands in the [README](../README.md). The standalone test page supports a loopback-only ROUTEMIND_LOCAL=1 mode when Supabase is unconfigured. Never use that mode behind a proxy or in production.

## Checks

```powershell
python -m unittest discover -s backend/tests -t .
node --test frontend/tests/itinerary.test.mjs
npm.cmd run build --prefix frontend
# Optional live check consumes configured provider quota
python -m backend.tests.check_live
```

For a device check, request Bengaluru to Madikeri via Mysuru with lunch. Confirm both via and lunch in Maps. Remove and restore lunch, save, then reopen. For longer routes verify each section starts at the previous destination.
