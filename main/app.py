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
    WHATSAPP_PHONE_NUMBER_ID,
    WHATSAPP_ORDER_TEMPLATE_NAME,
    WHATSAPP_TEMPLATE_LANGUAGE,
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


@app.on_event("startup")
def on_startup() -> None:
    logger.info(f"Startup: whatsapp_send_enabled={WHATSAPP_SEND_ENABLED}")


def _load_restaurant_catalog(restaurant_id: str) -> Tuple[Dict[str, str], Dict[str, str], Dict[Tuple[str, str], str]]:
    """Load catalog data for name resolution.

    Returns:
      item_name_by_id: maps item/combos id -> display name
      modifier_name_by_id: maps modifier id -> display name
      modifier_option_name: maps (modifier_id, option_id) -> display name
    """
    item_name_by_id: Dict[str, str] = {}
    modifier_name_by_id: Dict[str, str] = {}
    modifier_option_name: Dict[Tuple[str, str], str] = {}

    menu_path = Path.cwd() / restaurant_id / "menu_data.json"
    if not menu_path.exists():
        return item_name_by_id, modifier_name_by_id, modifier_option_name
    try:
        import json

        with menu_path.open("r", encoding="utf-8") as f:
            data = json.load(f)
        # Categories/items
        for cat in data.get("categories", []) or []:
            for it in cat.get("items", []) or []:
                if isinstance(it, dict) and it.get("id") and it.get("name"):
                    item_name_by_id[str(it["id"])]=str(it["name"]) 
        # Combos top-level
        for combo in data.get("combos", []) or []:
            if isinstance(combo, dict) and combo.get("id") and combo.get("name"):
                item_name_by_id[str(combo["id"])]=str(combo["name"]) 
        # Modifiers
        for mod in data.get("modifiers", []) or []:
            if isinstance(mod, dict) and mod.get("id") and mod.get("name"):
                mod_id = str(mod["id"]) 
                modifier_name_by_id[mod_id]=str(mod["name"]) 
                for opt in mod.get("options", []) or []:
                    if isinstance(opt, dict) and opt.get("id") and opt.get("name"):
                        modifier_option_name[(mod_id, str(opt["id"]))]=str(opt["name"]) 
    except Exception:
        return item_name_by_id, modifier_name_by_id, modifier_option_name
    return item_name_by_id, modifier_name_by_id, modifier_option_name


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


class ConfirmedOrderItem(BaseModel):
    item_id: str
    quantity: int = Field(ge=1)
    modifiers: Optional[List[str]] = None
    combo_components: Optional[List[Any]] = None
    price: float = Field(ge=0)


class OrderSummary(BaseModel):
    subtotal: Optional[float] = None
    total: float = Field(ge=0)
    items_count: Optional[int] = None


class CustomerInfo(BaseModel):
    name: Optional[str] = None
    phone: Optional[str] = None


class OrderDetails(BaseModel):
    order_id: str
    timestamp: Optional[datetime] = None
    customer: Optional[CustomerInfo] = None
    items: List[ConfirmedOrderItem]
    summary: OrderSummary
    status: Optional[str] = None
    order_type: Optional[str] = None
    notes: Optional[str] = None


class SendConfirmedOrderRequest(BaseModel):
    to_phone_number: str
    restaurant_id: str
    restaurant_name: Optional[str] = None
    order_details: OrderDetails


def _simulate_whatsapp_send(_: dict) -> SendResponse:
    ts = datetime.utcnow().strftime("%Y%m%d%H%M%S%f")
    return SendResponse(message_id=f"wa_simulated_{ts}", status="queued")


_E164_RE = re.compile(r"^\+[1-9]\d{7,14}$")


def _require_e164(phone_number: str, field_name: str = "to_phone_number") -> None:
    if not isinstance(phone_number, str) or not _E164_RE.match(phone_number):
        raise HTTPException(status_code=400, detail=f"{field_name} must be E.164 format (e.g., +15551234567)")


