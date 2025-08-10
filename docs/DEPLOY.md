## Deploy to Fly.io

### 1) Requirements
- Fly CLI installed and logged in: `flyctl auth login`
- A unique app name (e.g., `livekit-whatsapp-backend`)

### 2) Configure app
`fly.toml` is already configured to listen on internal port `8080` and run Gunicorn.

Optional health check:
```toml
[checks.http]
  port = 8080
  method = "get"
  path = "/health"
  interval = "10s"
  timeout = "2s"
  grace_period = "15s"
```

### 3) Create app (if not existing)
```bash
flyctl apps create livekit-whatsapp-backend
```

### 4) Set secrets (required for real WhatsApp sends)
```bash
flyctl secrets set \
  WHATSAPP_ACCESS_TOKEN="EAAB..." \
  WHATSAPP_PHONE_NUMBER_ID="123456789012345" \
  WHATSAPP_API_VERSION="v23.0"
```

### 5) Deploy
```bash
flyctl deploy --remote-only
```

### 6) Verify
```bash
flyctl open
flyctl logs
```

### 7) Test (production URL)
```bash
curl -X POST https://<your-app>.fly.dev/send-confirmed-order \
  -H "Content-Type: application/json" \
  -d '{
    "to_phone_number": "+15551234567",
    "restaurant_id": "todo_empanadas",
    "restaurant_name": "Todo Empanadas",
    "order_details": { "order_id": "TEST-ORD-1", "items": [{"item_id":"emp","quantity":2,"price":35.0}], "summary": {"total": 70.0} }
  }'
```


