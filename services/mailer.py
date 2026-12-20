"""Correo transaccional por SMTP (sirve Mailchimp Transactional, SendGrid, Postmark, etc.)."""
import logging
import smtplib
from email.message import EmailMessage

import config

log = logging.getLogger(__name__)


def enabled():
    return bool(config.SMTP_HOST and config.SMTP_USER)


def send(to, subject, html, text=None):
    if not (enabled() and to):
        log.info("SMTP desactivado; correo no enviado a %s: %s", to, subject)
        return False
    msg = EmailMessage()
    msg["From"] = config.MAIL_FROM
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(text or "Abre este correo en un cliente compatible con HTML.")
    msg.add_alternative(html, subtype="html")
    try:
        with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=20) as s:
            s.starttls()
            s.login(config.SMTP_USER, config.SMTP_PASSWORD)
            s.send_message(msg)
        return True
    except (smtplib.SMTPException, OSError) as exc:
        log.warning("SMTP error: %s", exc)
        return False
