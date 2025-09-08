from __future__ import annotations

from datetime import datetime
import re
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from .config import (
    WHATSAPP_SEND_ENABLED,
    WHATSAPP_ORDER_TEMPLATE_NAME,
    WHATSAPP_TEMPLATE_LANGUAGE,
    WHATSAPP_ORDER_STATUS_TEMPLATE_NAME,
    AGENT_LOGGING_ENABLED,
)
from . import whatsapp_client as wa


app = FastAPI(title="LiveKit to WhatsApp API", version="0.1.0")

# Basic logger setup (independent of uvicorn's access logs)
logger = logging.getLogger("whatsapp_backend")
if not logger.handlers:
    handler = logging.StreamHandler()
    formatter = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    handler.setFormatter(formatter)
    logger.addHandler(handler)
logger.setLevel(logging.INFO)


@app.get("/")
def read_root() -> dict:
    return {"message": "API is running", "version": app.version}


@app.get("/health")
def healthcheck() -> dict:
    return {"status": "ok", "whatsapp_send_enabled": WHATSAPP_SEND_ENABLED}


@app.get("/status")
def status_check() -> dict:
    """Detailed status endpoint showing configuration and agent webhook details."""
    from .config import AGENT_BASE_URL, AGENT_LOGGING_ENABLED, AGENT_PHONE_NUMBER_ID, AGENT_ORDERS_STATUS_ENDPOINT, AGENT_CONVERSATIONS_OUTBOUND_ENDPOINT
    
    return {
        "status": "ok",
        "whatsapp_send_enabled": WHATSAPP_SEND_ENABLED,
        "agent_logging_enabled": AGENT_LOGGING_ENABLED,
        "agent_base_url": AGENT_BASE_URL,
        "agent_phone_number_id": AGENT_PHONE_NUMBER_ID,
        "webhook_endpoints": {
            "orders_status": AGENT_ORDERS_STATUS_ENDPOINT,
            "conversations_outbound": AGENT_CONVERSATIONS_OUTBOUND_ENDPOINT
        },
        "phone_utils": {
            "module": "phone_utils.py",
            "features": [
                "E.164 normalization",
                "Legacy Mexican number handling", 
                "Multi-format input support",
                "International number parsing"
            ],
            "default_region": "MX"
        },
        "timestamp": datetime.now().isoformat()
    }

# def _load_restaurant_catalog(restaurant_id: str) -> Tuple[Dict[str, str], Dict[str, str], Dict[Tuple[str, str], str]]:
#     """Load catalog data for name resolution.

#     Returns:
#       item_name_by_id: maps item/combos id -> display name
#       modifier_name_by_id: maps modifier id -> display name
#       modifier_option_name: maps (modifier_id, option_id) -> display name
#     """
#     item_name_by_id: Dict[str, str] = {}
#     modifier_name_by_id: Dict[str, str] = {}
#     modifier_option_name: Dict[Tuple[str, str], str] = {}

#     menu_path = Path.cwd() / restaurant_id / "menu_data.json"
#     if not menu_path.exists():
#         return item_name_by_id, modifier_name_by_id, modifier_option_name
#     try:
#         import json

#         with menu_path.open("r", encoding="utf-8") as f:
#             data = json.load(f)
#         # Categories/items
#         for cat in data.get("categories", []) or []:
#             for it in cat.get("items", []) or []:
#                 if isinstance(it, dict) and it.get("id") and it.get("name"):
#                     item_name_by_id[str(it["id"])]=str(it["name"]) 
#         # Combos top-level
#         for combo in data.get("combos", []) or []:
#             if isinstance(combo, dict) and combo.get("id") and combo.get("name"):
#                 item_name_by_id[str(combo["id"])]=str(combo["name"]) 
#         # Modifiers
#         for mod in data.get("modifiers", []) or []:
#             if isinstance(mod, dict) and mod.get("id") and mod.get("name"):
#                 mod_id = str(mod["id"]) 
#                 modifier_name_by_id[mod_id]=str(mod["name"]) 
#                 for opt in mod.get("options", []) or []:
#                     if isinstance(opt, dict) and opt.get("id") and opt.get("name"):
#                         modifier_option_name[(mod_id, str(opt["id"]))]=str(opt["name"]) 
#     except Exception:
#         return item_name_by_id, modifier_name_by_id, modifier_option_name
#     return item_name_by_id, modifier_name_by_id, modifier_option_name


