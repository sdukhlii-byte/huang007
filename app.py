"""Biblia Clara: quiz -> oferta -> checkout Whop (con bumps) -> OTO -> acceso.
Ejecutar en local:  flask --app app run --debug
Producción (Railway): gunicorn app:app
"""
import json
import os
import logging
import re
import time
import uuid
from datetime import datetime, timedelta, timezone

from flask import Flask, abort, jsonify, redirect, render_template, request, send_file, url_for

import config
from models import Entitlement, FunnelEvent, Lead, Order, Session, init_db, now
from services import contacts, content, mailer, meta_capi, pdf, sequences, whop

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("biblia")

app = Flask(__name__)
app.config["SECRET_KEY"] = config.SECRET_KEY
# Static files: cached for a year, busted by ?v=<mtime> added to every url_for('static').
app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 31536000
try:
    from flask_compress import Compress
    app.config["COMPRESS_MIMETYPES"] = ["text/html", "text/css", "application/javascript", "text/javascript",
                                        "application/json", "image/svg+xml", "application/manifest+json"]
    Compress(app)
except ImportError:  # compression is a speed-up, never a requirement
    pass


@app.after_request
def _static_cache(resp):
    # Unversioned static URLs (hard-coded in JS/HTML) get one day, versioned ones keep the year.
    if request.path.startswith("/static/") and resp.status_code == 200:
        if "v" not in request.args:
            resp.headers["Cache-Control"] = "public, max-age=86400"
        if resp.mimetype in ("text/css", "application/javascript", "text/javascript", "image/svg+xml"):
            resp.direct_passthrough = False  # read the file so Flask-Compress can gzip CSS/JS
            resp.set_data(resp.get_data())
    return resp


@app.url_defaults
def _static_version(endpoint, values):
    if endpoint == "static" and "filename" in values and "v" not in values:
        try:
            values["v"] = int(os.stat(os.path.join(app.static_folder, values["filename"])).st_mtime)
        except OSError:
            pass
init_db()

CORRECT = {"q_libros": {"evangelico": "66", "catolico": "73"}, "q_cartas": "pablo", "q_mar": "exodo",
           "q_abraham": "abraham", "q_david": "david"}
KNOWLEDGE = ("q_libros", "q_cartas", "q_mar", "q_abraham", "q_david")


def correct_count(answers, canon):
    """Aciertos de las 5 preguntas rápidas del test."""
    n = 0
    for k in KNOWLEDGE:
        right = CORRECT[k][canon] if isinstance(CORRECT[k], dict) else CORRECT[k]
        n += 1 if (answers or {}).get(k) == right else 0
    return n
OTO_STEPS = ("1", "1d", "2", "3")


@app.teardown_appcontext
def _remove_session(exc=None):
    Session.remove()


@app.context_processor
def _globals():
    return {"cfg": config, "products": config.PRODUCTS}


# ---------------------------------------------------------------- helpers

def ab_tiers(lead):
    """Split test: 'tiers' shows the 3-plan selector, 'single' only the $15 plan.
    AB_TIERS env: single (default) | tiers | split."""
    mode = (os.environ.get("AB_TIERS") or "single").lower()
    if mode in ("tiers", "single"):
        return mode
    return "tiers" if int(lead.id.replace("-", "")[:8], 16) % 2 == 0 else "single"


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
    score = correct_count(answers, canon) + (1 if answers.get("frecuencia") == "diario" else 0)
    level = "principiante" if score <= 2 else ("intermedio" if score <= 4 else "avanzado")
    return score, level


def oto_products(lead):
    oto1, downsell = config.GOAL_TO_OTO1.get(lead.goal or "acercarme", ("ninos", "ninos_lite"))
    return {"1": oto1, "1d": downsell, "2": "audio", "3": config.CLUB}


def next_oto_url(lead, step, accepted):
    if step == "1":
        return url_for("oto", step="2" if accepted else "1d", lead_id=lead.id)
    if step == "1d":
        return url_for("oto", step="2", lead_id=lead.id)
    if step == "2" and club_enabled() and not lead.owns(config.CLUB) and not club_requested(lead):
        return url_for("oto", step="3", lead_id=lead.id)
    return url_for("gracias", lead_id=lead.id)


def club_enabled():
    return bool(config.whop_plan_id(config.CLUB))


def club_requested(lead):
    """True si ya se intentó activar el Club para esta persona (para no ofrecerlo ni cobrarlo dos veces)."""
    return Session().query(FunnelEvent).filter_by(lead_id=lead.id, step="club_charge").first() is not None


def club_membership_id(lead):
    ev = (Session().query(FunnelEvent).filter_by(lead_id=lead.id, step="club_membership")
          .order_by(FunnelEvent.id.desc()).first())
    return (json.loads(ev.data_json or "{}").get("membership_id") if ev else None)


def start_club(lead):
    """Activa el Club con la tarjeta guardada cuando la persona lo marcó en el quiz o en el checkout.
    Si no hay tarjeta guardada o el banco pide autenticación, queda la oferta en su área."""
    if not club_enabled() or lead.owns(config.CLUB) or club_requested(lead):
        return
    db = Session()
    db.refresh(lead)
    if not (config.WHOP_ONE_CLICK and lead.whop_member_id and lead.whop_payment_method_id):
        track(lead.id, "club_charge", result="no_card")
        return
    res = whop.charge_saved_method(
        member_id=lead.whop_member_id, payment_method_id=lead.whop_payment_method_id,
        plan_id=config.whop_plan_id(config.CLUB),
        return_url=f"{config.BASE_URL}{url_for('comprar_retorno', token=lead.access_token, key=config.CLUB)}",
        metadata={"lead_id": lead.id, "kind": "upsell", "items": config.CLUB, "step": "checkout_optin"})
    track(lead.id, "club_charge", result=res.get("status"), payment_id=res.get("payment_id"))
    if res.get("status") == "paid":
        grant(lead, [config.CLUB])


def grant(lead, keys):
    s = Session()
    have = set(lead.product_keys)
    keys = list(keys)
    for key in list(keys):  # un paquete entrega también sus productos incluidos
        keys += [k for k in config.PRODUCTS.get(key, {}).get("includes", []) if k not in keys]
    for key in keys:
        if key in config.PRODUCTS and key not in have:
            s.add(Entitlement(lead_id=lead.id, product_key=key))
    s.commit()


def downsell_deadline(lead, start=False):
    """Fecha en que vence la oferta de 30 días para esta persona: DOWNSELL_HOURS desde su primera visita.
    Con start=True registra esa primera visita. Devuelve None si aún no la ha visto."""
    s = Session()
    first = (s.query(FunnelEvent).filter_by(lead_id=lead.id, step="ds_view")
             .order_by(FunnelEvent.created_at.asc()).first())
    if not first:
        if not start:
            return None
        track(lead.id, "ds_view")
        first = (s.query(FunnelEvent).filter_by(lead_id=lead.id, step="ds_view")
                 .order_by(FunnelEvent.created_at.asc()).first())
    t = first.created_at
    if t.tzinfo is None:
        t = t.replace(tzinfo=timezone.utc)
    return t + timedelta(hours=config.DOWNSELL_HOURS)


def downsell_open(lead):
    dl = downsell_deadline(lead)
    return dl is None or datetime.now(timezone.utc) < dl


def client_ip():
    return request.headers.get("X-Forwarded-For", request.remote_addr or "").split(",")[0].strip() or None


