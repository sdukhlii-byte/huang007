"""Configuración central: productos, precios, embudo y variables de entorno."""
import os


def env(name, default=""):
    return os.environ.get(name, default)


BRAND = env("BRAND_NAME", "Biblia Clara")
BASE_URL = env("BASE_URL", "http://localhost:5000").rstrip("/")
SECRET_KEY = env("SECRET_KEY", "dev-secret-change-me")
DATABASE_URL = env("DATABASE_URL", "sqlite:///biblia_clara.db").replace("postgres://", "postgresql://", 1)
SUPPORT_EMAIL = env("SUPPORT_EMAIL", "ayuda@example.com")
COMPANY_LEGAL_NAME = env("COMPANY_LEGAL_NAME", "TU EMPRESA")
GUARANTEE_DAYS = int(env("GUARANTEE_DAYS", "30"))
# Precio tachado ("antes $37"): actívalo solo si de verdad vendiste a ese precio (precio de referencia real).
# VSL opcional (mp4 vertical 9:16 o URL de embed). Si está vacío, la página es solo carta.
VIDEO_URL = env("VIDEO_URL")
SHOW_COMPARE_AT = env("SHOW_COMPARE_AT", "false").lower() == "true"

# --- Whop ---
WHOP_API_KEY = env("WHOP_API_KEY")
WHOP_ACCOUNT_ID = env("WHOP_ACCOUNT_ID")  # biz_...
WHOP_WEBHOOK_SECRET = env("WHOP_WEBHOOK_SECRET")  # ws_...
WHOP_API_BASE = env("WHOP_API_BASE", "https://api.whop.com/api/v1")
# true = intentar cobro en un clic con la tarjeta guardada; si falla se muestra checkout embebido
WHOP_ONE_CLICK = env("WHOP_ONE_CLICK", "true").lower() == "true"

# --- Meta ---
META_PIXEL_ID = env("META_PIXEL_ID")
META_CAPI_TOKEN = env("META_CAPI_TOKEN")
META_TEST_EVENT_CODE = env("META_TEST_EVENT_CODE")

# --- Mailchimp (marketing) ---
MAILCHIMP_API_KEY = env("MAILCHIMP_API_KEY")  # xxxx-us21
MAILCHIMP_LIST_ID = env("MAILCHIMP_LIST_ID")

# --- Correo transaccional (acceso + lectura diaria), cualquier SMTP / Mailchimp Transactional ---
SMTP_HOST = env("SMTP_HOST")
SMTP_PORT = int(env("SMTP_PORT", "587"))
SMTP_USER = env("SMTP_USER")
SMTP_PASSWORD = env("SMTP_PASSWORD")
MAIL_FROM = env("MAIL_FROM", f"{BRAND} <hola@example.com>")
CRON_TOKEN = env("CRON_TOKEN", "change-me")

# Precios en USD. El precio real lo define el plan en Whop; estos se muestran en las páginas
# y se usan para el valor de los eventos de Meta. Mantener sincronizados.
PRODUCTS = {
    "plan90": {
        "name": "Plan Bíblico Personalizado de 90 días",
        "short": "Tu plan de 90 días",
        "price": 15.00, "compare_at": 37.00, "role": "front",
    },
    "parabolas": {
        "name": "Las 40 parábolas de Jesús explicadas",
        "short": "40 parábolas explicadas",
        "price": 7.00, "compare_at": 19.00, "role": "bump",
    },
    "oraciones": {
        "name": "365 oraciones para cada día",
        "short": "365 oraciones",
        "price": 5.00, "compare_at": 15.00, "role": "bump",
    },
    "kit_lider": {
        "name": "Kit del Líder: 52 estudios bíblicos listos para tu grupo",
        "short": "Kit del Líder (52 estudios)",
        "price": 27.00, "compare_at": 67.00, "role": "oto1",
    },
    "ninos": {
        "name": "Biblia para niños: 100 historias + actividades",
        "short": "Biblia para niños (100 historias)",
        "price": 19.00, "compare_at": 47.00, "role": "oto1",
    },
    "kit_lider_lite": {
        "name": "Kit del Líder Esencial: 26 estudios bíblicos",
        "short": "Kit del Líder Esencial (26 estudios)",
        "price": 12.00, "compare_at": 27.00, "role": "downsell",
    },
    "ninos_lite": {
        "name": "Biblia para niños Esencial: 50 historias",
        "short": "Biblia para niños Esencial (50 historias)",
        "price": 12.00, "compare_at": 19.00, "role": "downsell",
    },
    "audio": {
        "name": "Tu plan en audio: escúchalo en el carro o en la cocina",
        "short": "Plan en audio",
        "price": 17.00, "compare_at": 37.00, "role": "oto2",
    },
}

BUMPS = ["parabolas", "oraciones"]

# Lo que incluye cada producto (los "lite" dan acceso a una parte del contenido completo)
INCLUDES = {
    "kit_lider": ["kit_lider"],
    "kit_lider_lite": ["kit_lider_lite"],
    "ninos": ["ninos"],
    "ninos_lite": ["ninos_lite"],
}


def whop_plan_id(key):
    """ID del plan de Whop (prefijo plan_) desde la variable WHOP_PLAN_<KEY>."""
    return env(f"WHOP_PLAN_{key.upper()}")


def plan_key_by_whop_id(plan_id):
    for key in PRODUCTS:
        if plan_id and whop_plan_id(key) == plan_id:
            return key
    return None


# Objetivo del quiz -> OTO 1 y su downsell
GOAL_TO_OTO1 = {
    "liderar": ("kit_lider", "kit_lider_lite"),
    "responder": ("kit_lider", "kit_lider_lite"),
    "familia": ("ninos", "ninos_lite"),
    "acercarme": ("ninos", "ninos_lite"),
}
