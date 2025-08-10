# LiveKit → WhatsApp Messaging API

Public base URL: [https://livekit-whatsapp-backend.fly.dev/](https://livekit-whatsapp-backend.fly.dev/)

- Health: `GET /health` → `{ "status": "ok", "whatsapp_send_enabled": bool }`
- Send order confirmation: `POST /send-confirmed-order`
- Generic sender: `POST /send-message` (text/template/image/document/interactive)

Note: Phone numbers must be E.164 (e.g. `+15551234567`). Outside the 24‑hour session window, use a pre‑approved template instead of free‑form text.

---

## Send Confirmed Order
Endpoint: `POST /send-confirmed-order`

Sends a formatted WhatsApp text message with emojis and bold styling. If the backend has valid WhatsApp Cloud API credentials, it sends a real message and returns a `wamid`. Otherwise, it simulates.

Request body (minimal):
```json
{
  "to_phone_number": "+15551234567",
  "restaurant_id": "todo_empanadas",
  "restaurant_name": "Todo Empanadas",
  "order_details": {
    "order_id": "TEST-ORD-1",
    "items": [
      { "item_id": "emp_carne_picante", "quantity": 2, "price": 35.0 }
    ],
    "summary": { "total": 70.0 },
    "order_type": "pickup"
  }
}
```

Curl example (production):
```bash
curl -X POST https://livekit-whatsapp-backend.fly.dev/send-confirmed-order \
  -H "Content-Type: application/json" \
  -d '{
    "to_phone_number": "+15551234567",
    "restaurant_id": "todo_empanadas",
    "restaurant_name": "Todo Empanadas",
    "order_details": {
      "order_id": "TEST-ORD-1",
      "items": [
        { "item_id": "emp_carne_picante", "quantity": 2, "price": 35.0 }
      ],
      "summary": { "total": 70.0 },
      "order_type": "pickup"
    }
  }'
```

Response (success):
```json
{ "message_id": "wamid.HBgL...", "status": "queued" }
```

What the recipient sees
- A concise message including: restaurant name, confirmation number, list of items (with quantities/modifiers), and total.

---

## Generic Sender (Optional)
Endpoint: `POST /send-message`

Schema (subset):
```json
{
  "to_phone_number": "+15551234567",
  "message_type": "text|template|image|document|interactive",
  "content": "Hola!",                     
  "template_name": "order_confirmation_v1", 
  "language": "es",                        
  "components": {...},                      
  "media_url": "https://...",              
  "caption": "opc",                         
  "header": "opc",                          
  "buttons": [...],                          
  "sections": [...]                          
}
```

Examples
- Text
```bash
curl -X POST https://livekit-whatsapp-backend.fly.dev/send-message \
  -H "Content-Type: application/json" \
  -d '{"to_phone_number":"+15551234567","message_type":"text","content":"Hola!"}'
```

- Template (for conversations outside 24h window)
```bash
curl -X POST https://livekit-whatsapp-backend.fly.dev/send-message \
  -H "Content-Type: application/json" \
  -d '{
    "to_phone_number":"+15551234567",
    "message_type":"template",
    "template_name":"order_confirmation_v1",
    "language":"es",
    "components": {
      "body": {
        "parameters": [
          {"type":"text","text":"Todo Empanadas"},
          {"type":"text","text":"TEST-ORD-1"},
          {"type":"text","text":"$70.00"}
        ]
      }
    }
  }'
```

---

## Logging and Errors
- Success: `{ "message_id": "wamid...", "status": "queued" }`
- Errors return HTTP `4xx/5xx` with a JSON body detailing the provider error.

---

## Other Docs
- Local development/testing: `docs/LOCAL_DEV.md`
- Deployment (Fly.io): `docs/DEPLOY.md`

## Notes
- Container listens on port 8080 for Fly.io.
- Uses Gunicorn with Uvicorn workers in production.