# ===== Models =====
# --- Disabled temporarily: menu item model ---
# class MenuItem(BaseModel):
#     id: Optional[str] = Field(default=None)
#     name: str
#     price: float = Field(ge=0)


# --- Disabled temporarily: send menu options request model ---
# class SendMenuOptionsRequest(BaseModel):
#     to_phone_number: str
#     restaurant_id: str
#     restaurant_name: Optional[str] = None
#     items: Optional[List[MenuItem]] = None


class SendResponse(BaseModel):
    message_id: str
    status: str


# ===== Order Status Change Template =====

class OrderStatusChangeRequest(BaseModel):
    to_phone_number: str
    restaurant_name: str
    order_id: str
    new_status: str


@app.post("/send-order-status-change", response_model=SendResponse)
async def send_order_status_change(req: OrderStatusChangeRequest) -> SendResponse:
    """Send order status change notification using WhatsApp template.
    
    This endpoint sends a notification when an order status changes (e.g., confirmed, preparing, ready, delivered).
    """
    logger.info("/send-order-status-change incoming to=%s payload=%s", req.to_phone_number, req.model_dump())
    normalized_phone = _require_e164(req.to_phone_number)

    if WHATSAPP_SEND_ENABLED and WHATSAPP_ORDER_STATUS_TEMPLATE_NAME:
        # Map status to Spanish for template display (English stays for agent tracking)
        from main.whatsapp_client import _map_status_to_agent
        display_status = _map_status_to_agent(req.new_status)
        
        logger.info(
            f"/send-order-status-change sending template={WHATSAPP_ORDER_STATUS_TEMPLATE_NAME} lang={WHATSAPP_TEMPLATE_LANGUAGE} "
            f"to={normalized_phone} params=[{{1}}={req.restaurant_name}, {{2}}={req.order_id}, {{3}}={display_status}] (English: {req.new_status})"
        )
        components = wa.build_order_status_template_components(
            restaurant_name=req.restaurant_name,
            order_id=req.order_id,
            new_status=display_status,
        )
        
        # Use the new logging function that saves to agent context
        # Note: We send English status to agent, Spanish status to template
        order_meta = {
            "order_id": req.order_id,
            "restaurant_name": req.restaurant_name,
            "new_status": req.new_status  # Keep English for agent tracking
        }
        
        res = await wa.send_order_status_change_with_logging(
            normalized_phone,
            WHATSAPP_ORDER_STATUS_TEMPLATE_NAME,
            language=WHATSAPP_TEMPLATE_LANGUAGE,
            components=components,
            phone_number_id=None,
            order_meta=order_meta
        )
        
        if res.get("success"):
            mid = res.get("message_id")
            logger.info(f"/send-order-status-change sent message_id={mid}")
            return SendResponse(message_id=mid or "wa_unknown", status="queued")
        logger.error(f"/send-order-status-change send failed status={res.get('status')} error={res.get('error')}")
        raise HTTPException(status_code=res.get("status", 502), detail=res.get("error", "Failed to send"))

    # No fallback - templates are mandatory
    raise HTTPException(status_code=400, detail="WhatsApp template required but not available or failed")


# ===== Additional generic send endpoints (scaffold) =====