def one_click(lead, key, return_url, extra=None):
    """Cobra un producto con la tarjeta guardada. Devuelve el dict de whop.charge_saved_method o None
    si no hay tarjeta guardada."""
    db = Session()
    db.refresh(lead)
    if config.WHOP_ONE_CLICK and not lead.whop_payment_method_id:
        front = db.query(Order).filter_by(lead_id=lead.id, kind="front").order_by(Order.id.desc()).first()
        if front:
            sync_payment(lead, front.whop_payment_id)
            db.refresh(lead)
    if not (config.WHOP_ONE_CLICK and lead.whop_member_id and lead.whop_payment_method_id):
        return None
    meta = {"lead_id": lead.id, "kind": "upsell", "items": key}
    meta.update(extra or {})
    return whop.charge_saved_method(
        member_id=lead.whop_member_id, payment_method_id=lead.whop_payment_method_id,
        plan_id=config.whop_plan_id(key), return_url=return_url, metadata=meta, ip=client_ip())


def day_number(lead):
    if not lead.plan_started_at:
        return 1
    started = lead.plan_started_at
    if started.tzinfo is None:
        started = started.replace(tzinfo=timezone.utc)
    return max(1, min(90, (datetime.now(timezone.utc) - started).days + 1))


# ---------------------------------------------------------------- páginas públicas

# Fotos según el género elegido en el quiz: «nombre-h.webp» (hombre) o «nombre-m.webp» (mujer),
# y si esa versión no existe, la foto de siempre.
IMG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "img")


def gender_of(lead):
    g = (lead.answers or {}).get("genero") if lead is not None else None
    return g if g in ("h", "m") else None


@app.template_global()
def gimg(base, lead=None):
    g = gender_of(lead)
    if g and os.path.exists(os.path.join(IMG_DIR, f"{base}-{g}.webp")):
        return url_for("static", filename=f"img/{base}-{g}.webp")
    return url_for("static", filename=f"img/{base}.webp")


# Arquetipo del resultado: un personaje bíblico según la meta del test (y el nivel, para «acercarme»).
# Versículos de la Reina-Valera 1909 (dominio público); en la versión católica, «el Señor» en lugar de «Jehová».
ARQUETIPOS = {
    "eunuco": ("El etíope", "El buscador",
               "¿Y cómo podré, si alguno no me enseñare?", "Hechos 8:31",
               "Tenía la Escritura en las manos y ganas de entenderla, pero nadie le había explicado el hilo. "
               "Cuando alguien se lo mostró, todo cobró sentido en un solo viaje."),
    "samuel": ("Samuel", "El que escucha",
               "Habla, que tu siervo oye.", "1 Samuel 3:10",
               "Ya conocía el templo y sus costumbres, pero quería oír a Dios de verdad. "
               "Lo que le faltaba no era fe: era aprender a escuchar."),
    "josue": ("Josué", "El que guía a su casa",
              "Yo y mi casa serviremos a {DIOS}.", "Josué 24:15",
              "No quiso vivir su fe solo para él. Decidió que en su casa se iba a conocer a Dios, "
              "y fue el primero en dar el paso."),
    "esdras": ("Esdras", "El maestro",
               "Esdras había preparado su corazón para inquirir la ley de {DIOS}, y para hacer y enseñar.", "Esdras 7:10",
               "Antes de enseñar al pueblo, se preparó él. Conocía la historia completa, "
               "y por eso pudo explicarla a otros con claridad."),
    "felipe": ("Felipe", "El que explica",
               "¿Entiendes lo que lees?", "Hechos 8:30",
               "Cuando le hicieron una pregunta difícil, no se quedó callado: empezó por ese pasaje "
               "y explicó la historia completa hasta llegar a Jesús."),
}
GOAL_ARQ = {"familia": "josue", "liderar": "esdras", "responder": "felipe"}
RETOS = {
    "tiempo": "Tu reto: el tiempo. Por eso tu plan es de {m} minutos, ni uno más.",
    "empezar": "Tu reto: saber por dónde empezar. Tu plan ya trae el orden, día por día.",
    "dificil": "Tu reto: entender lo que lees. Cada día de tu plan viene explicado.",
    "constancia": "Tu reto: no soltarlo a la mitad. Tu plan avanza contigo, y si fallas un día, retomas donde lo dejaste.",
}


def arquetipo(lead):
    goal = lead.goal or "acercarme"
    key = GOAL_ARQ.get(goal) or ("eunuco" if (lead.level or "principiante") == "principiante" else "samuel")
    nombre, titulo, verso, ref, texto = ARQUETIPOS[key]
    verso = verso.replace("{DIOS}", "el Señor" if lead.canon == "catolico" else "Jehová")
    if lead.canon == "catolico":
        verso = verso.replace("a el Señor", "al Señor").replace("de el Señor", "del Señor")
    reto = RETOS.get((lead.answers or {}).get("barrera"), RETOS["empezar"]).format(m=lead.minutes or 10)
    img = None
    for name in (f"arquetipo-{key}-{gender_of(lead)}.webp", f"arquetipo-{key}.webp"):
        if os.path.exists(os.path.join(IMG_DIR, name)):
            img = url_for("static", filename=f"img/{name}")
            break
    return {"key": key, "nombre": nombre, "titulo": titulo, "verso": verso, "ref": ref,
            "texto": texto, "reto": reto, "img": img}


@app.template_global()
def gendered_ready():
    """Bases con versión de hombre y de mujer, para el quiz (JS)."""
    names = os.listdir(IMG_DIR)
    out = {"h": [], "m": []}
    for n in names:
        for g in ("h", "m"):
            if n.endswith(f"-{g}.webp") and not n.startswith("edad-"):
                out[g].append(n[: -len(f"-{g}.webp")])
    out["age"] = [g for g in ("h", "m") if all(f"edad-{g}-{a}.webp" in names for a in ("18-34", "35-44", "45-54", "55"))]
    return out


@app.get("/")
def home():
    qs = request.query_string.decode()
    return redirect("/quiz" + (f"?{qs}" if qs else ""))


@app.get("/quiz")
def quiz():
    return render_template("quiz.html")


_APPLE_PAY_FILE = {}


@app.get("/.well-known/apple-developer-merchantid-domain-association")
def apple_pay_domain_file():
    """Archivo de verificación de Apple Pay para el checkout embebido de Whop.
    Se baja una vez de whop.com y queda en memoria."""
    if "body" not in _APPLE_PAY_FILE:
        import requests
        r = requests.get("https://whop.com/.well-known/apple-platform-integrator/"
                         "apple-developer-merchantid-domain-association", timeout=10)
        if r.status_code != 200:
            abort(502)
        _APPLE_PAY_FILE["body"] = r.content
    return app.response_class(_APPLE_PAY_FILE["body"], mimetype="text/plain")


AVG_MIN_N = 30
_avg_cache = {}


def age_average(age):
    """Promedio real de aciertos (de 5) de quienes hicieron el test en ese rango de edad.
    Solo cuenta a quienes respondieron las 5 preguntas; None si hay menos de AVG_MIN_N."""
    if not age:
        return None
    hit = _avg_cache.get(age)
    if hit and time.time() - hit[0] < 600:
        return hit[1]
    total = n = 0
    for answers_json, canon in Session().query(Lead.answers_json, Lead.canon).filter(Lead.age == age).all():
        try:
            a = json.loads(answers_json or "{}")
        except ValueError:
            continue
        if all(k in a for k in KNOWLEDGE):
            total += correct_count(a, canon or "evangelico")
            n += 1
    res = {"n": n, "avg": round(total / n, 1)} if n >= AVG_MIN_N else None
    _avg_cache[age] = (time.time(), res)
    return res


