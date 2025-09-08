from __future__ import annotations

import os
from typing import Optional

from dotenv import load_dotenv


load_dotenv()


def _env(name: str, default: Optional[str] = None) -> Optional[str]:
    value = os.getenv(name)
    return value if value is not None and value != "" else default


# WhatsApp Cloud API configuration
WHATSAPP_ACCESS_TOKEN: Optional[str] = _env("WHATSAPP_ACCESS_TOKEN")
WHATSAPP_API_VERSION: str = _env("WHATSAPP_API_VERSION", "v23.0")
WHATSAPP_ORDER_TEMPLATE_NAME: Optional[str] = _env("WHATSAPP_ORDER_TEMPLATE_NAME", "order_confirmation_v1")
WHATSAPP_ORDER_STATUS_TEMPLATE_NAME: Optional[str] = _env("WHATSAPP_ORDER_STATUS_TEMPLATE_NAME", "order_status_update")
WHATSAPP_TEMPLATE_LANGUAGE: str = _env("WHATSAPP_TEMPLATE_LANGUAGE", "es")

# Todo Empanadas WhatsApp Agent Integration
AGENT_LOGGING_ENABLED: bool = bool(_env("AGENT_LOGGING_ENABLED", "true"))
AGENT_BASE_URL: str = _env("AGENT_BASE_URL", "https://whatsapp-multi-restaurant-bot.fly.dev")
AGENT_PHONE_NUMBER_ID: str = _env("AGENT_PHONE_NUMBER_ID", "569247016266969")

# Agent webhook endpoints
AGENT_ORDERS_STATUS_ENDPOINT: str = f"{_env('AGENT_BASE_URL', 'https://whatsapp-multi-restaurant-bot.fly.dev')}/webhook/orders/status"
AGENT_CONVERSATIONS_OUTBOUND_ENDPOINT: str = f"{_env('AGENT_BASE_URL', 'https://whatsapp-multi-restaurant-bot.fly.dev')}/webhook/conversations/outbound"

# Networking
WHATSAPP_TIMEOUT_SECONDS: float = float(_env("WHATSAPP_TIMEOUT_SECONDS", "20"))
WHATSAPP_MAX_RETRIES: int = int(_env("WHATSAPP_MAX_RETRIES", "3"))

# Feature toggle: if no token, we will simulate sends
WHATSAPP_SEND_ENABLED: bool = bool(WHATSAPP_ACCESS_TOKEN)