class GenericSendRequest(BaseModel):
    to_phone_number: str
    message_type: str = Field(pattern=r"^(text|template|image|document|interactive)$")
    content: Optional[str] = None
    template_name: Optional[str] = None
    language: Optional[str] = "es"
    components: Optional[dict] = None
    media_url: Optional[str] = None
    caption: Optional[str] = None
    header: Optional[str] = None
    buttons: Optional[list] = None
    sections: Optional[list] = None
    phone_number_id: Optional[str] = None


class GenericSendResponse(BaseModel):
    message_id: Optional[str] = None
    status: str
    raw: Optional[dict] = None


@app.post("/send-message", response_model=GenericSendResponse)
async def send_message(req: GenericSendRequest) -> GenericSendResponse:
    normalized_phone = _require_e164(req.to_phone_number)
    if req.message_type == "text":
        if not req.content:
            raise HTTPException(status_code=400, detail="content is required for text")
        res = await wa.send_text_message(normalized_phone, req.content, phone_number_id=req.phone_number_id)
    elif req.message_type == "template":
        if not req.template_name:
            raise HTTPException(status_code=400, detail="template_name is required for template")
        res = await wa.send_template_message(
            normalized_phone,
            req.template_name,
            language=req.language or "es",
            components=req.components,
            phone_number_id=req.phone_number_id,
        )
    elif req.message_type == "image":
        if not req.media_url:
            raise HTTPException(status_code=400, detail="media_url is required for image")
        res = await wa.send_image_message(normalized_phone, req.media_url, caption=req.caption, phone_number_id=req.phone_number_id)
    elif req.message_type == "document":
        if not req.media_url:
            raise HTTPException(status_code=400, detail="media_url is required for document")
        res = await wa.send_document_message(normalized_phone, req.media_url, caption=req.caption, phone_number_id=req.phone_number_id)
    elif req.message_type == "interactive":
        if req.sections:
            res = await wa.send_list_message(
                normalized_phone,
                header=req.header or "",
                body=req.content or "",
                sections=req.sections,
                phone_number_id=req.phone_number_id,
            )
        else:
            res = await wa.send_button_message(
                normalized_phone,
                header=req.header or "",
                body=req.content or "",
                buttons=req.buttons or [],
                phone_number_id=req.phone_number_id,
            )
    else:
        raise HTTPException(status_code=400, detail="Unsupported message_type")

    if res.get("success"):
        return GenericSendResponse(message_id=res.get("message_id"), status="queued", raw=res.get("raw"))
    raise HTTPException(status_code=res.get("status", 502), detail=res.get("error", "Failed to send"))


# ===== Manual order confirmation endpoint (no catalog dependency) =====

class ManualOrderTemplateRequest(BaseModel):
    to_phone_number: str
    restaurant_name: str
    order_id: str
    customer_name: str = Field(description="Customer's first name (will be used in order ID display)")
    items_text: str = Field(description="Multi-line items summary, e.g. '2× Carne Picante\\n1× Combo Goleador'")
    total: float | str = Field(description="Total amount, numeric or preformatted string like '$190.00'")
    order_type: Optional[str] = Field(default=None, description="pickup | delivery (optional)")