@app.get("/api/promedio")
def api_promedio():
    return jsonify(age_average(request.args.get("edad", "")[:10]) or {})


@app.post("/api/lead")
def api_lead():
    data = request.get_json(force=True, silent=True) or {}
    answers = data.get("answers") or {}
    email = (data.get("email") or "").strip().lower()
    if email and not valid_email(email):  # el correo es opcional: se pide en el checkout
        return jsonify({"error": "email"}), 400
    canon = "catolico" if answers.get("tradicion") == "catolico" else "evangelico"
    score, level = score_answers(answers, canon)
    if data.get("club_optin") and club_enabled():
        answers["club"] = "si"  # lo marcó junto al correo: sale marcado en el checkout
    try:
        minutes = int(answers.get("minutos") or 10)
    except ValueError:
        minutes = 10
    s = Session()
    lead = Lead(
        email=email or None,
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
    track(lead.id, "finished_quiz", level=level, canon=canon, goal=lead.goal)
    if email:
        track(lead.id, "lead", source="quiz")
        contacts.sync(lead)
    meta_capi.send_event("Lead" if email else "QuizComplete", event_id=data.get("event_id") or f"lead_{lead.id}",
                         lead=lead, url=f"{config.BASE_URL}/quiz")
    return jsonify({"lead_id": lead.id, "redirect": url_for("resultado", lead_id=lead.id)})


def valid_email(email):
    return bool(re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email or "")) and len(email) <= 255


def save_email(lead, email, source, event_id=None):
    """Guarda el correo del lead. La primera vez cuenta como Lead (Meta, Brevo). Un comprador no lo cambia por aquí."""
    if lead.is_buyer or lead.email == email:
        return
    first = not lead.email
    lead.email = email
    Session().commit()
    if first:
        track(lead.id, "lead", source=source)
        meta_capi.send_event("Lead", event_id=event_id or f"lead_{lead.id}", lead=lead,
                             url=f"{config.BASE_URL}/resultado/{lead.id}")
    contacts.sync(lead)


@app.post("/api/email/<lead_id>")
def api_email(lead_id):
    """Correo escrito en el checkout o en «Enviarme el resultado»."""
    lead = get_lead(lead_id)
    data = request.get_json(force=True, silent=True) or {}
    email = str(data.get("email") or "").strip().lower()
    if not valid_email(email):
        return jsonify({"ok": False, "error": "email"}), 400
    source = data.get("source") if data.get("source") in ("checkout", "resultado") else "checkout"
    save_email(lead, email, source, data.get("event_id"))
    return jsonify({"ok": True})


# Pasos del formulario de pago, para saber dónde se detiene la gente (una fila por persona y paso)
PAY_STEPS = {"form_ready", "form_failed", "method_selected", "card_complete", "pay_click", "pay_error", "local_price",
             "video_sound", "video_25", "video_50", "video_75", "video_100"}


@app.post("/api/ev/<lead_id>")
def api_pay_step(lead_id):
    d = request.get_json(force=True, silent=True) or {}
    if d.get("s") not in PAY_STEPS:
        return "", 204
    lead = get_lead(lead_id)
    step = d["s"] if d["s"].startswith(("pay_", "video_")) else f"pay_{d['s']}"
    s = Session()
    if step == "pay_error" or not s.query(FunnelEvent.id).filter_by(lead_id=lead.id, step=step).first():
        track(lead.id, step, detail=str(d.get("d") or "")[:200])
        if step in ("pay_error", "pay_form_failed"):
            log.warning("Checkout %s lead=%s: %s", step, lead.id, str(d.get("d") or "")[:200])
    return "", 204


FX = {"at": 0, "rates": {}}
FX_URL = "https://cdn.jsdelivr.net/npm/@fawazahmed0/currency-api@latest/v1/currencies/usd.min.json"
FX_CODES = {"MXN", "COP", "PEN", "CLP", "GTQ", "HNL", "NIO", "CRC", "DOP", "PYG", "UYU", "BOB", "EUR"}


@app.get("/api/cambio/<code>")
def api_fx(code):
    """Tipo de cambio aproximado para mostrar el precio en moneda local. Si falla, la página no lo muestra."""
    code = code.upper()
    if code not in FX_CODES:
        return jsonify({})
    if time.time() - FX["at"] > 12 * 3600:
        FX["at"] = time.time() - 11.5 * 3600  # si falla, se reintenta en media hora
        try:
            import requests
            data = requests.get(FX_URL, timeout=4).json()["usd"]
            FX["rates"] = {c: float(data[c.lower()]) for c in FX_CODES if data.get(c.lower())}
            FX["at"] = time.time()
        except Exception as exc:  # noqa: BLE001 - es solo informativo
            log.warning("Tipo de cambio: %s", exc)
    rate = FX["rates"].get(code)
    return jsonify({"code": code, "rate": rate} if rate else {})


@app.post("/api/q")
def api_quiz_step():
    """Anonymous quiz progress: one row per visitor and screen, for drop-off by step."""
    d = request.get_json(silent=True) or {}
    v, step = str(d.get("v") or "")[:36], str(d.get("s") or "")[:30]
    try:
        i = int(d.get("i"))
    except (TypeError, ValueError):
        i = -1
    if len(v) < 8 or not step or not 0 <= i < 100:
        return "", 204
    s = Session()
    key = f"q2_{i:02d}:{step}" if d.get("q") == 2 else f"q{i:02d}:{step}"  # q2: quiz nuevo
    if not s.query(FunnelEvent.id).filter_by(lead_id=v, step=key).first():
        s.add(FunnelEvent(lead_id=v, step=key, data_json="{}"))
        s.commit()
    return "", 204


@app.get("/resultado/<lead_id>")
def resultado(lead_id):
    lead = get_lead(lead_id)
    if lead.is_buyer:
        return redirect(url_for("mi_plan", token=lead.access_token))
    days = content.plan(lead.canon)
    plans = {k: config.whop_plan_id(k) for k in [*config.FRONTS, *config.BUMPS, config.CLUB]}
    variant = ab_tiers(lead)
    if variant == "single":
        plans["completo"] = None  # hides the plan selector; the page sells the $15 plan only
    track(lead.id, "offer_view", ab=variant)
    return render_template("resultado.html", lead=lead, preview=days[:5], days=days, plans=plans, ab=variant,
                           arq=arquetipo(lead), ok=correct_count(lead.answers, lead.canon or "evangelico"),
                           avg=age_average(lead.age),
                           audio_day1=pdf.audio_files(lead.canon).get(1),
                           testimonios=content.testimonios(), error=request.args.get("error"))


def offer_url(lead, **kw):
    """Página de venta de esta persona: el resultado del quiz o la página del video."""
    if lead.from_video:
        return url_for("video", l=lead.id, **kw)
    return url_for("resultado", lead_id=lead.id, **kw)


VIDEO_COOKIE = "bc_v"


