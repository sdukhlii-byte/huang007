"""Integración con Whop: firma de webhooks y cobro en un clic con tarjeta guardada.

Referencias (SDK oficial whop-sdk 2.8):
- POST /payments  (account_id, member_id, payment_method_id, variant_id=plan_..., off_session, return_url, metadata)
  off_session=false = cobro iniciado por el cliente (upsell en un clic). Si el banco pide 3DS,
  status=requires_action y next_action.data.url para redirigir.
- Webhooks: Standard Webhooks, HMAC-SHA256 con los bytes literales del secreto (prefijo ws_ incluido).
"""
import base64
import hashlib
import hmac
import json
import logging
import time
import uuid

import requests

import config

log = logging.getLogger(__name__)
TOLERANCE_SECONDS = 5 * 60


class WebhookError(Exception):
    pass


def verify_webhook(raw_body: bytes, headers) -> dict:
    """Verifica la firma y devuelve el evento como dict. Lanza WebhookError si no es válido."""
    secret = config.WHOP_WEBHOOK_SECRET
    if not secret:
        raise WebhookError("WHOP_WEBHOOK_SECRET no configurado")
    msg_id = headers.get("webhook-id")
    ts = headers.get("webhook-timestamp")
    sig_header = headers.get("webhook-signature")
    if not (msg_id and ts and sig_header):
        raise WebhookError("Faltan cabeceras de firma")
    try:
        ts_int = int(ts)
    except ValueError as exc:
        raise WebhookError("Timestamp inválido") from exc
    if abs(time.time() - ts_int) > TOLERANCE_SECONDS:
        raise WebhookError("Timestamp fuera de tolerancia")
    signed = f"{msg_id}.{ts}.".encode() + raw_body
    expected = base64.b64encode(hmac.new(secret.encode(), signed, hashlib.sha256).digest()).decode()
    for part in sig_header.split():
        version, _, sig = part.partition(",")
        if version == "v1" and hmac.compare_digest(sig, expected):
            return json.loads(raw_body)
    raise WebhookError("Firma no válida")


def sign_for_tests(raw_body: bytes, msg_id="msg_test", ts=None):
    """Genera cabeceras válidas (para tests locales)."""
    ts = str(ts or int(time.time()))
    signed = f"{msg_id}.{ts}.".encode() + raw_body
    sig = base64.b64encode(hmac.new(config.WHOP_WEBHOOK_SECRET.encode(), signed, hashlib.sha256).digest()).decode()
    return {"webhook-id": msg_id, "webhook-timestamp": ts, "webhook-signature": f"v1,{sig}"}


def _headers():
    return {
        "Authorization": f"Bearer {config.WHOP_API_KEY}",
        "Content-Type": "application/json",
        "Idempotency-Key": str(uuid.uuid4()),
    }


def charge_saved_method(*, member_id, payment_method_id, plan_id, return_url, metadata):
    """Upsell en un clic. Devuelve dict: {status: paid|action|failed, url?, payment_id?, error?}."""
    if not (config.WHOP_API_KEY and config.WHOP_ACCOUNT_ID and member_id and payment_method_id and plan_id):
        return {"status": "failed", "error": "missing_data"}
    body = {
        "account_id": config.WHOP_ACCOUNT_ID,
        "member_id": member_id,
        "payment_method_id": payment_method_id,
        "variant_id": plan_id,
        "off_session": False,
        "return_url": return_url,
        "metadata": {k: str(v) for k, v in metadata.items()},
    }
    try:
        resp = requests.post(f"{config.WHOP_API_BASE}/payments", json=body, headers=_headers(), timeout=20)
    except requests.RequestException as exc:
        log.warning("Whop charge error: %s", exc)
        return {"status": "failed", "error": "network"}
    if resp.status_code >= 400:
        log.warning("Whop charge %s: %s", resp.status_code, resp.text[:500])
        return {"status": "failed", "error": f"http_{resp.status_code}"}
    data = resp.json()
    payment_id = data.get("id")
    next_action = data.get("next_action") or {}
    url = (next_action.get("data") or {}).get("url")
    if url:
        return {"status": "action", "url": url, "payment_id": payment_id}
    status = (data.get("status") or "").lower()
    if status in {"paid", "succeeded"}:
        return {"status": "paid", "payment_id": payment_id}
    if status in {"pending", "processing", "open", "authorized", "draft"}:
        # El cobro es asíncrono: el webhook payment.succeeded entregará el producto.
        return {"status": "pending", "payment_id": payment_id}
    return {"status": "failed", "error": status or "unknown", "payment_id": payment_id}


def parse_payment(event: dict) -> dict:
    """Extrae los campos que usamos del objeto Payment de un webhook."""
    data = event.get("data") or {}
    total = data.get("usd_total") or data.get("total") or {}
    try:
        amount = float(total.get("amount", 0))
    except (TypeError, ValueError):
        amount = 0.0
    line_items = data.get("line_items") or []
    plan_ids = [li.get("variant_id") for li in line_items if li.get("variant_id")]
    if not plan_ids and data.get("variant_id"):
        plan_ids = [data["variant_id"]]
    return {
        "payment_id": data.get("id"),
        "status": (data.get("status") or "").lower(),
        "member_id": data.get("member_id"),
        "payment_method_id": data.get("payment_method_id"),
        "email": data.get("customer_email"),
        "metadata": data.get("metadata") or {},
        "plan_ids": plan_ids,
        "amount": amount,
        "currency": (total.get("currency") or "usd").lower(),
        "ip": data.get("ip_address"),
        "user_agent": data.get("user_agent"),
    }
