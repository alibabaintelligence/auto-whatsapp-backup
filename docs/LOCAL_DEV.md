## Local Development & Testing

### 1) Setup
```powershell
python -m venv .venv
. .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Optional: create `.env` in project root (auto-loaded):
```
WHATSAPP_ACCESS_TOKEN=EAAB...your_token
WHATSAPP_PHONE_NUMBER_ID=123456789012345
WHATSAPP_API_VERSION=v23.0
```

### 2) Run the server
```powershell
uvicorn main.app:app --host 127.0.0.1 --port 8000 --reload
```

Health check:
```powershell
iwr http://127.0.0.1:8000/health | select -ExpandProperty Content
```

### 3) Send a test confirmed order
```powershell
python scripts/send_confirmed_order_test.py --base-url http://127.0.0.1:8000 --to "+15551234567"
```

Expected result:
```json
{ "message_id": "wamid... or wa_simulated_...", "status": "queued" }
```

Notes:
- If env vars are set, the backend sends a real WhatsApp message; otherwise it simulates.
- Outside the 24h session, use the generic `POST /send-message` with a pre-approved template.