@app.get("/video")
def video():
    """Ruta B: anuncio -> video -> pago, sin quiz. Cada visitante recibe un lead vacío (sin correo) para poder pagar."""
    s = Session()
    lid = request.args.get("l") or request.cookies.get(VIDEO_COOKIE)
    lead = s.get(Lead, lid) if lid else None
    if lead is not None and not lead.from_video:
        lead = None
    if lead is not None and lead.is_buyer:
        # el enlace del correo abre el plan; una cookie sola también, es el mismo navegador
        return redirect(url_for("mi_plan", token=lead.access_token))
    if not config.VIDEO_URL_DIRECT:  # sin video la ruta está apagada: al quiz, con sus utm
        resp = redirect(url_for("quiz", **{k: v for k, v in request.args.items() if k.startswith("utm_") or k == "fbclid"}))
        resp.headers["Cache-Control"] = "no-store"
        return resp
    if lead is None:
        utm = {k: request.args[k][:300] for k in ("utm_source", "utm_medium", "utm_campaign", "utm_content", "utm_term", "fbclid")
               if request.args.get(k)}
        fbclid = utm.get("fbclid")
        lead = Lead(goal="acercarme", level="principiante", answers_json='{"ruta": "video"}', utm_json=json.dumps(utm),
                    fbp=request.cookies.get("_fbp"),
                    fbc=request.cookies.get("_fbc") or (f"fb.1.{int(time.time() * 1000)}.{fbclid}" if fbclid else None),
                    client_ip=client_ip(), user_agent=request.headers.get("User-Agent"))
        s.add(lead)
        s.commit()
    if not s.query(FunnelEvent.id).filter_by(lead_id=lead.id, step="video_view").first():
        track(lead.id, "video_view")
    plans = {k: config.whop_plan_id(k) for k in [*config.FRONTS, *config.BUMPS]}
    plans["completo"] = None
    resp = app.make_response(render_template("video.html", lead=lead, plans=plans, d1=content.day("evangelico", 1),
                                             testimonios=content.testimonios(), error=request.args.get("error")))
    resp.set_cookie(VIDEO_COOKIE, lead.id, max_age=60 * 86400, httponly=True, samesite="Lax", secure=request.is_secure)
    resp.headers["Cache-Control"] = "no-store"  # cada visitante tiene su propio lead
    return resp


@app.post("/api/canon/<lead_id>")
def api_canon(lead_id):
    """En /video no hay quiz: la Biblia (66 o 73 libros) se elige junto al pago."""
    lead = get_lead(lead_id)
    canon = (request.get_json(force=True, silent=True) or {}).get("canon")
    if canon in ("evangelico", "catolico") and not lead.is_buyer:
        lead.canon = canon
        Session().commit()
    return "", 204


@app.get("/oferta/<lead_id>")
def oferta(lead_id):
    """Downsell del frente para quien no compró el plan completo: los primeros 30 días por menos.
    La oferta vence DOWNSELL_HOURS después de la primera visita; luego vuelve a la oferta completa."""
    lead = get_lead(lead_id)
    if lead.is_buyer:
        return redirect(url_for("mi_plan", token=lead.access_token))
    if not config.whop_plan_id("plan30"):
        return redirect(offer_url(lead))
    deadline = downsell_deadline(lead, start=True)
    if datetime.now(timezone.utc) >= deadline:
        track(lead.id, "ds_expired")
        return redirect(offer_url(lead))
    days = content.plan(lead.canon)
    plans = {k: config.whop_plan_id(k) for k in [*config.FRONTS, *config.BUMPS, config.CLUB]}
    return render_template("oferta.html", lead=lead, preview=days[:config.DOWNSELL_DAYS], plans=plans,
                           deadline=deadline, error=request.args.get("error"))


@app.post("/api/checkout-started/<lead_id>")
def checkout_started(lead_id):
    lead = get_lead(lead_id)
    data = request.get_json(force=True, silent=True) or {}
    items = [k for k in data.get("items", []) if k in config.PRODUCTS]
    if not lead.checkout_started_at:
        lead.checkout_started_at = now()
        lead.fbp = lead.fbp or request.cookies.get("_fbp")  # en /video el píxel crea la cookie después de cargar
        lead.fbc = lead.fbc or request.cookies.get("_fbc")
        Session().commit()
    value = sum(config.PRODUCTS[k]["price"] for k in items)
    track(lead.id, "checkout_started", items=items)
    meta_capi.send_event("InitiateCheckout", event_id=data.get("event_id") or f"ic_{uuid.uuid4().hex}",
                         lead=lead, value=value, url=f"{config.BASE_URL}{offer_url(lead)}")
    return jsonify({"ok": True})


def cart(data):
    """Producto principal y extras elegidos: (front, claves, planes de Whop)."""
    front = data.get("front") if data.get("front") in config.FRONTS else "plan90"
    included = config.PRODUCTS[front].get("includes", [])
    keys = [front] + [k for k in config.BUMPS if k in (data.get("items") or []) and k not in included]
    return front, keys, [config.whop_plan_id(k) for k in keys]


@app.post("/api/cotizar/<lead_id>")
def api_quote(lead_id):
    """Precio del pedido en la moneda del país (cotización de Whop). Sin cotización, la página cobra en USD."""
    get_lead(lead_id)
    data = request.get_json(force=True, silent=True) or {}
    country = str(data.get("country") or "").upper()
    local = config.LOCAL_COUNTRIES.get(country)
    _, _, plan_ids = cart(data)
    if not (config.LOCAL_PRICES and local and all(plan_ids)):
        return jsonify({"ok": False})
    q = whop.create_quote(plan_ids=plan_ids, country=country, ip=client_ip())
    if not q or q["currency"] != local["currency"]:
        return jsonify({"ok": False})
    return jsonify({"ok": True, **q, "save_card": local["save_card"]})


@app.post("/api/pagar/<lead_id>")
def api_pagar(lead_id):
    """Cobro del frente con payment elements. El navegador envía el confirmation token (ctok_) y los
    productos elegidos; el servidor crea el pago en Whop. La tarjeta queda guardada para los upsells."""
    lead = get_lead(lead_id)
    data = request.get_json(force=True, silent=True) or {}
    front, keys, plan_ids = cart(data)
    if front == "plan30" and data.get("source") == "oferta" and not downsell_open(lead):
        return jsonify({"ok": False, "error": "expired"}), 410
    if not all(plan_ids):
        return jsonify({"ok": False, "error": "not_configured"}), 400
    email = str(data.get("email") or "").strip().lower()
    if valid_email(email):
        save_email(lead, email, "checkout", data.get("email_event_id"))
    if not lead.email:
        return jsonify({"ok": False, "error": "email"}), 400
    quote_id = str(data.get("quote_id") or "")
    quote_id = quote_id if quote_id.startswith("pq_") else None
    res = whop.create_front_payment(
        quote_id=quote_id,
        confirmation_token=data.get("confirmation_token"), email=lead.email, plan_ids=plan_ids,
        return_url=f"{config.BASE_URL}{url_for('pago_retorno', lead_id=lead.id)}",
        metadata={"lead_id": lead.id, "kind": "front", "items": ",".join(keys),
                  "club": "1" if (data.get("club") and club_enabled()) else "0"},
    )
    track(lead.id, "pay_attempt", items=keys, ok=res.get("ok"), error=res.get("error"), club=bool(data.get("club")),
          local=bool(quote_id), method=str(data.get("method") or "")[:30])
    if not res.get("ok"):
        return jsonify({"ok": False, "error": res.get("error")}), 402
    return jsonify({"ok": True, "payment_id": res["payment_id"], "client_secret": res["client_secret"],
                    "value": sum(config.PRODUCTS[k]["price"] for k in keys), "items": keys})


