"""Integración con Whop: firma de webhooks y cobro en un clic con tarjeta guardada.

Referencias (SDK oficial whop-sdk 2.8):
- POST /payments  (account_id, member_id, payment_method_id, variant_id=plan_..., off_session, return_url, metadata)
  off_session=false = cobro iniciado por el cliente (upsell en un clic). Si el banco pide 3DS,
  status=requires_action y next_action.data.url para redirigir.
- Checkout del frente con payment elements: el navegador crea un confirmation token (ctok_) con
  setupFutureUsage="off_session" y el servidor llama a POST /payments con confirmation_token + line_items.
  El webhook payment.succeeded trae payment_method_id (payt_) = tarjeta guardada.
- GET /payments/{id} y GET /payments/{id}/status para conocer el resultado (el cobro es asíncrono).
- Webhooks: Standard Webhooks, HMAC-SHA256 con los bytes literales del secreto (prefijo ws_ incluido).
"""
import base64
import hashlib
import hmac
import json
import logging
import time
import uuid
from decimal import Decimal, InvalidOperation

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


PAID = {"paid", "succeeded"}
WAITING = {"pending", "processing", "open", "authorized", "draft", "confirming", "requires_confirmation"}


def _get(path, params=None):
    try:
        resp = requests.get(f"{config.WHOP_API_BASE}{path}", params=params, timeout=15,
                            headers={"Authorization": f"Bearer {config.WHOP_API_KEY}"})
    except requests.RequestException as exc:
        log.warning("Whop GET %s error: %s", path, exc)
        return None
    if resp.status_code >= 400:
        log.warning("Whop GET %s -> %s: %s", path, resp.status_code, resp.text[:300])
        return None
    try:
        return resp.json()
    except ValueError:
        return None


def get_payment(payment_id):
    """Objeto Payment completo (member_id, payment_method_id, metadata, line_items...) o None."""
    if not (config.WHOP_API_KEY and payment_id):
        return None
    return _get(f"/payments/{payment_id}")


def payment_status(payment_id):
    """Estado de cobro: {status, next_action, last_payment_error} o None."""
    if not (config.WHOP_API_KEY and payment_id):
        return None
    return _get(f"/payments/{payment_id}/status")


def _next_url(obj):
    next_action = (obj or {}).get("next_action") or {}
    return (next_action.get("data") or {}).get("url")


def create_quote(*, plan_ids, country, ip=None):
    """Cotiza el pedido en la moneda local del país. Devuelve {id, currency, amount (unidades mínimas), total, expires_at} o None."""
    if not (config.WHOP_API_KEY and config.WHOP_ACCOUNT_ID and plan_ids):
        return None
    body = {"account_id": config.WHOP_ACCOUNT_ID, "presentment_country": country,
            "line_items": [{"variant_id": pid, "quantity": 1} for pid in plan_ids]}
    if ip:
        body["ip_address"] = ip
    try:
        resp = requests.post(f"{config.WHOP_API_BASE}/payment_quotes", json=body, headers=_headers(), timeout=8)
        if resp.status_code >= 400:
            log.warning("Whop quote %s %s: %s", country, resp.status_code, resp.text[:400])
            return None
        q = resp.json()
        total = q["total"]
        minor = int((Decimal(str(total["amount"])) * (10 ** int(total["decimals"]))).to_integral_value())
        return {"id": q["id"], "currency": q["currency"].lower(), "amount": minor, "total": float(total["amount"]),
                "expires_at": q.get("expires_at")}
    except (requests.RequestException, ValueError, KeyError, TypeError, InvalidOperation) as exc:
        log.warning("Whop quote %s: %s", country, exc)
        return None


