"""Biblia Clara: quiz -> oferta -> checkout Whop (con bumps) -> OTO -> acceso.
Ejecutar en local:  flask --app app run --debug
Producción (Railway): gunicorn app:app
"""
import json
import logging
import uuid
from datetime import datetime, timezone

from flask import Flask, abort, jsonify, redirect, render_template, request, send_file, url_for

import config
from models import Entitlement, FunnelEvent, Lead, Order, Session, init_db, now
from services import content, mailchimp, mailer, meta_capi, pdf, whop

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("biblia")

app = Flask(__name__)
app.config["SECRET_KEY"] = config.SECRET_KEY
init_db()

CORRECT = {"q_libros": {"evangelico": "66", "catolico": "73"}, "q_cartas": "pablo", "q_mar": "exodo"}
OTO_STEPS = ("1", "1d", "2")


@app.teardown_appcontext
def _remove_session(exc=None):
    Session.remove()


@app.context_processor
def _globals():
    return {"cfg": config, "products": config.PRODUCTS}


# ---------------------------------------------------------------- helpers

def track(lead_id, step, **data):
    s = Session()
    s.add(FunnelEvent(lead_id=lead_id, step=step, data_json=json.dumps(data)))
    s.commit()


def get_lead(lead_id):
    lead = Session().get(Lead, lead_id)
    if not lead:
        abort(404)
    return lead


def lead_by_token(token):
    lead = Session().query(Lead).filter_by(access_token=token).first()
    if not lead or not lead.is_buyer:
        abort(404)
    return lead


def score_answers(answers, canon):
    score = 0
    if answers.get("q_libros") == CORRECT["q_libros"][canon]:
        score += 1
    if answers.get("q_cartas") == CORRECT["q_cartas"]:
        score += 1
    if answers.get("q_mar") == CORRECT["q_mar"]:
        score += 1
    if answers.get("frecuencia") == "diario":
        score += 1
    level = "principiante" if score <= 1 else ("intermedio" if score <= 3 else "avanzado")
    return score, level


def oto_products(lead):
    oto1, downsell = config.GOAL_TO_OTO1.get(lead.goal or "acercarme", ("ninos", "ninos_lite"))
    return {"1": oto1, "1d": downsell, "2": "audio"}


def next_oto_url(lead, step, accepted):
    if step == "1":
        return url_for("oto", step="2" if accepted else "1d", lead_id=lead.id)
    if step == "1d":
        return url_for("oto", step="2", lead_id=lead.id)
    return url_for("gracias", lead_id=lead.id)


def grant(lead, keys):
    s = Session()
    have = set(lead.product_keys)
    for key in keys:
        if key in config.PRODUCTS and key not in have:
            s.add(Entitlement(lead_id=lead.id, product_key=key))
    s.commit()


def day_number(lead):
    if not lead.plan_started_at:
        return 1
    started = lead.plan_started_at
    if started.tzinfo is None:
        started = started.replace(tzinfo=timezone.utc)
    return max(1, min(90, (datetime.now(timezone.utc) - started).days + 1))


# ---------------------------------------------------------------- páginas públicas

@app.get("/")
def home():
    qs = request.query_string.decode()
    return redirect("/quiz" + (f"?{qs}" if qs else ""))


@app.get("/quiz")
def quiz():
    return render_template("quiz.html")


@app.post("/api/lead")
def api_lead():
    data = request.get_json(force=True, silent=True) or {}
    answers = data.get("answers") or {}
    email = (data.get("email") or "").strip().lower()
    if "@" not in email or "." not in email.split("@")[-1]:
        return jsonify({"error": "email"}), 400
    canon = "catolico" if answers.get("tradicion") == "catolico" else "evangelico"
    score, level = score_answers(answers, canon)
    try:
        minutes = int(answers.get("minutos") or 10)
    except ValueError:
        minutes = 10
    s = Session()
    lead = Lead(
        email=email,
        whatsapp=(data.get("whatsapp") or "").strip() or None,
        whatsapp_optin=bool(data.get("whatsapp_optin")),
        canon=canon, age=answers.get("edad"), goal=answers.get("objetivo") or "acercarme",
        minutes=minutes, level=level, score=score,
        answers_json=json.dumps(answers, ensure_ascii=False),
        utm_json=json.dumps(data.get("utm") or {}),
        fbp=data.get("fbp"), fbc=data.get("fbc"),
        client_ip=request.headers.get("X-Forwarded-For", request.remote_addr or "").split(",")[0].strip(),
        user_agent=request.headers.get("User-Agent"),
    )
    s.add(lead)
    s.commit()
    track(lead.id, "lead", level=level, canon=canon, goal=lead.goal)
    mailchimp.upsert_lead(lead, tags=["quiz_completado", f"canon_{canon}", f"objetivo_{lead.goal}", f"nivel_{level}"])
    meta_capi.send_event("Lead", event_id=data.get("event_id") or f"lead_{lead.id}", lead=lead,
                         url=f"{config.BASE_URL}/quiz")
    return jsonify({"lead_id": lead.id, "redirect": url_for("resultado", lead_id=lead.id)})