def _compose_confirmed_order_text(req: "SendConfirmedOrderRequest") -> str:
    name = req.restaurant_name or req.restaurant_id
    od = req.order_details
    lines: List[str] = []
    item_name_by_id, modifier_name_by_id, modifier_option_name = _load_restaurant_catalog(req.restaurant_id)

    # Header
    lines.append(f"✅ ¡Gracias por tu pedido en *{name}*! ")
    lines.append(f"🧾 Confirmación: *#{od.order_id}*")

    # Order type hint
    order_type = (od.order_type or "").strip().lower()
    if order_type in ("delivery", "entrega"):
        lines.append("🚚 Tipo: Entrega")
    elif order_type in ("pickup", "recoger", "para recoger", "takeout"):
        lines.append("🛍️ Tipo: Para recoger")

    # Items
    lines.append("")
    lines.append("*Resumen:*")
    for it in od.items:
        readable = item_name_by_id.get(it.item_id) or it.item_id.replace("_", " ").title()
        details: List[str] = []
        # Modifiers like "soda:coca_cola"
        if it.modifiers:
            resolved_mods: List[str] = []
            for mod in it.modifiers:
                if isinstance(mod, str) and ":" in mod:
                    mod_id, opt_id = mod.split(":", 1)
                    mod_label = modifier_name_by_id.get(mod_id, mod_id)
                    opt_label = modifier_option_name.get((mod_id, opt_id), opt_id.replace("_", " ").title())
                    resolved_mods.append(f"{mod_label}: {opt_label}")
                else:
                    resolved_mods.append(str(mod))
            if resolved_mods:
                details.append("; ".join(resolved_mods))
        # Combo components
        if it.combo_components:
            comp_names: List[str] = []
            for c in it.combo_components:
                comp_n = None
                if isinstance(c, dict):
                    # Prefer explicit name; or map by empanada_id if present
                    comp_n = c.get("name") or item_name_by_id.get(str(c.get("empanada_id") or ""))
                    if not comp_n:
                        comp_n = str(c.get("empanada_id") or c.get("modifier_option") or "").replace("_", " ").title()
                if comp_n:
                    comp_names.append(str(comp_n))
            if comp_names:
                details.append(", ".join(comp_names))
        suffix = f" _({'; '.join(details)})_" if details else ""
        lines.append(f"• {it.quantity}× {readable}{suffix}")

    # Totals
    lines.append("")
    lines.append(f"💵 Total: *${od.summary.total:.2f}*")

    # Optional customer + notes
    if od.customer and (od.customer.name or od.customer.phone):
        cust_bits: List[str] = []
        if od.customer.name:
            cust_bits.append(od.customer.name)
        if od.customer.phone:
            cust_bits.append(od.customer.phone)
        lines.append(f"👤 Cliente: {', '.join(cust_bits)}")
    if od.notes:
        lines.append(f"📝 Notas: {od.notes}")

    # Footer
    lines.append("")
    lines.append("🙌 ¡Gracias por tu preferencia!")

    message = "\n".join(lines).strip()
    # Keep message reasonably short for WhatsApp text
    if len(message) > 2000:
        message = message[:1997] + "…"
    return message


