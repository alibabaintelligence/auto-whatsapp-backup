from __future__ import annotations

import asyncio
from typing import Any, Dict, Optional

import httpx
import re

from .config import (
    WHATSAPP_ACCESS_TOKEN,
    WHATSAPP_API_VERSION,
    WHATSAPP_MAX_RETRIES,
    WHATSAPP_TIMEOUT_SECONDS,
    WHATSAPP_SEND_ENABLED,
    AGENT_LOGGING_ENABLED,
    AGENT_BASE_URL,
    AGENT_PHONE_NUMBER_ID,
    AGENT_ORDERS_STATUS_ENDPOINT,
    AGENT_CONVERSATIONS_OUTBOUND_ENDPOINT,
)


def _api_base(phone_number_id: Optional[str] = None) -> str:
    pnid = phone_number_id or AGENT_PHONE_NUMBER_ID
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


async def _sync_order_status_with_agent(
    customer_phone: str,
    order_id: str,
    new_status: str,
    meta: Dict[str, Any] = None
) -> bool:
    """Sync order status with WhatsApp agent for order tracking and management."""
    
    if not AGENT_LOGGING_ENABLED:
        return False
    
    payload = {
        "phone_number_id": AGENT_PHONE_NUMBER_ID,
        "phone_number": customer_phone,
        "order_id": order_id,
        "new_status": new_status,
        "meta": meta or {}
    }
    
    print(f"📤 Syncing order status with agent:")
    print(f"   URL: {AGENT_ORDERS_STATUS_ENDPOINT}")
    print(f"   Payload: {payload}")
    
    try:
        timeout = httpx.Timeout(10.0)
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.post(AGENT_ORDERS_STATUS_ENDPOINT, json=payload)
            
            if response.status_code == 200:
                result = response.json()
                print(f"✅ Order status synced with agent: {result}")
                return True
            else:
                print(f"❌ Failed to sync order status: {response.status_code} - {response.text}")
                return False
                
    except Exception as e:
        print(f"❌ Error syncing order status: {e}")
        return False