@app.get("/resultado/<lead_id>")
def resultado(lead_id):
    lead = get_lead(lead_id)
    if lead.is_buyer:
        return redirect(url_for("mi_plan", token=lead.access_token))
    days = content.plan(lead.canon)
    plans = {k: config.whop_plan_id(k) for k in ["plan90", *config.BUMPS]}
    track(lead.id, "offer_view")
    return render_template("resultado.html", lead=lead, preview=days[:5], plans=plans,
                           testimonios=content.testimonios(), error=request.args.get("error"))


@app.post("/api/checkout-started/<lead_id>")
def checkout_started(lead_id):
    lead = get_lead(lead_id)
    data = request.get_json(force=True, silent=True) or {}
    items = [k for k in data.get("items", []) if k in config.PRODUCTS]
    if not lead.checkout_started_at:
        lead.checkout_started_at = now()
        Session().commit()
        mailchimp.add_tags(lead.email, ["checkout_iniciado"])
    value = sum(config.PRODUCTS[k]["price"] for k in items)
    track(lead.id, "checkout_started", items=items)
    meta_capi.send_event("InitiateCheckout", event_id=data.get("event_id") or f"ic_{uuid.uuid4().hex}",
                         lead=lead, value=value, url=f"{config.BASE_URL}/resultado/{lead.id}")
    return jsonify({"ok": True})


@app.get("/pago/retorno/<lead_id>")
def pago_retorno(lead_id):
    """returnUrl de Whop: añade ?payment=pay_...&status=succeeded|failed|canceled"""
    lead = get_lead(lead_id)
    status = request.args.get("status", "")
    if status in ("failed", "canceled"):
        return redirect(url_for("resultado", lead_id=lead.id, error="pago"))
    return redirect(url_for("oto", step="1", lead_id=lead.id, payment=request.args.get("payment", "")))


@app.get("/oto/<step>/<lead_id>")
def oto(step, lead_id):
    if step not in OTO_STEPS:
        abort(404)
    lead = get_lead(lead_id)
    key = oto_products(lead)[step]
    if lead.owns(key) or (step == "1d" and lead.owns(oto_products(lead)["1"])):
        return redirect(next_oto_url(lead, step, accepted=True))
    track(lead.id, f"oto_{step}_view", product=key)
    return render_template("oto.html", lead=lead, step=step, key=key, product=config.PRODUCTS[key],
                           plan_id=config.whop_plan_id(key), payment=request.args.get("payment", ""),
                           error=request.args.get("error"))


@app.post("/api/oto/<step>/<lead_id>")
def api_oto(step, lead_id):
    if step not in OTO_STEPS:
        abort(404)
    lead = get_lead(lead_id)
    data = request.get_json(force=True, silent=True) or {}
    key = oto_products(lead)[step]
    if not data.get("accept"):
        track(lead.id, f"oto_{step}_decline", product=key)
        return jsonify({"next": next_oto_url(lead, step, accepted=False)})
    if lead.owns(key):
        return jsonify({"next": next_oto_url(lead, step, accepted=True)})
    track(lead.id, f"oto_{step}_accept", product=key)
    s = Session()
    s.refresh(lead)
    if config.WHOP_ONE_CLICK and lead.whop_member_id and lead.whop_payment_method_id:
        res = whop.charge_saved_method(
            member_id=lead.whop_member_id, payment_method_id=lead.whop_payment_method_id,
            plan_id=config.whop_plan_id(key),
            return_url=f"{config.BASE_URL}{url_for('oto_retorno', step=step, lead_id=lead.id)}",
            metadata={"lead_id": lead.id, "kind": "upsell", "items": key, "step": step},
        )
        if res["status"] in ("paid", "pending"):
            # El webhook payment.succeeded confirma y entrega; se da acceso ya para no frenar el flujo
            # si el cobro está pagado.
            if res["status"] == "paid":
                grant(lead, [key])
            return jsonify({"next": next_oto_url(lead, step, accepted=True), "payment_id": res.get("payment_id")})
        if res["status"] == "action":
            return jsonify({"redirect": res["url"]})
        log.info("One-click falló (%s); se usa checkout embebido", res.get("error"))
    # Sin tarjeta guardada todavía (webhook en camino) o one-click no disponible: checkout embebido
    return jsonify({"fallback": True, "plan_id": config.whop_plan_id(key), "has_member": bool(lead.whop_member_id)})


