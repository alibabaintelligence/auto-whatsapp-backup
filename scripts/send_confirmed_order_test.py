from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone

import httpx


def build_payload(to_phone_number: str) -> dict:
    now_iso = datetime.now(timezone.utc).isoformat()
    items = [
        {
            "item_id": "emp_carne_picante",
            "quantity": 2,
            "modifiers": [],
            "combo_components": [],
            "price": 35.0,
        },
        {
            "item_id": "combo_goleador",
            "quantity": 1,
            "modifiers": ["soda:coca_cola"],
            "combo_components": [
                {"name": "Carne Picante", "empanada_id": "carne_picante", "type": "empanada"},
                {"name": "Jamón con Queso", "empanada_id": "jamon_con_queso", "type": "empanada"},
                {"name": "Coca-Cola", "modifier_type": "soda", "modifier_option": "coca_cola", "type": "modifier"},
            ],
            "price": 120.0,
        },
    ]
    total = sum(it["price"] for it in items)
    payload = {
        "to_phone_number": to_phone_number,
        "restaurant_id": "todo_empanadas",
        "restaurant_name": "Todo Empanadas",
        "order_details": {
            "order_id": f"CALL_ORDERTAKER-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}",
            "timestamp": now_iso,
            "customer": {"name": "Juan Pérez", "phone": to_phone_number},
            "items": items,
            "summary": {"subtotal": total, "total": total, "items_count": 3},
            "status": "pending",
            "order_type": "pickup",
            "notes": "",
        },
    }
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description="Send a test confirmed order to the backend")
    parser.add_argument("--base-url", default="http://localhost:8000", help="Backend base URL")
    parser.add_argument("--to", default="+528342870544", help="Destination phone in E.164")
    args = parser.parse_args()

    url = f"{args.base_url.rstrip('/')}/send-confirmed-order"
    payload = build_payload(args.to)

    with httpx.Client(timeout=20) as client:
        resp = client.post(url, json=payload)
        try:
            data = resp.json()
        except Exception:
            data = {"text": resp.text}
        print(f"Status: {resp.status_code}")
        print(json.dumps(data, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()