def create_front_payment(*, confirmation_token, email, plan_ids, return_url, metadata, quote_id=None):
    """Cobro del frente con la tarjeta que el comprador acaba de escribir en los payment elements.
    Devuelve {ok, payment_id, client_secret, status} o {ok: False, error}."""
    if not (config.WHOP_API_KEY and config.WHOP_ACCOUNT_ID):
        return {"ok": False, "error": "not_configured"}
    if not (confirmation_token and plan_ids):
        return {"ok": False, "error": "missing_data"}
    body = {
        "account_id": config.WHOP_ACCOUNT_ID,
        "confirmation_token": confirmation_token,
        "line_items": [{"variant_id": pid, "quantity": 1} for pid in plan_ids],
        "return_url": return_url,
        "metadata": {k: str(v) for k, v in metadata.items()},
    }
    if email:
        body["email"] = email
    if quote_id:  # cobra exactamente lo cotizado, en moneda local
        body["quote_id"] = quote_id
    try:
        resp = requests.post(f"{config.WHOP_API_BASE}/payments", json=body, headers=_headers(), timeout=25)
    except requests.RequestException as exc:
        log.warning("Whop front payment error: %s", exc)
        return {"ok": False, "error": "network"}
    if resp.status_code >= 400:
        log.warning("Whop front payment %s: %s", resp.status_code, resp.text[:800])
        return {"ok": False, "error": f"http_{resp.status_code}"}
    data = resp.json()
    return {"ok": True, "payment_id": data.get("id"), "client_secret": data.get("client_secret"),
            "status": (data.get("status") or "").lower()}


def charge_saved_method(*, member_id, payment_method_id, plan_id, return_url, metadata, ip=None):
    """Upsell en un clic. Devuelve dict: {status: paid|pending|action|failed, url?, payment_id?, error?}."""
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
    if ip:
        body["ip_address"] = ip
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
    url = _next_url(data)
    if url:
        return {"status": "action", "url": url, "payment_id": payment_id}
    status = (data.get("status") or "").lower()
    if status in PAID:
        return {"status": "paid", "payment_id": payment_id}
    if status in WAITING:
        # El cobro corre en segundo plano: se consulta el estado unos segundos por si el banco pide 3DS
        # o el cobro falla. Si sigue en curso, el webhook payment.succeeded entregará el producto.
        for _ in range(config.WHOP_STATUS_POLLS):
            time.sleep(1)
            st = payment_status(payment_id)
            if not st:
                break
            cur = (st.get("status") or "").lower()
            url = _next_url(st)
            if cur == "requires_action" and url:
                return {"status": "action", "url": url, "payment_id": payment_id}
            if cur in PAID:
                return {"status": "paid", "payment_id": payment_id}
            if cur == "canceled" or (st.get("last_payment_error") and cur not in WAITING):
                return {"status": "failed", "error": cur or "declined", "payment_id": payment_id}
            if st.get("last_payment_error") and cur == "requires_confirmation":
                return {"status": "failed", "error": "declined", "payment_id": payment_id}
        return {"status": "pending", "payment_id": payment_id}
    return {"status": "failed", "error": status or "unknown", "payment_id": payment_id}


def cancel_membership(membership_id, at_period_end=True):
    """Cancela la suscripción (por defecto al final del periodo ya pagado). True si Whop la aceptó."""
    if not (config.WHOP_API_KEY and membership_id):
        return False
    try:
        resp = requests.post(f"{config.WHOP_API_BASE}/memberships/{membership_id}/cancel",
                             json={"cancel_at_period_end": bool(at_period_end)}, headers=_headers(), timeout=20)
    except requests.RequestException as exc:
        log.warning("Whop cancel error: %s", exc)
        return False
    if resp.status_code >= 400:
        log.warning("Whop cancel %s: %s", resp.status_code, resp.text[:300])
        return False
    return True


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
        "membership_id": data.get("membership_id"),
        "email": data.get("customer_email"),
        "metadata": data.get("metadata") or {},
        "plan_ids": plan_ids,
        "amount": amount,
        "currency": (total.get("currency") or "usd").lower(),
        "ip": data.get("ip_address"),
        "user_agent": data.get("user_agent"),
    }
