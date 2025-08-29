from __future__ import annotations

import argparse
import json
import httpx


def build_payload(to_phone_number: str) -> dict:
    """Build a test payload for order status change."""
    payload = {
        "to_phone_number": to_phone_number,
        "restaurant_name": "Todo Empanadas",
        "order_id": f"TEST-STATUS-{__import__('datetime').datetime.now().strftime('%Y%m%d%H%M%S')}",
        "new_status": "Preparando"
    }
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description="Test order status change endpoint")
    parser.add_argument("--base-url", default="http://localhost:8000", help="Backend base URL")
    parser.add_argument("--to", default="+15551234567", help="Destination phone in E.164")
    args = parser.parse_args()

    url = f"{args.base_url.rstrip('/')}/send-order-status-change"
    payload = build_payload(args.to)

    print(f"Testing order status change endpoint...")
    print(f"URL: {url}")
    print(f"Payload: {json.dumps(payload, indent=2)}")
    print()

    with httpx.Client(timeout=20) as client:
        try:
            resp = client.post(url, json=payload)
            print(f"Status: {resp.status_code}")
            
            try:
                data = resp.json()
                print(json.dumps(data, ensure_ascii=False, indent=2))
            except Exception:
                print(f"Response text: {resp.text}")
                
        except Exception as e:
            print(f"Error: {e}")


if __name__ == "__main__":
    main()
