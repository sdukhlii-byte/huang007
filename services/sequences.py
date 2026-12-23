"""Secuencias de correo (no compradores, pago abandonado, venta cruzada, Club).

Los textos viven en emails/secuencias.md; aquí están los momentos y las condiciones.
Se llama desde el cron de cada hora. Cada correo se envía una sola vez por persona:
antes de enviar se guarda el evento `seq:<ID>`, así dos cron simultáneos no duplican.
"""
import html as _html
import logging
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

from itsdangerous import BadSignature, URLSafeSerializer

import config
from models import FunnelEvent, Lead, Order, Session
from services import mailer

log = logging.getLogger(__name__)
MD = Path(__file__).resolve().parent.parent / "emails" / "secuencias.md"

MAX_LATE = timedelta(hours=48)     # no enviar correos atrasados (p. ej. al activar esto con leads viejos)
MIN_GAP = timedelta(hours=20)      # entre dos correos de secuencia a la misma persona
URGENT = {"A1", "B1"}              # estos no esperan el MIN_GAP

LEADERS = ("liderar", "responder")
FAMILY = ("familia", "acercarme")

# (id, secuencia, horas desde el inicio, condición extra)
STEPS = [
    ("A1", "A", 1, None), ("A2", "A", 24, None), ("A3", "A", 48, None),
    ("A4", "A", 96, None), ("A5", "A", 120, None), ("A6", "A", 144, None),
    ("B1", "B", 1, None), ("B2", "B", 24, None), ("B3", "B", 48, None),
    ("C1", "C", 72, lambda l: not l.owns("parabolas")),
    ("C2", "C", 168, lambda l: l.goal in LEADERS and not (l.owns("kit_lider") or l.owns("kit_lider_lite"))),
    ("C2-bis", "C", 168, lambda l: l.goal in FAMILY and not (l.owns("ninos") or l.owns("ninos_lite"))),
    ("C3", "C", 336, lambda l: not l.owns("audio")),
    ("C4", "C", 720, None),
    ("D1", "D", 1080, lambda l: not l.owns(config.CLUB)),
    ("D2", "D", 1920, lambda l: not l.owns(config.CLUB)),
    ("D3", "D", 2184, lambda l: not l.owns(config.CLUB)),
]


def _utc(dt):
    if dt is None:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


# ---------- textos ----------

def load_emails():
    """{'A1': {'subject':..., 'preheader':..., 'body': markdown}} a partir de emails/secuencias.md"""
    out = {}
    text = MD.read_text(encoding="utf-8")
    for m in re.finditer(r"^### (\S+) · .*?$(.*?)(?=^### |^## |^---\s*$|\Z)", text, re.M | re.S):
        sid, block = m.group(1), m.group(2)
        subj = re.search(r"^\*\*Asunto:\*\*\s*(.+)$", block, re.M)
        pre = re.search(r"^\*\*Preheader:\*\*\s*(.+)$", block, re.M)
        body = re.sub(r"^\*\*(Asunto|Preheader):\*\*.*$", "", block, flags=re.M)
        body = "\n".join(l for l in body.splitlines() if not l.lstrip().startswith(">")).strip()
        out[sid] = {"subject": subj.group(1).strip() if subj else sid,
                    "preheader": pre.group(1).strip() if pre else "", "body": body}
    return out


def merge(text, lead):
    values = {
        "PLANURL": f"{config.BASE_URL}/{'video?l=' if lead.from_video else 'resultado/'}{lead.id}",
        "OFERTA": f"{config.BASE_URL}/oferta/{lead.id}",
        "ACCESO": f"{config.BASE_URL}/mi-plan/{lead.access_token}",
        "NIVEL": lead.level or "",
        "OBJETIVO": lead.goal or "",
        "MINUTOS": str(lead.minutes or 10),
        "CANON": {"catolico": "católica", "evangelico": "evangélica"}.get(lead.canon or "", ""),
    }
    return re.sub(r"\*\|(\w+)\|\*", lambda m: values.get(m.group(1), ""), text)


BTN = ('<p style="text-align:center;margin:24px 0"><a href="{url}" style="background:#7a4a1f;color:#fff;'
       'padding:12px 22px;border-radius:10px;text-decoration:none;font-weight:bold;display:inline-block">{label}</a></p>')


def md_to_html(md):
    def inline(t):
        t = _html.escape(t, quote=False)
        t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
        t = re.sub(r"(?<!\*)\*(?!\s)(.+?)(?<!\s)\*(?!\*)", r"<i>\1</i>", t)
        return re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2" style="color:#7a4a1f">\1</a>', t)

    parts = []
    for block in re.split(r"\n\s*\n", md.strip()):
        lines = [l.rstrip() for l in block.splitlines() if l.strip()]
        if not lines:
            continue
        solo = re.fullmatch(r"\[([^\]]+)\]\(([^)]+)\)", lines[0].strip()) if len(lines) == 1 else None
        if solo:
            parts.append(BTN.format(url=solo.group(2), label=_html.escape(solo.group(1))))
        elif all(re.match(r"\s*([-*]|\d+\.)\s", l) for l in lines):
            items = "".join(f"<li>{inline(re.sub(r'^\s*([-*]|\d+\.)\s+', '', l))}</li>" for l in lines)
            parts.append(f'<ul style="padding-left:20px">{items}</ul>')
        else:
            parts.append(f"<p>{'<br>'.join(inline(l) for l in lines)}</p>")
    return "\n".join(parts)