def sync_payment(lead, payment_id):
    """Lee el pago en Whop al volver del checkout: guarda member_id y la tarjeta (payt_) sin esperar al
    webhook y, si ya está pagado, entrega el pedido. Devuelve el estado o None."""
    if not (payment_id and payment_id.startswith("pay_")):
        return None
    pay = whop.get_payment(payment_id)
    if not pay:
        return None
    if str((pay.get("metadata") or {}).get("lead_id") or "") != str(lead.id):
        log.warning("Pago %s no pertenece al lead %s", payment_id, lead.id)
        return None
    p = whop.parse_payment({"data": pay})
    s = Session()
    if p["member_id"]:
        lead.whop_member_id = p["member_id"]
    if p["payment_method_id"]:
        lead.whop_payment_method_id = p["payment_method_id"]
    s.commit()
    if p["status"] in whop.PAID or (pay.get("substatus") or "").lower() == "succeeded":
        fulfil_payment(p)
    return p["status"]


@app.get("/pago/retorno/<lead_id>")
def pago_retorno(lead_id):
    """returnUrl de Whop: añade ?payment=pay_...&status=succeeded|failed|canceled"""
    lead = get_lead(lead_id)
    status = request.args.get("status", "")
    if status in ("failed", "canceled"):
        return redirect(offer_url(lead, error="pago"))
    payment = request.args.get("payment", "")
    state = sync_payment(lead, payment)
    Session().refresh(lead)
    # OXXO, SPEI, PSE…: la persona vuelve antes de que el dinero llegue. No se le ofrecen extras hasta que pague.
    if request.args.get("wait") == "1" or (not lead.is_buyer and state not in whop.PAID and status not in ("succeeded", "")):
        return redirect(url_for("pago_pendiente", lead_id=lead.id))
    return redirect(url_for("oto", step="1", lead_id=lead.id, payment=payment))


@app.get("/pago/pendiente/<lead_id>")
def pago_pendiente(lead_id):
    """Pago iniciado con un método que tarda (efectivo, transferencia). El webhook entrega el plan cuando se confirma."""
    lead = get_lead(lead_id)
    if lead.is_buyer:
        return redirect(url_for("oto", step="1", lead_id=lead.id))
    track(lead.id, "pay_pending")
    return render_template("pendiente.html", lead=lead, back=offer_url(lead))


