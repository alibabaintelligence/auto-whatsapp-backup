# Call to Message - FastAPI Backend

A minimal FastAPI backend ready for local venv development and deployment to Fly.io.

## Quickstart (local)

```bash
# Create and activate venv (Windows PowerShell)
python -m venv .venv
. .venv/Scripts/Activate.ps1

# Install deps
pip install -r requirements.txt

# Run dev server
uvicorn main.app:app --reload --host 0.0.0.0 --port 8000
```

- Open: `http://localhost:8000`
- Docs: `http://localhost:8000/docs`

## Project layout

```
main/
  app.py        # FastAPI app
requirements.txt
Dockerfile
fly.toml
```

## Deploy to Fly.io

1. Install the Fly CLI and login:
   ```bash
   flyctl auth login
   ```
2. Create an app (replace with your app name):
   ```bash
   flyctl apps create change-me-call-to-message
   ```
3. Update `fly.toml` `app = "..."` with your app name.
4. Deploy:
   ```bash
   flyctl deploy --remote-only
   ```
5. Open the app:
   ```bash
   flyctl open
   ```

## Endpoints
- `/` → basic message + version
- `/health` → `{ "status": "ok" }`

## Notes
- Container listens on port 8080 for Fly.io.
- Uses Gunicorn with Uvicorn workers in production.