def _company():
    name = config.COMPANY_LEGAL_NAME
    return config.BRAND if not name or name == "TU EMPRESA" else name


# ---------- baja ----------

def _signer():
    return URLSafeSerializer(config.SECRET_KEY, salt="baja")


def unsub_url(lead):
    return f"{config.BASE_URL}/baja/{_signer().dumps(lead.id)}"


def lead_from_unsub(token):
    try:
        return _signer().loads(token)
    except BadSignature:
        return None


def render(sid, lead, emails=None):
    e = (emails or load_emails())[sid]
    body = md_to_html(merge(e["body"], lead))
    pre = _html.escape(merge(e["preheader"], lead))
    footer = (f'<p style="font-size:12px;color:#888;margin-top:28px">{_html.escape(_company())}. '
              f'Recibes este correo porque hiciste el test de {config.BRAND}. '
              f'<a href="{unsub_url(lead)}" style="color:#888">Darme de baja</a>.</p>')
    html = (f'<div style="display:none;max-height:0;overflow:hidden">{pre}</div>'
            f'<div style="font-family:Arial,Helvetica,sans-serif;max-width:520px;margin:0 auto;color:#23222a;line-height:1.55;font-size:16px">'
            f'<img src="{config.BASE_URL}/static/img/email-header.jpg" alt="{config.BRAND}" width="520" '
            f'style="display:block;width:100%;max-width:520px;height:auto;border-radius:10px;margin:0 0 14px">'
            f'{body}{footer}</div>')
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1: \2", merge(e["body"], lead)).replace("**", "")
    text += f"\n\nDarme de baja: {unsub_url(lead)}"
    return merge(e["subject"], lead), html, text


# ---------- quién recibe qué ----------

def _starts(s, lead, events):
    first_order = (s.query(Order.created_at).filter_by(lead_id=lead.id, kind="front", status="paid")
                   .order_by(Order.created_at).first())
    checkout = min((e.created_at for e in events if e.step == "checkout_started"), default=None)
    return {
        "A": _utc(lead.created_at),
        "B": _utc(checkout),
        "C": _utc(first_order[0]) if first_order else None,
        "D": _utc(first_order[0]) if first_order else None,
    }


def due_for(lead, s, now=None):
    """Lista de ids que le tocan ahora a esta persona (como mucho uno, el más antiguo)."""
    now = now or datetime.now(timezone.utc)
    events = s.query(FunnelEvent).filter_by(lead_id=lead.id).all()
    steps_done = {e.step for e in events}
    if {"unsub", "refund"} & steps_done or not lead.email:
        return []
    last_seq = max((_utc(e.created_at) for e in events if e.step.startswith("seq:")), default=None)
    buyer = lead.is_buyer
    starts = _starts(s, lead, events)
    for sid, seq, hours, cond in STEPS:
        if f"seq:{sid}" in steps_done:
            continue
        if seq in "AB" and buyer:
            continue
        if seq == "A" and lead.from_video:  # la secuencia A habla del test, y esta persona no lo hizo
            continue
        if seq in "CD" and not buyer:
            continue
        start = starts.get(seq)
        if not start:
            continue
        due = start + timedelta(hours=hours)
        if due > now or now - due > MAX_LATE:
            continue
        if cond and not cond(lead):
            continue
        if last_seq and now - last_seq < MIN_GAP and sid not in URGENT:
            continue
        return [sid]
    return []


def run(now=None):
    """Envía lo que toca. Devuelve cuántos correos salieron."""
    if not mailer.enabled():
        return 0
    s = Session()
    emails = load_emails()
    now = now or datetime.now(timezone.utc)
    horizon = now - timedelta(days=200)
    sent = 0
    for lead in s.query(Lead).filter(Lead.created_at >= horizon, Lead.email.isnot(None)).all():
        for sid in due_for(lead, s, now):
            if sid not in emails:
                continue
            s.add(FunnelEvent(lead_id=lead.id, step=f"seq:{sid}", data_json="{}"))
            s.commit()
            subject, html, text = render(sid, lead, emails)
            if mailer.send(lead.email, subject, html, text, headers={
                    "List-Unsubscribe": f"<{unsub_url(lead)}>",
                    "List-Unsubscribe-Post": "List-Unsubscribe=One-Click"}):
                sent += 1
    return sent