@app.get("/oto/<step>/<lead_id>")
def oto(step, lead_id):
    if step not in OTO_STEPS:
        abort(404)
    lead = get_lead(lead_id)
    key = oto_products(lead)[step]
    if lead.owns(key) or (step == "1d" and lead.owns(oto_products(lead)["1"])):
        return redirect(next_oto_url(lead, step, accepted=True))
    track(lead.id, f"oto_{step}_view", product=key)
    if key in ("kit_lider", "kit_lider_lite"):
        sample = content.estudios()[0]
    elif key in ("ninos", "ninos_lite"):
        sample = content.historias()[0]
    elif key == config.CLUB:
        sample = content.club_months()[0]["days"][0]
    else:
        sample = content.day(lead.canon, 1)
    audio_sample = pdf.audio_files(lead.canon).get(1) if key == "audio" else None
    return render_template("oto.html", lead=lead, step=step, key=key, product=config.PRODUCTS[key], sample=sample,
                           audio_sample=audio_sample, saved_card=bool(lead.whop_payment_method_id),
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
    if data.get("payment") and not lead.whop_payment_method_id:
        sync_payment(lead, data.get("payment"))  # el webhook puede venir con retraso
    res = one_click(lead, key, f"{config.BASE_URL}{url_for('oto_retorno', step=step, lead_id=lead.id)}",
                    extra={"step": step})
    if res:
        if res["status"] in ("paid", "pending"):
            # El webhook payment.succeeded confirma y entrega; se da acceso ya para no frenar el flujo
            # si el cobro está pagado.
            if res["status"] == "paid":
                grant(lead, [key])
            return jsonify({"next": next_oto_url(lead, step, accepted=True), "payment_id": res.get("payment_id")})
        if res["status"] == "action":
            return jsonify({"redirect": res["url"]})
        log.info("One-click falló (%s); se usa checkout embebido", res.get("error"))
    Session().refresh(lead)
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
    elif etype.startswith("membership."):
        handle_membership(event)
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
    kind = "front" if any(k in config.FRONTS for k in keys) else "upsell"
    if not lead.email and p["email"]:
        lead.email = p["email"].lower()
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
    if config.CLUB in keys:
        if p.get("membership_id"):
            track(lead.id, "club_membership", membership_id=p["membership_id"], payment_id=p["payment_id"])
        first_club = s.query(Order).filter(Order.lead_id == lead.id,
                                           Order.product_keys_json.like('%"club"%')).count() == 1
        if first_club:
            mailer.send(lead.email, "Bienvenida al Club: tu plan de este mes ya está abierto",
                        render_template("email/club.html", lead=lead, month=content.club_months()[0],
                                        product=config.PRODUCTS[config.CLUB]))
            meta_capi.send_event("Subscribe", event_id=f"sub_{p['payment_id']}", lead=lead, value=p["amount"],
                                 custom={"content_ids": [config.CLUB]})
    if kind == "front" and str(meta.get("club") or "") == "1":
        start_club(lead)

    contacts.sync(lead, buyer=True)
    if kind == "front":
        send_access_email(lead)
        meta_capi.send_event("Purchase", event_id=p["payment_id"], lead=lead, value=p["amount"],
                             custom={"content_ids": keys, "content_type": "product"})
    else:
        meta_capi.send_event("UpsellPurchase", event_id=p["payment_id"], lead=lead, value=p["amount"],
                             custom={"content_ids": keys})


def handle_membership(event):
    """Suscripción del Club: quita el acceso cuando Whop la da por terminada (cancelada, vencida o impaga)."""
    data = event.get("data") or {}
    variant = data.get("variant_id") or data.get("plan_id") or (data.get("plan") or {}).get("id")
    if variant != config.whop_plan_id(config.CLUB):
        return
    mem_id, status = data.get("id"), (data.get("status") or "").lower()
    s = Session()
    lead = None
    lead_id = (data.get("metadata") or {}).get("lead_id")
    if lead_id:
        lead = s.get(Lead, lead_id)
    if lead is None and mem_id:
        ev = s.query(FunnelEvent).filter(FunnelEvent.step == "club_membership",
                                         FunnelEvent.data_json.like(f'%"{mem_id}"%')).first()
        lead = s.get(Lead, ev.lead_id) if ev else None
    if lead is None and data.get("member_id"):
        lead = s.query(Lead).filter_by(whop_member_id=data["member_id"]).first()
    if lead is None:
        log.info("Membresía sin lead local: %s", mem_id)
        return
    if mem_id and club_membership_id(lead) != mem_id:
        track(lead.id, "club_membership", membership_id=mem_id)
    ended = status in {"canceled", "expired", "past_due", "unresolved", "completed"} or event.get("type", "").endswith("deactivated")
    if ended:
        s.query(Entitlement).filter_by(lead_id=lead.id, product_key=config.CLUB).delete()
        s.commit()
        track(lead.id, "club_ended", status=status)
    elif status in {"active", "trialing", "canceling"}:
        grant(lead, [config.CLUB])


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
    track(order.lead_id, "refund", items=order.product_keys)


def send_access_email(lead):
    html = render_template("email/acceso.html", lead=lead)
    subject = ("Tu Plan Bíblico de 90 días está listo 📖" if lead.plan_days >= 90
               else "Tus primeros 30 días del Plan Bíblico están listos 📖")
    mailer.send(lead.email, subject, html)


# ---------------------------------------------------------------- área del comprador

@app.get("/mi-plan/<token>")
def mi_plan(token):
    lead = lead_by_token(token)
    today = day_number(lead)
    days = content.plan(lead.canon)
    total = lead.plan_days
    if not total:
        return redirect(offer_url(lead))
    o1, o1d = oto_products(lead)["1"], oto_products(lead)["1d"]
    offers = [k for k in ("parabolas", "oraciones", o1, "audio") if not lead.owns(k)]
    if o1 in offers and lead.owns(o1d):
        offers.remove(o1)
    club = None
    if lead.owns(config.CLUB):
        club = "on"
    elif club_enabled():
        club = "offer"
    return render_template("mi_plan.html", lead=lead, days=days, today=min(today, total), total=total,
                           locked=(total < 90), intro=content.intro(lead.canon), guia=content.guia(lead.canon), offers=offers,
                           has_card=bool(lead.whop_payment_method_id), club=club,
                           club_month=(club_current_month(lead) if club == "on" else content.club_months()[0]))


def club_current_month(lead):
    """Mes del Club que toca: uno nuevo cada 30 días desde el primer cobro. Si aún no hay contenido
    para ese mes, se muestra el último disponible."""
    months = content.club_months()
    first = (Session().query(Order).filter(Order.lead_id == lead.id, Order.product_keys_json.like('%"club"%'))
             .order_by(Order.id.asc()).first())
    idx = 0
    if first and first.created_at:
        t = first.created_at if first.created_at.tzinfo else first.created_at.replace(tzinfo=timezone.utc)
        idx = max(0, (datetime.now(timezone.utc) - t).days // 30)
    return months[min(idx, len(months) - 1)]


@app.get("/mi-plan/<token>/club")
def club_home(token):
    lead = lead_by_token(token)
    if not lead.owns(config.CLUB):
        return redirect(url_for("comprar", token=token, key=config.CLUB) if club_enabled() else url_for("mi_plan", token=token))
    cur = club_current_month(lead)
    months = [m for m in content.club_months() if m["n"] <= cur["n"]]
    return render_template("club.html", lead=lead, months=months, cur=cur,
                           canceled=request.args.get("baja"), product=config.PRODUCTS[config.CLUB])


@app.get("/mi-plan/<token>/club/<int:m>/<int:d>")
def club_day(token, m, d):
    lead = lead_by_token(token)
    if not lead.owns(config.CLUB):
        return redirect(url_for("club_home", token=token))
    cur = club_current_month(lead)
    month = next((x for x in content.club_months() if x["n"] == m and m <= cur["n"]), None)
    if not month or not (1 <= d <= len(month["days"])):
        abort(404)
    return render_template("club_dia.html", lead=lead, month=month, d=month["days"][d - 1], n=d,
                           total=len(month["days"]))


@app.post("/api/club/cancelar/<token>")
def club_cancelar(token):
    """Baja del Club desde el área del comprador: se cancela al final del periodo ya pagado."""
    lead = lead_by_token(token)
    mem = club_membership_id(lead)
    ok = whop.cancel_membership(mem) if mem else False
    track(lead.id, "club_cancel_click", ok=ok, membership_id=mem)
    if not ok:
        mailer.send(config.SUPPORT_EMAIL, f"Baja del Club pendiente: {lead.email}",
                    f"<p>{lead.email} pidió la baja del Club y no se pudo cancelar por API (membresía: {mem}). "
                    f"Cancélala en Whop.</p>")
    return jsonify({"ok": True, "auto": ok, "next": url_for("club_home", token=token, baja="1")})


# ---------------------------------------------------------------- PWA: el área del comprador como app

@app.get("/mi-plan/<token>/manifest.webmanifest")
def pwa_manifest(token):
    lead = lead_by_token(token)
    base = f"/mi-plan/{lead.access_token}"
    data = {
        "id": base,
        "name": config.BRAND,
        "short_name": config.BRAND,
        "description": "Tu plan bíblico de cada día",
        "lang": "es",
        "start_url": f"{base}?app=1",
        "scope": base,
        "display": "standalone",
        "orientation": "portrait",
        "background_color": "#fbf8f3",
        "theme_color": "#7a4a1f",
        "icons": [
            {"src": "/static/icons/icon-192.png", "sizes": "192x192", "type": "image/png"},
            {"src": "/static/icons/icon-512.png", "sizes": "512x512", "type": "image/png"},
            {"src": "/static/icons/maskable-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
        ],
        "shortcuts": [{"name": "Lectura de hoy", "url": f"{base}/hoy", "icons": [{"src": "/static/icons/icon-192.png", "sizes": "192x192"}]}],
    }
    resp = jsonify(data)
    resp.headers["Content-Type"] = "application/manifest+json"
    resp.headers["Cache-Control"] = "no-store"
    return resp


@app.get("/sw.js")
def service_worker():
    resp = send_file(os.path.join(app.static_folder, "js", "sw.js"), mimetype="application/javascript")
    resp.headers["Cache-Control"] = "no-cache"
    resp.headers["Service-Worker-Allowed"] = "/"
    return resp


@app.get("/offline")
def offline():
    return render_template("offline.html")


@app.get("/mi-plan/<token>/hoy")
def hoy(token):
    lead = lead_by_token(token)
    return redirect(url_for("dia", token=token, n=min(day_number(lead), lead.plan_days or 90)))


@app.get("/mi-plan/<token>/dia/<int:n>")
def dia(token, n):
    lead = lead_by_token(token)
    d = content.day(lead.canon, n)
    if not d:
        abort(404)
    if n > lead.plan_days:
        if lead.plan_days and config.whop_plan_id("plan_resto"):
            return redirect(url_for("comprar", token=token, key="plan_resto"))
        abort(404)
    upsell = None
    if lead.plan_days < 90 and n >= config.DOWNSELL_DAYS - 9 and config.whop_plan_id("plan_resto"):
        upsell = config.PRODUCTS["plan_resto"]
    return render_template("dia.html", lead=lead, d=d, n=n, total=90, extended=(lead.minutes or 10) >= 15,
                           upsell=upsell, access=lead.plan_days)


@app.get("/mi-plan/<token>/producto/<key>")
def producto(token, key):
    lead = lead_by_token(token)
    if key not in config.PRODUCTS or key in config.PLAN_KEYS or not lead.owns(key):
        abort(404)
    if key == "audio":
        return render_template("audio.html", lead=lead, days=content.plan(lead.canon),
                               files=pdf.audio_files(lead.canon))
    return render_template("producto.html", lead=lead, key=key, product=config.PRODUCTS[key],
                           items=content.product_items(key))


def can_buy(lead, key):
    if key not in config.PRODUCTS or key in config.FRONTS or lead.owns(key) or not config.whop_plan_id(key):
        return False
    if key == "plan_resto":
        return lead.plan_days == config.DOWNSELL_DAYS
    return True


@app.get("/mi-plan/<token>/comprar/<key>")
def comprar(token, key):
    """Venta cruzada desde el área del comprador: un clic con la tarjeta guardada o checkout embebido."""
    lead = lead_by_token(token)
    if not can_buy(lead, key):
        if lead.owns(key) or (key == "plan_resto" and lead.plan_days >= 90):
            return redirect(url_for("mi_plan", token=token))
        abort(404)
    track(lead.id, "cabinet_offer_view", product=key)
    return render_template("comprar.html", lead=lead, key=key, product=config.PRODUCTS[key],
                           plan_id=config.whop_plan_id(key), has_card=bool(lead.whop_payment_method_id),
                           preview=(content.plan(lead.canon)[config.DOWNSELL_DAYS:] if key == "plan_resto" else None),
                           error=request.args.get("error"))


@app.post("/api/comprar/<token>/<key>")
def api_comprar(token, key):
    lead = lead_by_token(token)
    if not can_buy(lead, key):
        return jsonify({"next": url_for("mi_plan", token=token)})
    back = f"{config.BASE_URL}{url_for('comprar_retorno', token=token, key=key)}"
    res = one_click(lead, key, back, extra={"step": "cabinet"})
    track(lead.id, "cabinet_buy_click", product=key, result=(res or {}).get("status", "no_card"))
    if res:
        if res["status"] in ("paid", "pending"):
            if res["status"] == "paid":
                grant(lead, [key])
            return jsonify({"next": url_for("mi_plan", token=token), "payment_id": res.get("payment_id")})
        if res["status"] == "action":
            return jsonify({"redirect": res["url"]})
    return jsonify({"fallback": True})


@app.get("/mi-plan/<token>/comprar-retorno/<key>")
def comprar_retorno(token, key):
    lead = lead_by_token(token)
    if request.args.get("status", "succeeded") in ("failed", "canceled"):
        return redirect(url_for("comprar", token=token, key=key, error="pago"))
    sync_payment(lead, request.args.get("payment", ""))
    return redirect(url_for("mi_plan", token=token))


@app.get("/mi-plan/<token>/pdf/<key>")
def descargar_pdf(token, key):
    lead = lead_by_token(token)
    if key == "plan90" and lead.plan_days >= 90:
        pass  # plan completo, también si llegó por plan30 + plan_resto
    elif key not in config.PRODUCTS or not lead.owns(key) or key in ("audio", "plan_resto", config.CLUB):
        abort(404)
    path = pdf.build(key, lead.canon)
    return send_file(path, as_attachment=True, download_name=path.name, mimetype="application/pdf")


# ---------------------------------------------------------------- cron: lectura diaria por correo

# Quien compró solo 30 días recibe la oferta de los días 31-90 antes y después de terminar.
UNLOCK_MAIL_DAYS = (22, 27, 30, 31, 34, 40)
UNLOCK_SUBJECTS = {
    22: "Te quedan 8 días… y 60 más si quieres",
    27: "Lo que viene después del día 30",
    30: "Hoy terminas tus 30 días. ¿Seguimos?",
    31: "El día 31 te está esperando",
    34: "Te quedaste en el desierto con Israel",
    40: "Último aviso: tu plan sigue abierto en el día 31",
}

# Hora local preferida para la lectura diaria (pregunta «momento» del quiz).
PREF_HOUR = {"manana": 7, "traslado": 7, "mediodia": 12, "noche": 20}


def local_hour(lead):
    from zoneinfo import ZoneInfo
    tz = (lead.answers or {}).get("tz") or "America/Mexico_City"
    try:
        return datetime.now(ZoneInfo(tz)).hour
    except Exception:
        return datetime.now(ZoneInfo("America/Mexico_City")).hour


@app.get("/cron/daily")
def cron_daily():
    if request.args.get("token") != config.CRON_TOKEN:
        abort(403)
    s = Session()
    sent = unlock = 0
    buyers = s.query(Lead).filter(Lead.plan_started_at.isnot(None)).all()
    for lead in buyers:
        total = lead.plan_days
        if not total:
            continue
        n = day_number(lead)
        if total < 90 and n in UNLOCK_MAIL_DAYS and config.whop_plan_id("plan_resto"):
            step = f"unlock_mail_{n}"
            if not s.query(FunnelEvent).filter_by(lead_id=lead.id, step=step).first():
                html = render_template("email/desbloquear.html", lead=lead, n=n,
                                       product=config.PRODUCTS["plan_resto"], nxt=content.day(lead.canon, 31))
                if mailer.send(lead.email, UNLOCK_SUBJECTS.get(n, "Tu plan continúa en el día 31"), html):
                    track(lead.id, step)
                    unlock += 1
        if n <= (lead.last_daily_sent or 0) or n > total:
            continue
        # Con el cron cada hora (?hourly=1) la lectura sale a la hora que eligió en el quiz.
        if request.args.get("hourly") == "1" and local_hour(lead) < PREF_HOUR.get((lead.answers or {}).get("momento"), 7):
            continue
        d = content.day(lead.canon, n)
        html = render_template("email/diario.html", lead=lead, d=d, n=n)
        if mailer.send(lead.email, f"Día {n}: {d['titulo']}", html):
            lead.last_daily_sent = n
            sent += 1
    s.commit()
    seq = sequences.run()
    return jsonify({"sent": sent, "unlock": unlock, "secuencias": seq})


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


@app.route("/baja/<token>", methods=["GET", "POST"])
def baja(token):
    """Baja de las secuencias de marketing (la lectura diaria del plan comprado sigue llegando)."""
    lead_id = sequences.lead_from_unsub(token)
    lead = Session().get(Lead, lead_id) if lead_id else None
    if not lead:
        abort(404)
    s = Session()
    if not s.query(FunnelEvent.id).filter_by(lead_id=lead.id, step="unsub").first():
        s.add(FunnelEvent(lead_id=lead.id, step="unsub", data_json="{}"))
        s.commit()
        contacts.unsubscribe(lead.email)
    if request.method == "POST":  # baja en un clic desde Gmail/Yahoo (List-Unsubscribe-Post)
        return "", 204
    return render_template("baja.html", lead=lead)


@app.get("/admin/test-email")
def admin_test_email():
    """Envía un correo de prueba: /admin/test-email?token=CRON_TOKEN&to=tu@correo.com"""
    if request.args.get("token") != config.CRON_TOKEN:
        abort(403)
    to = (request.args.get("to") or "").strip()
    if "@" not in to:
        return jsonify(ok=False, error="Falta ?to=tu@correo.com"), 400
    ok = mailer.send(to, "Prueba de correo · Biblia Clara",
                     "<p>Si lees esto, el envío de correos de Biblia Clara funciona. ✅</p>",
                     "Si lees esto, el envío de correos de Biblia Clara funciona.")
    return jsonify(ok=ok, error=mailer.last_error, de=config.MAIL_FROM,
                   via="Brevo API" if config.BREVO_API_KEY else f"SMTP {config.SMTP_HOST}")


def _aware(dt):
    return dt.replace(tzinfo=timezone.utc) if dt and dt.tzinfo is None else dt


# Pasos que se comparan entre versiones: (clave, texto, evento o None si se calcula aparte)
COMPARE = [("start", "Abrieron el quiz", None), ("screen2", "Pasaron la primera pantalla", None),
           ("finished", "Terminaron el quiz y vieron la oferta", "offer_view"),
           ("checkout", "Abrieron el pago", "checkout_started"), ("card", "Completaron los datos de pago", "pay_card_complete"),
           ("click", "Tocaron «Pagar»", "pay_click"), ("attempt", "El pago llegó a Whop", "pay_attempt"),
           ("paid", "Pagaron", "paid_front")]
NEW_IN_V2 = {"card", "click"}  # antes no se medían
VIDEO_STEPS = [("video_view", "abrió la página"), ("video_sound", "activó el sonido"), ("video_25", "vio el 25%"),
               ("video_50", "vio el 50%"), ("video_75", "vio el 75%"), ("video_100", "vio el video entero")]
VIDEO_LABELS = {"start": "abrieron la página", "screen2": "activaron el sonido", "finished": "vieron la mitad del video"}


def pct(n, base):
    return round(100 * n / base, 1) if base else None


def version_stats(s):
    """Reparte a cada persona en la versión del embudo en que entró por primera vez y calcula los pasos de cada una."""
    rows = s.query(FunnelEvent.lead_id, FunnelEvent.step, FunnelEvent.created_at, FunnelEvent.data_json).all()
    leads = {x.id: x for x in s.query(Lead).all()}
    skip = {i for i, x in leads.items()
            if (x.email or "").lower() in config.STATS_EXCLUDE_EMAILS or x.utm.get("utm_source") == "test_claude"}
    first, tracking = {}, None
    for lid, step, at, _ in rows:
        at = _aware(at)
        if lid not in first or at < first[lid]:
            first[lid] = at
        if re.match(r"q(2_)?\d\d:", step) and (tracking is None or at < tracking):
            tracking = at
    for i, x in leads.items():
        first[i] = min(first.get(i, _aware(x.created_at)), _aware(x.created_at))
    cuts = [(v, datetime.fromisoformat(frm) if frm else tracking) for v, _, frm, _ in config.FUNNEL_VERSIONS]

    video_ids = {i for i, x in leads.items() if x.from_video}
    vkey = config.VIDEO_ROUTE[0]

    def version_of(lid):
        if lid in video_ids:
            return vkey
        found = None  # None: personas anteriores a que el quiz se midiera
        for v, frm in cuts:
            if frm and first[lid] >= frm:
                found = v
        return found

    out = {v: {"steps": {}, "ab": {}, "ingresos_usd": 0.0} for v in [*(v for v, _ in cuts), vkey]}
    offer_ab = {}
    for lid, step, _, data in rows:
        if lid in skip:
            continue
        # una pestaña abierta con el quiz anterior sigue contando como quiz anterior
        v = version_of(lid)
        if v is None:
            continue
        out[v]["steps"].setdefault(step, set()).add(lid)
        if step == "offer_view":
            offer_ab.setdefault(lid, json.loads(data or "{}").get("ab") or "single")
    for lid, variant in offer_ab.items():
        lead, v = leads.get(lid), version_of(lid)
        if not lead:
            continue
        a = out[v]["ab"].setdefault(variant, {"leads": 0, "compradores": 0, "ingresos_usd": 0.0})
        paid = [o for o in lead.orders if o.status == "paid"]
        a["leads"] += 1
        a["compradores"] += 1 if any(o.kind == "front" for o in paid) else 0
        a["ingresos_usd"] += sum(o.amount for o in paid)
    for i, lead in leads.items():
        if i not in skip and version_of(i):
            out[version_of(i)]["ingresos_usd"] += sum(o.amount for o in lead.orders if o.status == "paid")

    for v, d in out.items():
        prefix = r"q\d\d:" if v == "1" else r"q2_\d\d:"
        quiz = sorted((k, len(ids)) for k, ids in d["steps"].items() if re.match(prefix, k))
        finished = len(d["steps"].get("offer_view", ()))
        if v == vkey:
            quiz = [(f"x:{name}", len(d["steps"].get(ev, ()))) for ev, name in VIDEO_STEPS]
            quiz = quiz if quiz[0][1] else []
        elif quiz:
            quiz.append(("x:terminó y vio la oferta", finished))
        d["quiz"], prev, start = [], None, (quiz[0][1] if quiz else 0)
        for k, n in quiz:
            d["quiz"].append({"paso": k.split(":", 1)[1], "visitantes": n, "de_inicio_pct": pct(n, start) or 0,
                              "perdidos_pct": pct(prev - n, prev) or 0 if prev else 0})
            prev = n
        d["counts"] = {}
        for key, _, ev in COMPARE:
            if key == "start":
                n = start
            elif key == "screen2":
                n = quiz[1][1] if len(quiz) > 1 else 0
            elif key == "finished" and v == vkey:
                n = len(d["steps"].get("video_50", ()))
            else:
                n = len(d["steps"].get(ev, ()))
            d["counts"][key] = None if v == "1" and key in NEW_IN_V2 else n
        for a in d["ab"].values():
            a["conversion_pct"] = round(100 * a["compradores"] / a["leads"], 2)
            a["usd_por_lead"] = round(a["ingresos_usd"] / a["leads"], 2)
            a["ingresos_usd"] = round(a["ingresos_usd"], 2)
        d["ingresos_usd"] = round(d["ingresos_usd"], 2)
    return out


@app.get("/admin/stats")
def admin_stats():
    """Comparación entre versiones del embudo y detalle de una de ellas (protegido con CRON_TOKEN).
    ?v=1|2 elige la versión del detalle; por defecto, la última."""
    if request.args.get("token") != config.CRON_TOKEN:
        abort(403)
    stats = version_stats(Session())
    names = {v: {"nombre": n, "nota": note} for v, n, _, note in config.FUNNEL_VERSIONS}
    names[config.VIDEO_ROUTE[0]] = {"nombre": config.VIDEO_ROUTE[1], "nota": config.VIDEO_ROUTE[2]}
    v = request.args.get("v") or request.args.get("quiz")
    v = v if v in stats else config.FUNNEL_VERSIONS[-1][0]
    compare = []
    for i, (key, label, _) in enumerate(COMPARE):
        cells = {}
        for ver, d in stats.items():
            n = d["counts"][key]
            before = next((d["counts"][k] for k, _, _ in reversed(COMPARE[:i]) if d["counts"][k] is not None), None)
            cells[ver] = {"n": n, "del_anterior_pct": pct(n, before) if n is not None and before else None,
                          "del_inicio_pct": pct(n, d["counts"]["start"]) if n is not None and i else None,
                          "nota": VIDEO_LABELS.get(key) if ver == config.VIDEO_ROUTE[0] else None}
        compare.append({"paso": label, "versiones": cells})
    cur = stats[v]
    data = {"version": v, "versiones": names, "comparacion": compare,
            "leads_por_paso": {k: len(ids) for k, ids in sorted(cur["steps"].items()) if not re.match(r"q\d", k)},
            "ingresos_usd": cur["ingresos_usd"], "ingresos_por_version": {k: d["ingresos_usd"] for k, d in stats.items()},
            "quiz_abandono": cur["quiz"], "ab_tarifas": cur["ab"]}
    if request.args.get("format") == "json":
        return jsonify(data)
    return render_template("admin_stats.html", d=data, few=stats[config.FUNNEL_VERSIONS[-1][0]]["counts"]["start"] < 300)


if __name__ == "__main__":
    app.run(debug=True)
