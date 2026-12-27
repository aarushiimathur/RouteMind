# RouteMind on Vercel

Use [two Vercel projects from the same repository](https://vercel.com/docs/monorepos) on branch `main`. Each project gets a separate production domain. Copy values from your local environment files into Vercel's Production environment, keeping secrets out of Git.

## 1. API

Import the repository with the root directory set to `./` (the repository root). Select [FastAPI](https://vercel.com/docs/frameworks/backend/fastapi). Leave the build and output directory overrides off. The root main.py exposes the app, and requirements.txt includes backend/requirements.txt.

Add these variables using the existing values from the root and backend environment files.

- GEMINI_API_KEY
- OPENTRIPMAP_API_KEY
- TOMTOM_API_KEY
- SUPABASE_URL
- SUPABASE_PUBLISHABLE_KEY

Keep ROUTEMIND_LOCAL unset. Deploy and open `https://<api-domain>/health`. Expect `{"status":"ok"}`. Save the production domain for step 2.

## 2. Frontend

Import the repository again with a different project name and root directory `frontend`. Use [TanStack Start](https://vercel.com/docs/frameworks/full-stack/tanstack-start). Set Install Command to `npm ci` to select package-lock.json, Build Command to `npm run build`, and leave Output Directory on automatic.

- VITE_API_URL = https://<api-domain> (no trailing slash, no /chat)
- VITE_SUPABASE_URL = the same Supabase project URL as the API
- VITE_SUPABASE_PUBLISHABLE_KEY = the same publishable key as the API
- NITRO_PRESET = vercel

Deploy. Use the stable production URL below. Never put private provider keys in VITE_ variables.

## 3. Allow the production frontend

1. Set FRONTEND_ORIGINS on the API project to `https://<frontend-domain>` without a trailing slash. Redeploy the API. For several trusted origins, separate them with commas and no spaces.
2. In Supabase Authentication → URL Configuration, set Site URL to the production frontend URL. Add `https://<frontend-domain>/` to the [redirect allowlist](https://supabase.com/docs/guides/auth/redirect-urls). Keep `http://localhost:8080/` for local development.
3. In the Google OAuth web client, add `https://<frontend-domain>` to Authorized JavaScript origins. Keep the existing Supabase callback `https://<project-ref>.supabase.co/auth/v1/callback` as the authorized redirect URI.
4. Confirm Google sign-in, a route with a via, stop replacement and saving/reopening a trip. Use the existing Supabase tables. Do not rerun the new-project SQL.

After environment variable changes, redeploy the affected project. Use [SETUP.md](SETUP.md) for local development.
