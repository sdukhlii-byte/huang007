"""Correo transaccional: API HTTPS de Brevo (si hay BREVO_API_KEY) o cualquier SMTP."""
import logging
import re
import smtplib
from email.message import EmailMessage

import requests

import config

log = logging.getLogger(__name__)
last_error = None


def enabled():
    return bool(config.BREVO_API_KEY or (config.SMTP_HOST and config.SMTP_USER))


def _sender():
    """'Biblia Clara <hola@x.com>' -> ('Biblia Clara', 'hola@x.com')"""
    m = re.match(r"\s*(.*?)\s*<([^>]+)>\s*$", config.MAIL_FROM or "")
    return (m.group(1), m.group(2)) if m else (config.BRAND, (config.MAIL_FROM or "").strip())


def _send_brevo_api(to, subject, html, text, headers=None):
    """Brevo por HTTPS (puerto 443): funciona aunque el hosting bloquee los puertos SMTP (Railway Hobby)."""
    name, email = _sender()
    r = requests.post("https://api.brevo.com/v3/smtp/email", timeout=20, headers={
        "api-key": config.BREVO_API_KEY, "accept": "application/json", "content-type": "application/json"},
        json={"sender": {"name": name, "email": email}, "to": [{"email": to}], "subject": subject,
              "htmlContent": html, "textContent": text or "Abre este correo en un cliente compatible con HTML.",
              **({"headers": headers} if headers else {})})
    if r.status_code >= 300:
        raise RuntimeError(f"Brevo API {r.status_code}: {r.text[:300]}")


def send(to, subject, html, text=None, headers=None):
    global last_error
    last_error = None
    if not (enabled() and to):
        last_error = "SMTP no configurado (faltan SMTP_HOST o SMTP_USER)"
        log.info("SMTP desactivado; correo no enviado a %s: %s", to, subject)
        return False
    if config.BREVO_API_KEY:
        try:
            _send_brevo_api(to, subject, html, text, headers)
            return True
        except (requests.RequestException, RuntimeError) as exc:
            last_error = f"{type(exc).__name__}: {exc}"
            log.warning("Brevo API error: %s", exc)
            return False
    msg = EmailMessage()
    msg["From"] = config.MAIL_FROM
    msg["To"] = to
    msg["Subject"] = subject
    for k, v in (headers or {}).items():
        msg[k] = v
    msg.set_content(text or "Abre este correo en un cliente compatible con HTML.")
    msg.add_alternative(html, subtype="html")
    try:
        with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=20) as s:
            s.starttls()
            s.login(config.SMTP_USER, config.SMTP_PASSWORD)
            s.send_message(msg)
        return True
    except (smtplib.SMTPException, OSError) as exc:
        last_error = f"{type(exc).__name__}: {exc}"
        log.warning("SMTP error: %s", exc)
        return False