@app.get("/oto-retorno/<step>/<lead_id>")
def oto_retorno(step, lead_id):
    lead = get_lead(lead_id)
    status = request.args.get("status", "succeeded")
    if status in ("failed", "canceled"):
        return redirect(url_for("oto", step=step, lead_id=lead.id, error="pago"))
    return redirect(next_oto_url(lead, step, accepted=True))


@app.get("/api/status/<lead_id>")
def api_status(lead_id):
    lead = get_lead(lead_id)
    Session().refresh(lead)
    return jsonify({"buyer": lead.is_buyer, "products": lead.product_keys,
                    "one_click": bool(lead.whop_member_id and lead.whop_payment_method_id)})


@app.get("/gracias/<lead_id>")
def gracias(lead_id):
    lead = get_lead(lead_id)
    track(lead.id, "thank_you")
    return render_template("gracias.html", lead=lead)


# ---------------------------------------------------------------- webhook Whop

@app.post("/webhooks/whop")
def whop_webhook():
    raw = request.get_data()
    try:
        event = whop.verify_webhook(raw, request.headers)
    except whop.WebhookError as exc:
        log.warning("Webhook rechazado: %s", exc)
        return "invalid", 401
    etype = event.get("type", "")
    if etype == "payment.succeeded":
        fulfil_payment(whop.parse_payment(event))
    elif "refund" in etype:
        handle_refund(event)
    return "ok", 200


def fulfil_payment(p):
    s = Session()
    if not p["payment_id"] or s.query(Order).filter_by(whop_payment_id=p["payment_id"]).first():
        return  # idempotente
    meta = p["metadata"]
    lead = s.get(Lead, meta.get("lead_id")) if meta.get("lead_id") else None
    if lead is None and p["email"]:
        lead = s.query(Lead).filter_by(email=p["email"].lower()).order_by(Lead.created_at.desc()).first()
    if lead is None:  # compra sin quiz (link directo): se crea el lead
        lead = Lead(email=(p["email"] or "").lower(), goal="acercarme")
        s.add(lead)
        s.flush()
    keys = [k for k in (config.plan_key_by_whop_id(pid) for pid in p["plan_ids"]) if k]
    if not keys:
        keys = [k for k in (meta.get("items") or "").split(",") if k in config.PRODUCTS]
    kind = "front" if "plan90" in keys else "upsell"
    s.add(Order(lead_id=lead.id, whop_payment_id=p["payment_id"], kind=kind,
                product_keys_json=json.dumps(keys), amount=p["amount"], currency=p["currency"]))
    if p["member_id"]:
        lead.whop_member_id = p["member_id"]
    if p["payment_method_id"]:
        lead.whop_payment_method_id = p["payment_method_id"]
    if kind == "front" and not lead.plan_started_at:
        lead.plan_started_at = now()
    s.commit()
    grant(lead, keys)
    s.refresh(lead)
    track(lead.id, f"paid_{kind}", items=keys, amount=p["amount"])

    tags = ["comprador"] + [f"compro_{k}" for k in keys]
    mailchimp.upsert_lead(lead, tags=tags)
    if kind == "front":
        mailchimp.add_tags(lead.email, [], remove=["checkout_iniciado"])
        send_access_email(lead)
        meta_capi.send_event("Purchase", event_id=p["payment_id"], lead=lead, value=p["amount"],
                             custom={"content_ids": keys, "content_type": "product"})
    else:
        meta_capi.send_event("UpsellPurchase", event_id=p["payment_id"], lead=lead, value=p["amount"],
                             custom={"content_ids": keys})


def handle_refund(event):
    data = event.get("data") or {}
    pay_id = data.get("payment_id") or (data.get("payment") or {}).get("id") or data.get("id")
    s = Session()
    order = s.query(Order).filter_by(whop_payment_id=pay_id).first()
    if not order:
        log.info("Reembolso sin pedido local: %s", pay_id)
        return
    order.status = "refunded"
    for key in order.product_keys:
        s.query(Entitlement).filter_by(lead_id=order.lead_id, product_key=key).delete()
    s.commit()
    lead = s.get(Lead, order.lead_id)
    mailchimp.add_tags(lead.email, ["reembolso"])
    track(order.lead_id, "refund", items=order.product_keys)


