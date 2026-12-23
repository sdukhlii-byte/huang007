"""Configuración central: productos, precios, embudo y variables de entorno."""
import os


def env(name, default=""):
    return os.environ.get(name, default)


BRAND = env("BRAND_NAME", "Biblia Clara")
BASE_URL = env("BASE_URL", "http://localhost:5000").strip().rstrip("/")
if not BASE_URL.startswith(("http://", "https://")):
    BASE_URL = "https://" + BASE_URL  # "midominio.com" -> "https://midominio.com" (Whop exige return_url con https)
SECRET_KEY = env("SECRET_KEY", "dev-secret-change-me")
DATABASE_URL = env("DATABASE_URL", "sqlite:///biblia_clara.db")
# Railway da postgres:// o postgresql://; SQLAlchemy 2.1 usa psycopg (v3) por defecto y aquí instalamos psycopg2.
for _prefix in ("postgres://", "postgresql://"):
    if DATABASE_URL.startswith(_prefix):
        DATABASE_URL = "postgresql+psycopg2://" + DATABASE_URL[len(_prefix):]
        break
SUPPORT_EMAIL = env("SUPPORT_EMAIL", "ayuda@example.com")
COMPANY_LEGAL_NAME = env("COMPANY_LEGAL_NAME", "TU EMPRESA")
GUARANTEE_DAYS = int(env("GUARANTEE_DAYS", "30"))
# Precio tachado ("antes $37"): actívalo solo si de verdad vendiste a ese precio (precio de referencia real).
# VSL opcional (mp4 vertical 9:16 o URL de embed). Si está vacío, la página es solo carta.
VIDEO_URL = env("VIDEO_URL")
# Video de la ruta directa /video (anuncio -> video -> pago). Si está vacío usa VIDEO_URL; si no hay ninguno, foto.
VIDEO_URL_DIRECT = env("VIDEO_URL_DIRECT") or VIDEO_URL
# Segundo del VSL en que aparecen los botones de compra. 0 = visibles desde el principio.
VIDEO_CTA_AT = int(env("VIDEO_CTA_AT", "0") or 0)
SHOW_COMPARE_AT = env("SHOW_COMPARE_AT", "false").lower() == "true"

# --- Whop ---
WHOP_API_KEY = env("WHOP_API_KEY")
WHOP_ACCOUNT_ID = env("WHOP_ACCOUNT_ID")  # biz_...
WHOP_WEBHOOK_SECRET = env("WHOP_WEBHOOK_SECRET")  # ws_...
WHOP_API_BASE = env("WHOP_API_BASE", "https://api.whop.com/api/v1")
# true = intentar cobro en un clic con la tarjeta guardada; si falla se muestra checkout embebido
WHOP_ONE_CLICK = env("WHOP_ONE_CLICK", "true").lower() == "true"
# "elements": formulario de pago propio (payment elements) que guarda la tarjeta para los upsells en un clic.
# "embed": checkout embebido clásico de Whop (no guarda la tarjeta; los upsells piden la tarjeta otra vez).
WHOP_CHECKOUT_MODE = env("WHOP_CHECKOUT_MODE", "elements").lower()
WHOP_ENVIRONMENT = env("WHOP_ENVIRONMENT", "production").lower()  # production | sandbox
WHOP_STATUS_POLLS = int(env("WHOP_STATUS_POLLS", "4"))

# Precio y métodos de pago locales. En estos países Whop solo muestra OXXO, SPEI, PSE, Yape, Mercado Pago, etc.
# si se cobra en la moneda local y SIN guardar la tarjeta (guardar=False: los extras piden el pago otra vez).
# El importe lo fija Whop con una cotización (Payment Quotes). Si algo falla, se cobra en USD como siempre.
LOCAL_PRICES = env("LOCAL_PRICES", "true").lower() == "true"
LOCAL_COUNTRIES = {
    "MX": {"currency": "mxn", "save_card": False},
    "CO": {"currency": "cop", "save_card": False},
    "PE": {"currency": "pen", "save_card": False},
    "CL": {"currency": "clp", "save_card": False},
    "ES": {"currency": "eur", "save_card": True},
}

