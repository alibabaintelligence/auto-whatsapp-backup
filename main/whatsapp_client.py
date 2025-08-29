from __future__ import annotations

import asyncio
from typing import Any, Dict, Optional

import httpx
import re

from .config import (
    WHATSAPP_ACCESS_TOKEN,
    WHATSAPP_API_VERSION,
    WHATSAPP_PHONE_NUMBER_ID,
    WHATSAPP_MAX_RETRIES,
    WHATSAPP_TIMEOUT_SECONDS,
    WHATSAPP_SEND_ENABLED,
)


def _api_base(phone_number_id: Optional[str] = None) -> str:
    pnid = phone_number_id or WHATSAPP_PHONE_NUMBER_ID
    if not pnid:
        raise ValueError("PHONE_NUMBER_ID is not configured")
    return f"https://graph.facebook.com/{WHATSAPP_API_VERSION}/{pnid}"


def _headers() -> Dict[str, str]:
    if not WHATSAPP_ACCESS_TOKEN:
        raise ValueError("WHATSAPP_ACCESS_TOKEN is not configured")
    return {
        "Authorization": f"Bearer {WHATSAPP_ACCESS_TOKEN}",
        "Content-Type": "application/json",
    }


async def _post_json(path: str, body: Dict[str, Any]) -> Dict[str, Any]:
    if not WHATSAPP_SEND_ENABLED:
        # Simulated response structure
        return {"success": True, "message_id": f"wa_simulated_{asyncio.get_event_loop().time()}"}
    timeout = httpx.Timeout(WHATSAPP_TIMEOUT_SECONDS)
    async with httpx.AsyncClient(timeout=timeout) as client:
        last_exc: Optional[Exception] = None
        for attempt in range(WHATSAPP_MAX_RETRIES):
            try:
                resp = await client.post(path, headers=_headers(), json=body)
                if resp.status_code == 429:
                    # Rate-limited: exponential backoff
                    await asyncio.sleep(2 ** attempt)
                    continue
                data = resp.json()
                if 200 <= resp.status_code < 300:
                    # Cloud API returns messages data
                    mid = None
                    try:
                        mid = data.get("messages", [{}])[0].get("id")
                    except Exception:
                        pass
                    return {"success": True, "message_id": mid, "raw": data}
                return {"success": False, "status": resp.status_code, "error": data}
            except Exception as exc:  # network or parse errors
                last_exc = exc
                await asyncio.sleep(2 ** attempt)
        if last_exc:
            return {"success": False, "error": str(last_exc)}
        return {"success": False, "error": "Unknown error"}


async def send_text_message(phone_number: str, message: str, *, phone_number_id: Optional[str] = None) -> Dict[str, Any]:
    body = {
        "messaging_product": "whatsapp",
        "to": phone_number,
        "type": "text",
        "text": {"preview_url": False, "body": message[:4096]},
    }
    return await _post_json(f"{_api_base(phone_number_id)}/messages", body)


async def send_template_message(
    phone_number: str,
    template_name: str,
    *,
    language: str = "es",
    components: Optional[Dict[str, Any]] = None,
    phone_number_id: Optional[str] = None,
) -> Dict[str, Any]:
    body = {
        "messaging_product": "whatsapp",
        "to": phone_number,
        "type": "template",
        "template": {
            "name": template_name,
            "language": {"code": language},
        },
    }
    if components:
        body["template"]["components"] = components
    return await _post_json(f"{_api_base(phone_number_id)}/messages", body)


_WS_CLEAN_RE = re.compile(r"[\t\r\n]+")


def _sanitize_template_param_value(value: str) -> str:
    # Replace newlines/tabs with a concise separator and collapse whitespace
    cleaned = _WS_CLEAN_RE.sub(" | ", str(value))
    cleaned = re.sub(r"\s+", " ", cleaned)
    # Trim and cap length
    cleaned = cleaned.strip()[:1024]
    return cleaned