def send_access_email(lead):
    html = render_template("email/acceso.html", lead=lead)
    mailer.send(lead.email, "Tu Plan Bíblico de 90 días está listo 📖", html)


# ---------------------------------------------------------------- área del comprador

@app.get("/mi-plan/<token>")
def mi_plan(token):
    lead = lead_by_token(token)
    today = day_number(lead)
    days = content.plan(lead.canon)
    offers = [k for k in ("parabolas", "oraciones", oto_products(lead)["1"], "audio") if not lead.owns(k)]
    return render_template("mi_plan.html", lead=lead, days=days, today=today,
                           intro=content.intro(lead.canon), offers=offers)


@app.get("/mi-plan/<token>/dia/<int:n>")
def dia(token, n):
    lead = lead_by_token(token)
    d = content.day(lead.canon, n)
    if not d:
        abort(404)
    return render_template("dia.html", lead=lead, d=d, n=n, total=90, extended=(lead.minutes or 10) >= 15)


@app.get("/mi-plan/<token>/producto/<key>")
def producto(token, key):
    lead = lead_by_token(token)
    if key not in config.PRODUCTS or key == "plan90" or not lead.owns(key):
        abort(404)
    if key == "audio":
        return render_template("audio.html", lead=lead, days=content.plan(lead.canon),
                               files=pdf.audio_files(lead.canon))
    return render_template("producto.html", lead=lead, key=key, product=config.PRODUCTS[key],
                           items=content.product_items(key))


@app.get("/mi-plan/<token>/comprar/<key>")
def comprar(token, key):
    """Venta cruzada desde el área del comprador (checkout embebido de un producto)."""
    lead = lead_by_token(token)
    if key not in config.PRODUCTS or key == "plan90" or lead.owns(key) or not config.whop_plan_id(key):
        abort(404)
    return render_template("comprar.html", lead=lead, key=key, product=config.PRODUCTS[key],
                           plan_id=config.whop_plan_id(key))


@app.get("/mi-plan/<token>/pdf/<key>")
def descargar_pdf(token, key):
    lead = lead_by_token(token)
    if key not in config.PRODUCTS or not lead.owns(key) or key == "audio":
        abort(404)
    path = pdf.build(key, lead.canon)
    return send_file(path, as_attachment=True, download_name=path.name, mimetype="application/pdf")


# ---------------------------------------------------------------- cron: lectura diaria por correo

@app.get("/cron/daily")
def cron_daily():
    if request.args.get("token") != config.CRON_TOKEN:
        abort(403)
    s = Session()
    sent = 0
    buyers = s.query(Lead).filter(Lead.plan_started_at.isnot(None)).all()
    for lead in buyers:
        if not lead.owns("plan90"):
            continue
        n = day_number(lead)
        if n <= (lead.last_daily_sent or 0) or n > 90:
            continue
        d = content.day(lead.canon, n)
        html = render_template("email/diario.html", lead=lead, d=d, n=n)
        if mailer.send(lead.email, f"Día {n}: {d['titulo']}", html):
            lead.last_daily_sent = n
            sent += 1
    s.commit()
    return jsonify({"sent": sent})


# ---------------------------------------------------------------- legales y salud

@app.get("/privacidad")
def privacidad():
    return render_template("legal.html", page="privacidad")


@app.get("/terminos")
def terminos():
    return render_template("legal.html", page="terminos")


@app.get("/reembolsos")
def reembolsos():
    return render_template("legal.html", page="reembolsos")


@app.get("/healthz")
def healthz():
    return "ok"


@app.get("/admin/stats")
def admin_stats():
    """Embudo por paso (protegido con CRON_TOKEN)."""
    if request.args.get("token") != config.CRON_TOKEN:
        abort(403)
    s = Session()
    rows = s.query(FunnelEvent.step, FunnelEvent.lead_id).all()
    steps = {}
    for step, lid in rows:
        steps.setdefault(step, set()).add(lid)
    revenue = sum(o.amount for o in s.query(Order).filter(Order.status == "paid").all())
    return jsonify({"leads_por_paso": {k: len(v) for k, v in sorted(steps.items())},
                    "ingresos_usd": round(revenue, 2)})


if __name__ == "__main__":
    app.run(debug=True)
