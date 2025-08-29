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
WHATSAPP_PHONE_NUMBER_ID: Optional[str] = _env("WHATSAPP_PHONE_NUMBER_ID")
WHATSAPP_API_VERSION: str = _env("WHATSAPP_API_VERSION", "v23.0")
WHATSAPP_ORDER_TEMPLATE_NAME: Optional[str] = _env("WHATSAPP_ORDER_TEMPLATE_NAME")
WHATSAPP_ORDER_STATUS_TEMPLATE_NAME: Optional[str] = _env("WHATSAPP_ORDER_STATUS_TEMPLATE_NAME")
WHATSAPP_TEMPLATE_LANGUAGE: str = _env("WHATSAPP_TEMPLATE_LANGUAGE", "es")

# Networking
WHATSAPP_TIMEOUT_SECONDS: float = float(_env("WHATSAPP_TIMEOUT_SECONDS", "20"))
WHATSAPP_MAX_RETRIES: int = int(_env("WHATSAPP_MAX_RETRIES", "3"))

# Feature toggle: if no token, we will simulate sends
WHATSAPP_SEND_ENABLED: bool = bool(WHATSAPP_ACCESS_TOKEN)


