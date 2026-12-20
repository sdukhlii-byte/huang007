"""Mailchimp Marketing API: alta/actualización del contacto, campos y etiquetas.
Las secuencias (no compradores, checkout abandonado, compradores) se construyen como
Customer Journeys en Mailchimp, disparadas por estas etiquetas. Textos en /emails."""
import hashlib
import logging

import requests

import config

log = logging.getLogger(__name__)


def _base():
    dc = config.MAILCHIMP_API_KEY.split("-")[-1]
    return f"https://{dc}.api.mailchimp.com/3.0"


def _auth():
    return ("anystring", config.MAILCHIMP_API_KEY)


def enabled():
    return bool(config.MAILCHIMP_API_KEY and config.MAILCHIMP_LIST_ID)


def _member_url(email):
    h = hashlib.md5(email.strip().lower().encode()).hexdigest()
    return f"{_base()}/lists/{config.MAILCHIMP_LIST_ID}/members/{h}"


def upsert_lead(lead, tags=None):
    """Crea o actualiza el contacto con los datos del quiz y le pone etiquetas."""
    if not (enabled() and lead.email):
        return False
    merge = {
        "CANON": lead.canon or "",
        "NIVEL": lead.level or "",
        "OBJETIVO": lead.goal or "",
        "MINUTOS": str(lead.minutes or ""),
        "PLANURL": f"{config.BASE_URL}/resultado/{lead.id}",
        "OFERTA": f"{config.BASE_URL}/oferta/{lead.id}",
        "ACCESO": f"{config.BASE_URL}/mi-plan/{lead.access_token}",
    }
    if lead.whatsapp:
        merge["PHONE"] = lead.whatsapp
    body = {"email_address": lead.email, "status_if_new": "subscribed", "merge_fields": merge,
            "language": "es"}
    try:
        r = requests.put(_member_url(lead.email), json=body, auth=_auth(), timeout=10)
        if r.status_code >= 400:
            log.warning("Mailchimp upsert %s %s", r.status_code, r.text[:300])
            return False
        if tags:
            add_tags(lead.email, tags)
        return True
    except requests.RequestException as exc:
        log.warning("Mailchimp error: %s", exc)
        return False


def add_tags(email, tags, remove=None):
    if not (enabled() and email):
        return False
    payload = {"tags": [{"name": t, "status": "active"} for t in tags]
               + [{"name": t, "status": "inactive"} for t in (remove or [])]}
    try:
        r = requests.post(_member_url(email) + "/tags", json=payload, auth=_auth(), timeout=10)
        return r.ok
    except requests.RequestException as exc:
        log.warning("Mailchimp tags error: %s", exc)
        return False