@app.post("/send-confirmed-order", response_model=SendResponse)
async def send_confirmed_order(payload: SendConfirmedOrderRequest) -> SendResponse:
    try:
        logger.info(
            "/send-confirmed-order incoming to=%s restaurant_id=%s payload=%s",
            payload.to_phone_number,
            payload.restaurant_id,
            payload.model_dump(),
        )
    except Exception:
        pass
    _require_e164(payload.to_phone_number)
    if payload.order_details and payload.order_details.customer and payload.order_details.customer.phone:
        _require_e164(payload.order_details.customer.phone, field_name="order_details.customer.phone")
    if not payload.order_details or len(payload.order_details.items) == 0:
        raise HTTPException(status_code=400, detail="order_details.items must not be empty")

    # Placeholder: here you would format the order confirmation text and send
    logger.info(
        
        f"/send-confirmed-order to={payload.to_phone_number} restaurant_id={payload.restaurant_id} "
        f"order_id={payload.order_details.order_id} items={len(payload.order_details.items)} "
        f"total={payload.order_details.summary.total:.2f} simulate={not WHATSAPP_SEND_ENABLED}"
    )
    try:
        preview = _compose_confirmed_order_text(payload)
        logger.info("/send-confirmed-order preview=\n" + preview)
    except Exception:
        preview = None

    if WHATSAPP_SEND_ENABLED:
        # Prefer template for new users / outside 24h window if configured
        use_template = bool(WHATSAPP_ORDER_TEMPLATE_NAME)
        logger.info(
            f"/send-confirmed-order sending via Cloud API to={payload.to_phone_number} phone_number_id={WHATSAPP_PHONE_NUMBER_ID} "
            f"use_template={use_template} template={WHATSAPP_ORDER_TEMPLATE_NAME}"
        )
        if use_template:
            # Build compact items string and total
            od = payload.order_details
            # Load catalog for pretty naming and modifiers
            item_name_by_id, modifier_name_by_id, modifier_option_name = _load_restaurant_catalog(payload.restaurant_id)
            items_lines: List[str] = []
            for it in od.items:
                name = item_name_by_id.get(it.item_id) or it.item_id.replace("_", " ").title()
                parts: List[str] = []
                if it.modifiers:
                    mod_parts: List[str] = []
                    for mod in it.modifiers:
                        if isinstance(mod, str) and ":" in mod:
                            mod_id, opt_id = mod.split(":", 1)
                            mod_label = modifier_name_by_id.get(mod_id, mod_id)
                            opt_label = modifier_option_name.get((mod_id, opt_id), opt_id.replace("_", " ").title())
                            mod_parts.append(f"{mod_label}: {opt_label}")
                        else:
                            mod_parts.append(str(mod))
                    if mod_parts:
                        parts.append("; ".join(mod_parts))
                if it.combo_components:
                    comp_names: List[str] = []
                    for c in it.combo_components:
                        comp_n = None
                        if isinstance(c, dict):
                            comp_n = c.get("name") or item_name_by_id.get(str(c.get("empanada_id") or ""))
                            if not comp_n:
                                comp_n = str(c.get("empanada_id") or c.get("modifier_option") or "").replace("_", " ").title()
                        if comp_n:
                            comp_names.append(str(comp_n))
                    if comp_names:
                        parts.append(", ".join(comp_names))
                suffix = f" — {'; '.join(parts)}" if parts else ""
                items_lines.append(f"{it.quantity}× {name}{suffix}")
            items_text = "\n".join(items_lines)
            total_text = f"${od.summary.total:.2f}"
            # Add emoji to order type for a nicer UX
            ot_raw = (od.order_type or "").strip().lower()
            if ot_raw in ("delivery", "entrega"):
                order_type_text = "🚚 Entrega"
            elif ot_raw in ("pickup", "recoger", "para recoger", "takeout"):
                order_type_text = "🛍️ Para recoger"
            else:
                order_type_text = (od.order_type or "").title()
            components = wa.build_order_template_components(
                restaurant_name=payload.restaurant_name or payload.restaurant_id,
                order_id=od.order_id,
                order_type=order_type_text,
                items_text=items_text,
                total_text=total_text,
            )
            logger.info(
                f"/send-confirmed-order template name={WHATSAPP_ORDER_TEMPLATE_NAME} lang={WHATSAPP_TEMPLATE_LANGUAGE} "
                f"params=[{{1}}={payload.restaurant_name or payload.restaurant_id}, {{2}}={od.order_id}, "
                f"{{3}}={order_type_text}, {{4}}={{items:{len(od.items)}}}, {{5}}={total_text}]"
            )
            res = await wa.send_template_message(
                payload.to_phone_number,
                WHATSAPP_ORDER_TEMPLATE_NAME,
                language=WHATSAPP_TEMPLATE_LANGUAGE,
                components=components,
                phone_number_id=None,
            )
        else:
            res = await wa.send_text_message(payload.to_phone_number, preview or "Pedido confirmado", phone_number_id=None)
        if res.get("success"):
            mid = res.get("message_id")
            logger.info(f"/send-confirmed-order sent message_id={mid}")
            return SendResponse(message_id=mid or "wa_unknown", status="queued")
        logger.error(f"/send-confirmed-order send failed status={res.get('status')} error={res.get('error')}")
        raise HTTPException(status_code=res.get("status", 502), detail=res.get("error", "Failed to send"))

    # Simulated send when token not configured
    sim = _simulate_whatsapp_send(payload.model_dump())
    logger.info(f"/send-confirmed-order simulated message_id={sim.message_id}")
    return sim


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
    _require_e164(req.to_phone_number)
    if req.message_type == "text":
        if not req.content:
            raise HTTPException(status_code=400, detail="content is required for text")
        res = await wa.send_text_message(req.to_phone_number, req.content, phone_number_id=req.phone_number_id)
    elif req.message_type == "template":
        if not req.template_name:
            raise HTTPException(status_code=400, detail="template_name is required for template")
        res = await wa.send_template_message(
            req.to_phone_number,
            req.template_name,
            language=req.language or "es",
            components=req.components,
            phone_number_id=req.phone_number_id,
        )
    elif req.message_type == "image":
        if not req.media_url:
            raise HTTPException(status_code=400, detail="media_url is required for image")
        res = await wa.send_image_message(req.to_phone_number, req.media_url, caption=req.caption, phone_number_id=req.phone_number_id)
    elif req.message_type == "document":
        if not req.media_url:
            raise HTTPException(status_code=400, detail="media_url is required for document")
        res = await wa.send_document_message(req.to_phone_number, req.media_url, caption=req.caption, phone_number_id=req.phone_number_id)
    elif req.message_type == "interactive":
        if req.sections:
            res = await wa.send_list_message(
                req.to_phone_number,
                header=req.header or "",
                body=req.content or "",
                sections=req.sections,
                phone_number_id=req.phone_number_id,
            )
        else:
            res = await wa.send_button_message(
                req.to_phone_number,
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
    items_text: str = Field(description="Multi-line items summary, e.g. '2× Carne Picante\\n1× Combo Goleador'")
    total: float | str = Field(description="Total amount, numeric or preformatted string like '$190.00'")
    order_type: Optional[str] = Field(default=None, description="pickup | delivery (optional)")


@app.post("/send-confirmed-order-manual", response_model=SendResponse)
async def send_confirmed_order_manual(req: ManualOrderTemplateRequest) -> SendResponse:
    """Send order confirmation using direct fields; bypasses menu_data.json.

    Uses the configured template when available; otherwise falls back to styled free-form text.
    """
    logger.info("/send-confirmed-order-manual incoming to=%s payload=%s", req.to_phone_number, req.model_dump())
    _require_e164(req.to_phone_number)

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
            f"to={req.to_phone_number} params=[{{1}}={req.restaurant_name}, {{2}}={req.order_id}, {{3}}={order_type_text}, {{4}}=<items>, {{5}}={total_text}]"
        )
        components = wa.build_order_template_components(
            restaurant_name=req.restaurant_name,
            order_id=req.order_id,
            order_type=order_type_text,
            items_text=req.items_text,
            total_text=total_text,
        )
        res = await wa.send_template_message(
            req.to_phone_number,
            WHATSAPP_ORDER_TEMPLATE_NAME,
            language=WHATSAPP_TEMPLATE_LANGUAGE,
            components=components,
            phone_number_id=None,
        )
        if res.get("success"):
            mid = res.get("message_id")
            logger.info(f"/send-confirmed-order-manual sent message_id={mid}")
            return SendResponse(message_id=mid or "wa_unknown", status="queued")
        logger.error(f"/send-confirmed-order-manual send failed status={res.get('status')} error={res.get('error')}")
        raise HTTPException(status_code=res.get("status", 502), detail=res.get("error", "Failed to send"))

    # Fallback to free-form
    lines: List[str] = [
        f"✅ ¡Gracias por tu pedido en *{req.restaurant_name}*! ",
        f"🧾 Confirmación: *#{req.order_id}*",
    ]
    if order_type_text:
        lines.append(order_type_text)
    lines.extend(["", "*Resumen:*", req.items_text, "", f"💵 Total: *{total_text}*", "", "🙌 ¡Gracias por tu preferencia!"])
    body = "\n".join(lines)
    logger.info("/send-confirmed-order-manual free-form body=\n%s", body)
    sim_or_res = await wa.send_text_message(req.to_phone_number, body)
    if sim_or_res.get("success"):
        return SendResponse(message_id=sim_or_res.get("message_id") or "wa_unknown", status="queued")
    raise HTTPException(status_code=sim_or_res.get("status", 502), detail=sim_or_res.get("error", "Failed to send"))