async def _log_message_to_agent(
    customer_phone: str,
    message_text: str,
    purpose: str,
    meta: Dict[str, Any] = None
) -> bool:
    """Log automated message to Todo Empanadas WhatsApp agent for conversation context awareness."""
    
    if not AGENT_LOGGING_ENABLED:
        return False
    
    payload = {
        "phone_number_id": AGENT_PHONE_NUMBER_ID,  # Todo Empanadas
        "phone_number": customer_phone,
        "message": message_text,
        "purpose": purpose,
        "meta": meta or {}
    }
    
    # Log the exact payload being sent to the agent
    print(f"📤 Sending payload to agent webhook:")
    print(f"   URL: {AGENT_CONVERSATIONS_OUTBOUND_ENDPOINT}")
    print(f"   Payload: {payload}")
    
    try:
        timeout = httpx.Timeout(10.0)
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.post(AGENT_CONVERSATIONS_OUTBOUND_ENDPOINT, json=payload)
            
            if response.status_code == 200:
                result = response.json()
                print(f"✅ Message logged to agent: {result}")
                return True
            else:
                print(f"❌ Failed to log message to agent: {response.status_code} - {response.text}")
                return False
                
    except Exception as e:
        print(f"❌ Error logging message to agent: {e}")
        return False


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
    customer_name: str,
    order_type: Optional[str],
    items_text: str,
    total_text: str,
) -> Dict[str, Any]:
    # Format order ID as "order_id - FirstName" (e.g., "RIKO-md34m23 - Jose")
    formatted_order_id = f"{order_id} - {customer_name.split()[0]}" if customer_name else order_id
    
    # Example body parameters order: restaurant, order_id, order_type, items bloc, total
    body_params: list[Dict[str, Any]] = [
        {"type": "text", "text": _sanitize_template_param_value(restaurant_name)},
        {"type": "text", "text": _sanitize_template_param_value(formatted_order_id)},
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


async def send_order_confirmation_with_logging(
    phone_number: str,
    template_name: str,
    language: str = "es",
    components: Optional[Dict[str, Any]] = None,
    phone_number_id: Optional[str] = None,
    order_meta: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """Send order confirmation and sync with WhatsApp agent for full order tracking."""
    
    # Send the WhatsApp message
    result = await send_template_message(
        phone_number, template_name, language=language, 
        components=components, phone_number_id=phone_number_id
    )
    
    # If message was sent successfully, sync with agent (TWO webhook calls as per guide)
    if result.get("success") and order_meta:
        # 1. Sync order status with agent for order tracking
        await _sync_order_status_with_agent(
            customer_phone=phone_number,
            order_id=order_meta.get("order_id"),
            new_status="accept",  # Maps to "Confirmado" in agent
            meta={
                "restaurant": order_meta.get("restaurant_name"),
                "total": order_meta.get("total"),
                "order_type": order_meta.get("order_type")
            }
        )
        
        # 2. Log the message for agent conversation context
        message_text = _build_order_confirmation_message(order_meta)
        await _log_message_to_agent(
            customer_phone=phone_number,
            message_text=message_text,
            purpose="confirmation_sent",
            meta={
                "order_id": order_meta.get("order_id"),
                "restaurant": order_meta.get("restaurant_name")
            }
        )
    
    return result


async def send_order_status_change_with_logging(
    phone_number: str,
    template_name: str,
    language: str = "es",
    components: Optional[Dict[str, Any]] = None,
    phone_number_id: Optional[str] = None,
    order_meta: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """Send order status change and sync with WhatsApp agent for order tracking."""
    
    # Send the WhatsApp message
    result = await send_template_message(
        phone_number, template_name, language=language, 
        components=components, phone_number_id=phone_number_id
    )
    
    # If message was sent successfully, sync with agent (TWO webhook calls as per guide)
    if result.get("success") and order_meta:
        # 1. Sync order status with agent for order tracking
        await _sync_order_status_with_agent(
            customer_phone=phone_number,
            order_id=order_meta.get("order_id"),
            new_status=order_meta.get("new_status"),
            meta={
                "restaurant": order_meta.get("restaurant_name")
            }
        )
        
        # 2. Log the message for agent conversation context
        message_text = _build_order_status_message(order_meta)
        purpose = "order_cancellation" if order_meta.get("new_status") == "cancelled" else "order_status_update"
        
        await _log_message_to_agent(
            customer_phone=phone_number,
            message_text=message_text,
            purpose=purpose,
            meta={
                "order_id": order_meta.get("order_id"),
                "restaurant": order_meta.get("restaurant_name"),
                "new_status": order_meta.get("new_status")
            }
        )
    
    return result


def _build_order_confirmation_message(order_meta: Dict[str, Any]) -> str:
    """Build the order confirmation message text for agent logging."""
    restaurant_name = order_meta.get("restaurant_name", "Restaurante")
    order_id = order_meta.get("order_id", "")
    customer_name = order_meta.get("customer_name", "")
    order_type = order_meta.get("order_type", "")
    items_text = order_meta.get("items_text", "")
    total = order_meta.get("total", 0)
    
    # Format order ID with customer name
    formatted_order_id = f"{order_id} - {customer_name.split()[0]}" if customer_name else order_id
    
    lines = [
        f"✅ ¡Gracias por tu pedido en *{restaurant_name}*! ",
        f"🧾 Confirmación: *#{formatted_order_id}*",
    ]
    
    if order_type:
        lines.append(order_type)
    
    lines.extend([
        "", "*Resumen:*", items_text, "", 
        f"💵 Total: *${float(total):.2f}*" if isinstance(total, (int, float)) else f"💵 Total: *{total}*",
        "", "🙌 ¡Gracias por tu preferencia!"
    ])
    
    return "\n".join(lines)


def _map_status_to_agent(status: str) -> str:
    """Map internal status values to agent status values."""
    status_mapping = {
        "accept": "Confirmado",
        "deny": "Rechazado", 
        "ready": "Listo",
        "sent": "Enviado",
        "delivered": "Entregado",
        "cancelled": "Cancelado"
    }
    return status_mapping.get(status, status)


def _build_order_status_message(order_meta: Dict[str, Any]) -> str:
    """Build the order status message text for agent logging."""
    restaurant_name = order_meta.get("restaurant_name", "Restaurante")
    order_id = order_meta.get("order_id", "")
    new_status = order_meta.get("new_status", "")
    
    # Map status to display format
    display_status = _map_status_to_agent(new_status)
    
    lines = [
        "📋 *Nuevo Estado de Pedido*",
        "",
        f"🏪 Restaurante: {restaurant_name}",
        f"🧾 ID de Pedido: #{order_id}",
        f"🔄 *Nuevo Estado: {display_status}*",
        "",
        "🤖 Este es un mensaje automático; 🔐 por favor, no compartas datos sensibles."
    ]
    
    return "\n".join(lines)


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