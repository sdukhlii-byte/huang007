"""Meta Conversions API. Purchase solo para la compra del frente; los upsells van como UpsellPurchase,
para que el algoritmo optimice por compradores nuevos (como en el embudo de Zhihao)."""
import hashlib
import logging
import time

import requests

import config

log = logging.getLogger(__name__)
GRAPH = "https://graph.facebook.com/v21.0"


def _h(value):
    return hashlib.sha256(value.strip().lower().encode()).hexdigest() if value else None


def send_event(event_name, *, event_id, lead=None, value=None, currency="USD", url=None, custom=None):
    if not (config.META_PIXEL_ID and config.META_CAPI_TOKEN):
        return False
    user_data = {}
    if lead is not None:
        user_data = {k: v for k, v in {
            "em": [_h(lead.email)] if lead.email else None,
            "ph": [_h("".join(ch for ch in (lead.whatsapp or "") if ch.isdigit()))] if lead.whatsapp else None,
            "ge": [_h({"h": "m", "m": "f"}[lead.answers.get("genero")])] if lead.answers.get("genero") in ("h", "m") else None,
            "external_id": [_h(lead.id)],
            "fbp": lead.fbp,
            "fbc": lead.fbc,
            "client_ip_address": lead.client_ip,
            "client_user_agent": lead.user_agent,
        }.items() if v}
    custom_data = dict(custom or {})
    if value is not None:
        custom_data.update({"value": round(float(value), 2), "currency": currency.upper()})
    payload = {"data": [{
        "event_name": event_name,
        "event_time": int(time.time()),
        "event_id": event_id,
        "action_source": "website",
        "event_source_url": url or config.BASE_URL,
        "user_data": user_data,
        "custom_data": custom_data,
    }]}
    if config.META_TEST_EVENT_CODE:
        payload["test_event_code"] = config.META_TEST_EVENT_CODE
    try:
        r = requests.post(f"{GRAPH}/{config.META_PIXEL_ID}/events",
                          params={"access_token": config.META_CAPI_TOKEN}, json=payload, timeout=10)
        if r.status_code >= 400:
            log.warning("CAPI %s %s", r.status_code, r.text[:300])
        return r.ok
    except requests.RequestException as exc:
        log.warning("CAPI error: %s", exc)
        return False