# --- Disabled temporarily: /send-menu-options endpoint ---
# @app.post("/send-menu-options", response_model=SendResponse)
# def send_menu_options(payload: SendMenuOptionsRequest) -> SendResponse:
#     _require_e164(payload.to_phone_number)
#     # If items are not provided, attempt to load from ./<restaurant_id>/menu_data.json
#     loaded_from_file = False
#     if not payload.items:
#         menu_data = _load_menu_data(payload.restaurant_id)
#         if menu_data and isinstance(menu_data, dict):
#             # Best-effort extraction; adjust as your menu schema requires
#             items_src = None
#             for key in ("items", "menu", "menu_items"):
#                 if isinstance(menu_data.get(key), list):
#                     items_src = menu_data[key]
#                     break
#             if items_src:
#                 extracted: List[MenuItem] = []
#                 for entry in items_src[:12]:
#                     name = entry.get("name") if isinstance(entry, dict) else None
#                     price = entry.get("price") if isinstance(entry, dict) else None
#                     if name is not None and price is not None:
#                         extracted.append(
#                             MenuItem(
#                                 id=entry.get("id") if isinstance(entry, dict) else None,
#                                 name=str(name),
#                                 price=float(price),
#                             )
#                         )
#                 if extracted:
#                     payload.items = extracted
#                     loaded_from_file = True
#     if not payload.items or len(payload.items) == 0:
#         raise HTTPException(status_code=400, detail="No items provided and none found in menu_data.json")
#
#     # Placeholder: here you would assemble the WhatsApp body and send via your provider
#     logger.info(
#         f"/send-menu-options to={payload.to_phone_number} restaurant_id={payload.restaurant_id} "
#         f"items={len(payload.items)} source={'file' if loaded_from_file else 'request'}"
#     )
#     return _simulate_whatsapp_send(payload.model_dump())