# --- Meta ---
META_PIXEL_ID = env("META_PIXEL_ID")
META_CAPI_TOKEN = env("META_CAPI_TOKEN")
META_TEST_EVENT_CODE = env("META_TEST_EVENT_CODE")

# --- Brevo: listas de contactos para envíos manuales (opcional) ---
BREVO_LIST_LEADS = env("BREVO_LIST_LEADS")      # id numérico de la lista «Leads»
BREVO_LIST_BUYERS = env("BREVO_LIST_BUYERS")    # id numérico de la lista «Compradores»

# --- Correo: acceso, lectura diaria y secuencias (Brevo API o cualquier SMTP) ---
BREVO_API_KEY = env("BREVO_API_KEY")  # preferido: envía por HTTPS, sin puertos SMTP
SMTP_HOST = env("SMTP_HOST")
SMTP_PORT = int(env("SMTP_PORT", "587"))
SMTP_USER = env("SMTP_USER")
SMTP_PASSWORD = env("SMTP_PASSWORD")
MAIL_FROM = env("MAIL_FROM", f"{BRAND} <hola@example.com>")
CRON_TOKEN = env("CRON_TOKEN", "change-me")

# --- Versiones del embudo, para comparar «antes» y «después» en /admin/stats ---
# Cada cambio grande: añade una línea al final con la hora (UTC) del despliegue. Cada persona cuenta en la
# versión en que entró por primera vez, aunque vuelva después (por ejemplo, desde un correo).
FUNNEL_VERSIONS = [
    ("1", "Antes", None, "Género primero, correo al final del quiz, tarjeta con dirección completa"),
    ("2", "Quiz desde el 23 dic", "2026-12-23T19:41:00+00:00", "Pregunta primero, resultado gratis, correo y tarjeta juntos, sin dirección"),
]
# La ruta /video va siempre en su propia columna
VIDEO_ROUTE = ("video", "Ruta video", "Anuncio → video → pago, sin quiz")
# Correos de prueba que no cuentan en las estadísticas (separados por comas)
STATS_EXCLUDE_EMAILS = {e.strip().lower() for e in env("STATS_EXCLUDE_EMAILS").split(",") if e.strip()}

# Precios en USD. El precio real lo define el plan en Whop; estos se muestran en las páginas
# y se usan para el valor de los eventos de Meta. Mantener sincronizados.
PRODUCTS = {
    "plan90": {
        "name": "Plan Bíblico Personalizado de 90 días",
        "short": "Tu plan de 90 días",
        "price": 17.00, "compare_at": 37.00, "role": "front",
    },
    "completo": {
        "name": "Plan Completo: 90 días + audio + 40 parábolas + 365 oraciones",
        "short": "Plan Completo",
        "price": 27.00, "compare_at": 44.00, "role": "front",
        # Al comprarlo se entregan estos productos (por separado suman $44).
        "includes": ["plan90", "audio", "parabolas", "oraciones"],
    },
    "plan30": {
        "name": "Plan Bíblico: los primeros 30 días (de la Creación al Éxodo)",
        "short": "Tus primeros 30 días",
        "price": 7.00, "compare_at": 15.00, "role": "front_downsell",
    },
    "plan_resto": {
        "name": "Completa tu plan: días 31 a 90 (del Éxodo al Apocalipsis)",
        "short": "Días 31 a 90",
        "price": 9.00, "compare_at": 15.00, "role": "unlock",
    },
    "club": {
        "name": "Club Biblia Clara: un plan nuevo de 30 días cada mes",
        "short": "Club mensual",
        "price": 4.99, "compare_at": 9.00, "role": "sub", "recurring": True,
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
FRONTS = ["plan90", "plan30", "completo"]  # productos que abren el embudo (plan30 también es el downsell del frente)
TIERS = ["plan30", "plan90", "completo"]   # selector de planes en la página de resultado
PLAN_KEYS = ["plan90", "plan30", "plan_resto"]
CLUB = "club"                           # suscripción mensual (plan recurrente en Whop: WHOP_PLAN_CLUB)
DOWNSELL_DAYS = 30                      # días que incluye plan30
# Oferta de downsell del frente: vence de verdad N horas después de la primera visita de cada persona.
DOWNSELL_HOURS = int(env("DOWNSELL_HOURS", "48"))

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
