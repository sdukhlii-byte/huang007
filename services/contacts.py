"""Contactos en Brevo: todos los leads a una lista y los compradores a otra (para envíos manuales).
Las secuencias automáticas no dependen de esto: las manda la app (services/sequences.py)."""
import logging

import requests

import config

log = logging.getLogger(__name__)
API = "https://api.brevo.com/v3/contacts"


def enabled():
    return bool(config.BREVO_API_KEY and (config.BREVO_LIST_LEADS or config.BREVO_LIST_BUYERS))


def _post(body):
    try:
        r = requests.post(API, json=body, timeout=10, headers={
            "api-key": config.BREVO_API_KEY, "accept": "application/json", "content-type": "application/json"})
        if r.status_code >= 300:
            log.warning("Brevo contacts %s %s", r.status_code, r.text[:300])
            return False
        return True
    except requests.RequestException as exc:
        log.warning("Brevo contacts error: %s", exc)
        return False


def sync(lead, buyer=False):
    """Crea o actualiza el contacto y lo pone en la lista de leads (y en la de compradores si compró)."""
    if not (enabled() and lead.email):
        return False
    lists = [int(x) for x in (config.BREVO_LIST_LEADS, config.BREVO_LIST_BUYERS if buyer else None) if x]
    return _post({"email": lead.email, "listIds": lists, "updateEnabled": True})


def unsubscribe(email):
    """Marca el contacto como dado de baja de envíos de marketing en Brevo."""
    if not (config.BREVO_API_KEY and email):
        return False
    return _post({"email": email, "emailBlacklisted": True, "updateEnabled": True})