def build_order_template_components(
    *,
    restaurant_name: str,
    order_id: str,
    order_type: Optional[str],
    items_text: str,
    total_text: str,
) -> Dict[str, Any]:
    # Example body parameters order: restaurant, order_id, order_type, items bloc, total
    body_params: list[Dict[str, Any]] = [
        {"type": "text", "text": _sanitize_template_param_value(restaurant_name)},
        {"type": "text", "text": _sanitize_template_param_value(order_id)},
        {"type": "text", "text": _sanitize_template_param_value(order_type or "")},
        {"type": "text", "text": _sanitize_template_param_value(items_text)},
        {"type": "text", "text": _sanitize_template_param_value(total_text)},
    ]
    # WhatsApp Cloud API expects an array of components, each with a required "type".
    # We only send the body component here; header/footer are part of the static template text.
    return [
        {
            "type": "body",
            "parameters": body_params,
        }
    ]


def build_order_status_template_components(
    *,
    restaurant_name: str,
    order_id: str,
    new_status: str,
) -> Dict[str, Any]:
    """Build template components for order status change notifications.
    
    Template parameters order: restaurant_name, order_id, new_status
    """
    body_params: list[Dict[str, Any]] = [
        {"type": "text", "text": _sanitize_template_param_value(restaurant_name)},
        {"type": "text", "text": _sanitize_template_param_value(order_id)},
        {"type": "text", "text": _sanitize_template_param_value(new_status)},
    ]
    
    return [
        {
            "type": "body",
            "parameters": body_params,
        }
    ]


async def send_image_message(
    phone_number: str,
    image_url: str,
    *,
    caption: Optional[str] = None,
    phone_number_id: Optional[str] = None,
) -> Dict[str, Any]:
    body = {
        "messaging_product": "whatsapp",
        "to": phone_number,
        "type": "image",
        "image": {"link": image_url},
    }
    if caption:
        body["image"]["caption"] = caption[:1024]
    return await _post_json(f"{_api_base(phone_number_id)}/messages", body)


async def send_document_message(
    phone_number: str,
    document_url: str,
    *,
    filename: Optional[str] = None,
    caption: Optional[str] = None,
    phone_number_id: Optional[str] = None,
) -> Dict[str, Any]:
    body = {
        "messaging_product": "whatsapp",
        "to": phone_number,
        "type": "document",
        "document": {"link": document_url},
    }
    if filename:
        body["document"]["filename"] = filename
    if caption:
        body["document"]["caption"] = caption[:1024]
    return await _post_json(f"{_api_base(phone_number_id)}/messages", body)


# Interactive: simple button and list examples
async def send_button_message(
    phone_number: str,
    header: str,
    body: str,
    buttons: list,
    *,
    phone_number_id: Optional[str] = None,
) -> Dict[str, Any]:
    # Cloud API interactive messages
    body_json = {
        "messaging_product": "whatsapp",
        "to": phone_number,
        "type": "interactive",
        "interactive": {
            "type": "button",
            "header": {"type": "text", "text": header[:60]},
            "body": {"text": body[:1024]},
            "action": {"buttons": buttons},
        },
    }
    return await _post_json(f"{_api_base(phone_number_id)}/messages", body_json)


async def send_list_message(
    phone_number: str,
    header: str,
    body: str,
    sections: list,
    *,
    phone_number_id: Optional[str] = None,
) -> Dict[str, Any]:
    body_json = {
        "messaging_product": "whatsapp",
        "to": phone_number,
        "type": "interactive",
        "interactive": {
            "type": "list",
            "header": {"type": "text", "text": header[:60]},
            "body": {"text": body[:1024]},
            "action": {"sections": sections},
        },
    }
    return await _post_json(f"{_api_base(phone_number_id)}/messages", body_json)


async def mark_message_read(message_id: str, *, phone_number_id: Optional[str] = None) -> Dict[str, Any]:
    body = {"messaging_product": "whatsapp", "status": "read", "message_id": message_id}
    return await _post_json(f"{_api_base(phone_number_id)}/messages", body)