@app.post("/send-confirmed-order-manual", response_model=SendResponse)
async def send_confirmed_order_manual(req: ManualOrderTemplateRequest) -> SendResponse:
    """Send order confirmation using direct fields; bypasses menu_data.json.

    Uses the configured template when available; otherwise falls back to styled free-form text.
    """
    logger.info("/send-confirmed-order-manual incoming to=%s payload=%s", req.to_phone_number, req.model_dump())
    normalized_phone = _require_e164(req.to_phone_number)

    # Prepare values
    if isinstance(req.total, (int, float)):
        total_text = f"${float(req.total):.2f}"
    else:
        total_text = str(req.total)

    # Emoji decorate order type (optional)
    order_type_text: str = ""
    if req.order_type:
        ot_raw = req.order_type.strip().lower()
        if ot_raw in ("delivery", "entrega"):
            order_type_text = "🚚 Entrega"
        elif ot_raw in ("pickup", "recoger", "para recoger", "takeout"):
            order_type_text = "🛍️ Para recoger"
        else:
            order_type_text = req.order_type

    if WHATSAPP_SEND_ENABLED and WHATSAPP_ORDER_TEMPLATE_NAME:
        logger.info(
            f"/send-confirmed-order-manual sending template={WHATSAPP_ORDER_TEMPLATE_NAME} lang={WHATSAPP_TEMPLATE_LANGUAGE} "
            f"to={normalized_phone} params=[{{1}}={req.restaurant_name}, {{2}}={req.order_id} - {req.customer_name.split()[0]}, {{3}}={order_type_text}, {{4}}=<items>, {{5}}={total_text}]"
        )
        components = wa.build_order_template_components(
            restaurant_name=req.restaurant_name,
            order_id=req.order_id,
            customer_name=req.customer_name,
            order_type=order_type_text,
            items_text=req.items_text,
            total_text=total_text,
        )
        
        # Use the new logging function that saves to agent context
        order_meta = {
            "order_id": req.order_id,
            "restaurant_name": req.restaurant_name,
            "customer_name": req.customer_name,
            "order_type": order_type_text,
            "items_text": req.items_text,
            "total": req.total
        }
        
        res = await wa.send_order_confirmation_with_logging(
            normalized_phone,
            WHATSAPP_ORDER_TEMPLATE_NAME,
            language=WHATSAPP_TEMPLATE_LANGUAGE,
            components=components,
            phone_number_id=None,
            order_meta=order_meta
        )
        
        if res.get("success"):
            mid = res.get("message_id")
            logger.info(f"/send-confirmed-order-manual sent message_id={mid}")
            return SendResponse(message_id=mid or "wa_unknown", status="queued")
        logger.error(f"/send-confirmed-order-manual send failed status={res.get('status')} error={res.get('error')}")
        raise HTTPException(status_code=res.get("status"), detail=res.get("error", "Failed to send"))

    # No fallback - templates are mandatory
    raise HTTPException(status_code=400, detail="WhatsApp template required but not available or failed")


# ===== Helper Functions =====

from .phone_utils import normalize_phone_number


def _require_e164(phone_number: str, field_name: str = "to_phone_number") -> None:
    """
    Validates and normalizes phone number to E.164 format.
    Uses sophisticated phone number parsing with fallback strategies.
    """
    normalized = normalize_phone_number(phone_number)
    if not normalized:
        raise HTTPException(
            status_code=400, 
            detail=f"{field_name} must be a valid phone number that can be normalized to E.164 format"
        )
    
    # Update the phone number to the normalized version for consistent processing
    # This ensures all downstream operations use the same format
    if hasattr(phone_number, '__dict__'):  # If it's a Pydantic model field
        setattr(phone_number, '_normalized_value', normalized)
    return normalized


# --- Disabled temporarily: /send-menu-options endpoint ---
# @app.post("/send-menu-options", response_model=SendResponse)
# def send_menu_options(payload: SendMenuOptionsRequest) -> SendResponse:
#     _require_e164(payload.to_phone_number)
#     # If items are not provided, attempt to load from ./<restaurant_id>/menu_data.json
#     loaded_from_file = False
#     if not payload.items:
#         menu_data = _load_menu_data(payload.restaurant_id)
#         loaded_from_file = True
#     if not payload.items or len(payload.items) == 0:
#         raise HTTPException(status_code=400, detail="No items provided and none found in menu_data.json")
#
#     # Placeholder: here you would assemble the WhatsApp body and send via your provider
#     logger.info(
#         f"/send-menu-options to={payload.to_phone_number} restaurant_id={payload.restaurant_id} "
#         f"items={len(payload.items)} source={'file' if loaded_from_file else 'request'}"
#     )
#     return _simulate_whatsapp_send(payload.model_dump())