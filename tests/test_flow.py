"""Prueba de punta a punta sin servicios externos: quiz -> lead -> webhook Whop -> OTO -> área del comprador.
Ejecutar: python -m unittest tests/test_flow.py -v
"""
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

TMP = tempfile.mkdtemp()
os.environ.update({
    "DATABASE_URL": f"sqlite:///{TMP}/test.db",
    "WHOP_WEBHOOK_SECRET": "ws_test_secret",
    "WHOP_API_KEY": "test_key",
    "WHOP_ACCOUNT_ID": "biz_test",
    "CRON_TOKEN": "cron",
    "PDF_CACHE_DIR": f"{TMP}/pdfs",
    "BASE_URL": "https://test.local",
    "VIDEO_URL_DIRECT": "https://cdn.test/vsl.mp4",
})
PLANS = {"plan90": "plan_front", "parabolas": "plan_bump1", "oraciones": "plan_bump2", "kit_lider": "plan_kit",
         "ninos": "plan_ninos", "plan30": "plan_p30", "club": "plan_club", "plan_resto": "plan_resto", "kit_lider_lite": "plan_kitlite", "ninos_lite": "plan_ninoslite", "audio": "plan_audio"}
for k, v in PLANS.items():
    os.environ[f"WHOP_PLAN_{k.upper()}"] = v

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app import app  # noqa: E402
from models import Entitlement, Lead, Order, Session  # noqa: E402
from services import content, whop  # noqa: E402

ANSWERS = {"tradicion": "evangelico", "edad": "45-54", "frecuencia": "rara", "entiendes": "partes",
           "barrera": "dificil", "objetivo": "liderar", "q_libros": "66", "q_cartas": "pablo",
           "q_mar": "genesis", "q_abraham": "abraham", "q_david": "daniel", "minutos": "15", "compromiso": "si",
           "duda": "google", "explicar": "poco", "pregunta_dificil": "si", "dificultades": ["estres", "culpa", "soledad"],
           "ejemplo": "hijos", "cambio": ["historia", "orar"]}


def webhook(client, pay_id, lead_id, plan_ids, amount, kind="front", member="mber_1", pm="payt_1"):
    body = json.dumps({"type": "payment.succeeded", "id": f"evt_{pay_id}", "data": {
        "id": pay_id, "status": "paid", "member_id": member, "payment_method_id": pm,
        "customer_email": "test@example.com", "metadata": {"lead_id": lead_id, "kind": kind},
        "line_items": [{"variant_id": p} for p in plan_ids],
        "usd_total": {"amount": str(amount), "currency": "usd", "decimals": 2, "display_decimals": 2}}}).encode()
    return client.post("/webhooks/whop", data=body, headers=whop.sign_for_tests(body, msg_id=f"msg_{pay_id}"),
                       content_type="application/json")


class FlowTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = app.test_client()

    def _lead(self, **over):
        answers = {**ANSWERS, **over}
        r = self.c.post("/api/lead", json={"answers": answers, "email": "test@example.com", "utm": {"utm_source": "fb"}})
        self.assertEqual(r.status_code, 200, r.data)
        return r.get_json()["lead_id"]

    def test_01_quiz_and_offer(self):
        self.assertEqual(self.c.get("/quiz").status_code, 200)
        self.assertEqual(self.c.post("/api/lead", json={"answers": ANSWERS, "email": "malo"}).status_code, 400)
        lid = self._lead()
        lead = Session().get(Lead, lid)
        self.assertEqual(lead.level, "intermedio")  # 3 aciertos de 5
        self.assertEqual(lead.minutes, 15)
        r = self.c.get(f"/resultado/{lid}")
        self.assertEqual(r.status_code, 200)
        html = r.get_data(as_text=True)
        self.assertIn("Intermedio", html)
        self.assertIn("plan_bump1", html)
        self.assertIn("Día 1:", html)
        self.assertEqual(self.c.post(f"/api/checkout-started/{lid}", json={"items": ["plan90"]}).status_code, 200)

    def test_02_full_purchase_and_otos(self):
        lid = self._lead()
        # firma inválida
        bad = self.c.post("/webhooks/whop", data=b"{}", headers={"webhook-id": "x", "webhook-timestamp": "1", "webhook-signature": "v1,abc"})
        self.assertEqual(bad.status_code, 401)
        # compra del frente + bump
        self.assertEqual(webhook(self.c, "pay_front", lid, ["plan_front", "plan_bump1"], 22).status_code, 200)
        webhook(self.c, "pay_front", lid, ["plan_front", "plan_bump1"], 22)  # reintento idempotente
        s = Session()
        s.expire_all()
        lead = s.get(Lead, lid)
        self.assertEqual(sorted(lead.product_keys), ["parabolas", "plan90"])
        self.assertEqual(s.query(Order).filter_by(lead_id=lid).count(), 1)
        self.assertEqual(lead.whop_member_id, "mber_1")
        # OTO 1 según objetivo 'liderar' -> Kit del Líder
        r = self.c.get(f"/oto/1/{lid}")
        self.assertIn("Kit del Líder", r.get_data(as_text=True))
        # rechazar -> downsell
        r = self.c.post(f"/api/oto/1/{lid}", json={"accept": False})
        self.assertTrue(r.get_json()["next"].endswith(f"/oto/1d/{lid}"))
        # aceptar downsell con cobro en un clic simulado
        fake = mock.Mock(status_code=200)
        fake.json.return_value = {"id": "pay_dl", "status": "paid"}
        with mock.patch("services.whop.requests.post", return_value=fake) as m:
            r = self.c.post(f"/api/oto/1d/{lid}", json={"accept": True})
            sent = m.call_args.kwargs["json"]
        self.assertEqual(sent["variant_id"], "plan_kitlite")
        self.assertFalse(sent["off_session"])
        self.assertTrue(r.get_json()["next"].endswith(f"/oto/2/{lid}"))
        # 3DS requerido en OTO 2 -> redirección
        fake2 = mock.Mock(status_code=200)
        fake2.json.return_value = {"id": "pay_au", "status": "open", "next_action": {"type": "redirect", "data": {"url": "https://3ds.example"}}}
        with mock.patch("services.whop.requests.post", return_value=fake2):
            r = self.c.post(f"/api/oto/2/{lid}", json={"accept": True})
        self.assertEqual(r.get_json()["redirect"], "https://3ds.example")
        # el webhook del audio llega después
        webhook(self.c, "pay_au", lid, ["plan_audio"], 17, kind="upsell")
        s.expire_all()
        lead = s.get(Lead, lid)
        self.assertIn("audio", lead.product_keys)
        self.assertIn("kit_lider_lite", lead.product_keys)
        # gracias y estado
        self.assertTrue(self.c.get(f"/api/status/{lid}").get_json()["buyer"])
        self.assertEqual(self.c.get(f"/gracias/{lid}").status_code, 200)

        # área del comprador
        t = lead.access_token
        self.assertEqual(self.c.get(f"/mi-plan/{t}").status_code, 200)
        d1 = self.c.get(f"/mi-plan/{t}/dia/1").get_data(as_text=True)
        self.assertIn("La Creación", d1)
        self.assertIn("Lectura ampliada", d1)  # eligió 15 minutos
        self.assertEqual(self.c.get(f"/mi-plan/{t}/dia/91").status_code, 404)
        self.assertEqual(self.c.get(f"/mi-plan/{t}/producto/parabolas").status_code, 200)
        self.assertEqual(self.c.get(f"/mi-plan/{t}/producto/kit_lider_lite").status_code, 200)
        self.assertEqual(self.c.get(f"/mi-plan/{t}/producto/oraciones").status_code, 404)  # no lo compró
        self.assertEqual(self.c.get(f"/mi-plan/{t}/producto/audio").status_code, 200)
        self.assertEqual(self.c.get(f"/mi-plan/{t}/comprar/oraciones").status_code, 200)
        for key in ("plan90", "parabolas", "kit_lider_lite"):
            r = self.c.get(f"/mi-plan/{t}/pdf/{key}")
            self.assertEqual(r.status_code, 200, key)
            self.assertTrue(r.data.startswith(b"%PDF"))
        self.assertEqual(self.c.get("/mi-plan/token-falso").status_code, 404)

        # reembolso del bump
        body = json.dumps({"type": "refund.created", "data": {"payment_id": "pay_front"}}).encode()
        self.c.post("/webhooks/whop", data=body, headers=whop.sign_for_tests(body, msg_id="msg_ref"))
        s.expire_all()
        self.assertNotIn("plan90", s.get(Lead, lid).product_keys)

    def test_06_payment_elements_saves_card_for_one_click(self):
        """Frente con payment elements: token -> pago en el servidor -> retorno -> tarjeta guardada -> OTO en un clic."""
        lid = self._lead()
        page = self.c.get(f"/resultado/{lid}").get_data(as_text=True)
        self.assertIn("opts.setupFutureUsage = 'off_session'", page)
        self.assertIn('id="pay-btn"', page)
        created = mock.Mock(status_code=201)
        created.json.return_value = {"id": "pay_el1", "status": "open", "client_secret": "cs_123"}
        with mock.patch("services.whop.requests.post", return_value=created) as m:
            r = self.c.post(f"/api/pagar/{lid}", json={"confirmation_token": "ctok_1", "items": ["plan90", "oraciones", "audio"]})
            sent = m.call_args.kwargs["json"]
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.get_json()["client_secret"], "cs_123")
        self.assertEqual(r.get_json()["value"], 22.0)
        self.assertEqual(sent["confirmation_token"], "ctok_1")
        self.assertEqual([li["variant_id"] for li in sent["line_items"]], ["plan_front", "plan_bump2"])  # 'audio' no es bump
        self.assertEqual(sent["metadata"]["lead_id"], str(lid))
        self.assertNotIn("variant_id", sent)
        # pago rechazado por Whop -> 402
        bad = mock.Mock(status_code=400, text="bad token")
        with mock.patch("services.whop.requests.post", return_value=bad):
            self.assertEqual(self.c.post(f"/api/pagar/{lid}", json={"confirmation_token": "x"}).status_code, 402)
        # retorno: el pago de otro lead no se acepta
        def payment(lead_id):
            g = mock.Mock(status_code=200)
            g.json.return_value = {"id": "pay_el1", "status": "paid", "member_id": "mber_el", "payment_method_id": "payt_el",
                                   "customer_email": "test@example.com", "metadata": {"lead_id": str(lead_id), "kind": "front"},
                                   "line_items": [{"variant_id": "plan_front"}, {"variant_id": "plan_bump2"}],
                                   "usd_total": {"amount": "20.0", "currency": "usd"}}
            return g
        s = Session()
        with mock.patch("services.whop.requests.get", return_value=payment("otro")):
            self.c.get(f"/pago/retorno/{lid}?payment=pay_el1&status=succeeded")
        s.expire_all()
        self.assertIsNone(s.get(Lead, lid).whop_payment_method_id)
        # retorno correcto: guarda la tarjeta y entrega sin esperar al webhook
        with mock.patch("services.whop.requests.get", return_value=payment(lid)):
            r = self.c.get(f"/pago/retorno/{lid}?payment=pay_el1&status=succeeded")
        self.assertIn(f"/oto/1/{lid}", r.headers["Location"])
        s.expire_all()
        lead = s.get(Lead, lid)
        self.assertEqual(lead.whop_payment_method_id, "payt_el")
        self.assertEqual(sorted(lead.product_keys), ["oraciones", "plan90"])
        # el webhook llega después: no duplica el pedido
        webhook(self.c, "pay_el1", lid, ["plan_front", "plan_bump2"], 20, member="mber_el", pm="payt_el")
        self.assertEqual(s.query(Order).filter_by(lead_id=lid).count(), 1)
        # OTO 1 en un clic con la tarjeta guardada
        paid = mock.Mock(status_code=200)
        paid.json.return_value = {"id": "pay_up1", "status": "paid"}
        with mock.patch("services.whop.requests.post", return_value=paid) as m:
            r = self.c.post(f"/api/oto/1/{lid}", json={"accept": True})
            sent = m.call_args.kwargs["json"]
        self.assertEqual(sent["payment_method_id"], "payt_el")
        self.assertEqual(sent["member_id"], "mber_el")
        self.assertTrue(r.get_json()["next"].endswith(f"/oto/2/{lid}"))

    def test_07_front_downsell_30_days_and_unlock(self):
        from datetime import timedelta
        from models import FunnelEvent
        lid = self._lead()
        page = self.c.get(f"/oferta/{lid}").get_data(as_text=True)
        self.assertIn("primeros 30 días", page)
        self.assertIn('var FRONT = "plan30"', page)
        created = mock.Mock(status_code=201)
        created.json.return_value = {"id": "pay_d30", "status": "open", "client_secret": "cs_d"}
        with mock.patch("services.whop.requests.post", return_value=created) as m:
            r = self.c.post(f"/api/pagar/{lid}", json={"confirmation_token": "ctok_d", "items": ["plan30"], "front": "plan30"})
            sent = m.call_args.kwargs["json"]
        self.assertEqual(r.get_json()["value"], 7.0)
        self.assertEqual([li["variant_id"] for li in sent["line_items"]], ["plan_p30"])
        webhook(self.c, "pay_d30", lid, ["plan_p30"], 7, member="mber_d", pm="payt_d")
        s = Session()
        s.expire_all()
        lead = s.get(Lead, lid)
        self.assertEqual(lead.plan_days, 30)
        self.assertTrue(lead.is_buyer)
        self.assertEqual(s.query(Order).filter_by(lead_id=lid).first().kind, "front")
        t = lead.access_token
        home = self.c.get(f"/mi-plan/{t}").get_data(as_text=True)
        self.assertIn("Días 31 a 90 bloqueados", home)
        self.assertEqual(self.c.get(f"/mi-plan/{t}/dia/30").status_code, 200)
        self.assertIn(f"/comprar/plan_resto", self.c.get(f"/mi-plan/{t}/dia/31").headers["Location"])
        self.assertEqual(self.c.get(f"/mi-plan/{t}/pdf/plan30").status_code, 200)
        self.assertEqual(self.c.get(f"/mi-plan/{t}/pdf/plan90").status_code, 404)
        # correo de desbloqueo el día 30
        s = Session()
        lead = s.get(Lead, lid)
        lead.plan_started_at = lead.plan_started_at - timedelta(days=29)
        s.commit()
        with mock.patch("app.mailer.send", return_value=True) as ms:
            r = self.c.get("/cron/daily?token=cron")
            subjects = [c.args[1] for c in ms.call_args_list]
        self.assertEqual(r.get_json()["unlock"], 1)
        self.assertIn("Hoy terminas tus 30 días. ¿Seguimos?", subjects)
        # desbloqueo en un clic con la tarjeta guardada
        self.assertIn('id="one"', self.c.get(f"/mi-plan/{t}/comprar/plan_resto").get_data(as_text=True))
        paid = mock.Mock(status_code=200)
        paid.json.return_value = {"id": "pay_rest", "status": "paid"}
        with mock.patch("services.whop.requests.post", return_value=paid) as m:
            r = self.c.post(f"/api/comprar/{t}/plan_resto")
            sent = m.call_args.kwargs["json"]
        self.assertEqual(sent["variant_id"], "plan_resto")
        self.assertEqual(sent["payment_method_id"], "payt_d")
        s.expire_all()
        lead = s.get(Lead, lid)
        self.assertEqual(lead.plan_days, 90)
        self.assertEqual(self.c.get(f"/mi-plan/{t}/dia/31").status_code, 200)
        self.assertEqual(self.c.get(f"/mi-plan/{t}/pdf/plan90").status_code, 200)
        # la oferta vence de verdad
        lid2 = self._lead()
        self.c.get(f"/oferta/{lid2}")
        ev = s.query(FunnelEvent).filter_by(lead_id=lid2, step="ds_view").first()
        ev.created_at = ev.created_at - timedelta(hours=49)
        s.commit()
        self.assertIn(f"/resultado/{lid2}", self.c.get(f"/oferta/{lid2}").headers["Location"])
        r = self.c.post(f"/api/pagar/{lid2}", json={"confirmation_token": "c", "front": "plan30", "source": "oferta"})
        self.assertEqual(r.status_code, 410)

    def test_08_club_subscription(self):
        """Club: no se ofrece en el quiz ni en el checkout; con club=1 se cobra aparte con la tarjeta guardada,
        se entrega por webhook y se quita cuando la membresía termina."""
        self.assertNotIn("club_optin", self.c.get("/quiz").get_data(as_text=True))
        r = self.c.post("/api/lead", json={"answers": dict(ANSWERS), "email": "club@example.com", "club_optin": True})
        lid = r.get_json()["lead_id"]
        page = self.c.get(f"/resultado/{lid}").get_data(as_text=True)
        self.assertNotIn("club-check", page)
        created = mock.Mock(status_code=201)
        created.json.return_value = {"id": "pay_cf", "status": "open", "client_secret": "cs"}
        with mock.patch("services.whop.requests.post", return_value=created) as m:
            r = self.c.post(f"/api/pagar/{lid}", json={"confirmation_token": "ctok", "items": ["plan90"], "club": True})
            sent = m.call_args.kwargs["json"]
        self.assertEqual(sent["metadata"]["club"], "1")
        self.assertEqual([li["variant_id"] for li in sent["line_items"]], ["plan_front"])  # el Club no va en el carrito
        self.assertEqual(r.get_json()["value"], 17.0)
        # llega el pago del frente con club=1 -> se cobra el Club con la tarjeta guardada
        body = json.dumps({"type": "payment.succeeded", "data": {
            "id": "pay_cf", "status": "paid", "member_id": "mber_c", "payment_method_id": "payt_c",
            "customer_email": "club@example.com", "metadata": {"lead_id": lid, "kind": "front", "club": "1"},
            "line_items": [{"variant_id": "plan_front"}], "usd_total": {"amount": "15", "currency": "usd"}}}).encode()
        pending = mock.Mock(status_code=200)
        pending.json.return_value = {"id": "pay_club1", "status": "open"}
        with mock.patch("services.whop.requests.post", return_value=pending) as m, \
                mock.patch("services.whop.requests.get", return_value=mock.Mock(status_code=500, text="")):
            self.c.post("/webhooks/whop", data=body, headers=whop.sign_for_tests(body, msg_id="m_cf"), content_type="application/json")
            charge = m.call_args.kwargs["json"]
        self.assertEqual(charge["variant_id"], "plan_club")
        self.assertEqual(charge["payment_method_id"], "payt_c")
        s = Session()
        self.assertFalse(s.get(Lead, lid).owns("club"))  # aún sin confirmar
        # un segundo aviso del mismo pago no vuelve a cobrar
        with mock.patch("services.whop.requests.post") as m2:
            self.c.post("/webhooks/whop", data=body, headers=whop.sign_for_tests(body, msg_id="m_cf2"), content_type="application/json")
            self.assertFalse(m2.called)
        # Whop confirma el cobro del Club
        body2 = json.dumps({"type": "payment.succeeded", "data": {
            "id": "pay_club1", "status": "paid", "member_id": "mber_c", "payment_method_id": "payt_c", "membership_id": "mem_1",
            "metadata": {"lead_id": lid, "kind": "upsell"}, "line_items": [{"variant_id": "plan_club"}],
            "usd_total": {"amount": "4.99", "currency": "usd"}}}).encode()
        self.c.post("/webhooks/whop", data=body2, headers=whop.sign_for_tests(body2, msg_id="m_c1"), content_type="application/json")
        s.expire_all()
        lead = s.get(Lead, lid)
        self.assertTrue(lead.owns("club"))
        t = lead.access_token
        self.assertIn("Salmos", self.c.get(f"/mi-plan/{t}/club").get_data(as_text=True))
        self.assertEqual(self.c.get(f"/mi-plan/{t}/club/1/30").status_code, 200)
        self.assertEqual(self.c.get(f"/mi-plan/{t}/club/2/1").status_code, 404)
        self.assertIn("Abrir mi Club", self.c.get(f"/mi-plan/{t}").get_data(as_text=True))
        # baja desde el área: llama a Whop con la membresía guardada
        okr = mock.Mock(status_code=200)
        with mock.patch("services.whop.requests.post", return_value=okr) as m:
            r = self.c.post(f"/api/club/cancelar/{t}")
            self.assertIn("/memberships/mem_1/cancel", m.call_args.args[0])
            self.assertTrue(m.call_args.kwargs["json"]["cancel_at_period_end"])
        self.assertTrue(r.get_json()["auto"])
        # 'canceling' mantiene el acceso; al terminar la membresía se quita
        for status, owns in (("canceling", True), ("canceled", False)):
            ev = json.dumps({"type": "membership.updated", "data": {"id": "mem_1", "status": status, "variant_id": "plan_club", "member_id": "mber_c"}}).encode()
            self.c.post("/webhooks/whop", data=ev, headers=whop.sign_for_tests(ev, msg_id=f"m_{status}"), content_type="application/json")
            s.expire_all()
            self.assertEqual(s.get(Lead, lid).owns("club"), owns)
        self.assertTrue(s.get(Lead, lid).owns("plan90"))
        # sin marcar el Club en el quiz, tras el OTO 2 aparece como último paso
        lid2 = self._lead()
        webhook(self.c, "pay_n2", lid2, ["plan_front"], 15, member="mber_n", pm="payt_n")
        r = self.c.post(f"/api/oto/2/{lid2}", json={"accept": False})
        self.assertTrue(r.get_json()["next"].endswith(f"/oto/3/{lid2}"))
        self.assertIn("¿Y el día 91?", self.c.get(f"/oto/3/{lid2}").get_data(as_text=True))
        r = self.c.post(f"/api/oto/3/{lid2}", json={"accept": False})
        self.assertIn("/gracias/", r.get_json()["next"])

    def test_11_email_and_card_on_one_screen(self):
        """Quiz sin correo -> resultado gratis -> el correo se pide junto a la tarjeta."""
        from models import FunnelEvent
        r = self.c.post("/api/lead", json={"answers": ANSWERS})
        self.assertEqual(r.status_code, 200)
        lid = r.get_json()["lead_id"]
        s = Session()
        self.assertIsNone(s.get(Lead, lid).email)
        page = self.c.get(f"/resultado/{lid}").get_data(as_text=True)
        self.assertIn('id="co-email"', page)
        self.assertIn('id="later-email"', page)
        self.assertIn("address: 'minimal'", page)
        self.assertLess(page.index('id="co-email"'), page.index('id="pay-el"'))
        self.assertLess(page.index('id="pay-btn"'), page.index('data-key="parabolas"'))
        self.assertNotIn("cta-locked", page.replace("classList.contains('cta-locked')", ""))
        # sin correo no se crea el pago
        with mock.patch("services.whop.requests.post") as m:
            bad = self.c.post(f"/api/pagar/{lid}", json={"confirmation_token": "c", "items": ["plan90"]})
            self.assertEqual((bad.status_code, bad.get_json()["error"]), (400, "email"))
            self.assertFalse(m.called)
        self.assertEqual(self.c.post(f"/api/email/{lid}", json={"email": "malo"}).status_code, 400)
        created = mock.Mock(status_code=201)
        created.json.return_value = {"id": "pay_one", "status": "open", "client_secret": "cs"}
        with mock.patch("services.whop.requests.post", return_value=created) as m, mock.patch("app.meta_capi.send_event") as capi:
            r = self.c.post(f"/api/pagar/{lid}", json={"confirmation_token": "c", "items": ["plan90"], "email": " Ana@Gmail.com ", "email_event_id": "ev1"})
            self.assertEqual(m.call_args.kwargs["json"]["email"], "ana@gmail.com")
            self.assertEqual((capi.call_args.args[0], capi.call_args.kwargs["event_id"]), ("Lead", "ev1"))
            self.c.post(f"/api/email/{lid}", json={"email": "ana2@gmail.com"})
            self.assertEqual(capi.call_count, 1)  # Lead se envía una sola vez
        self.assertEqual(r.status_code, 200)
        # pasos del formulario: una fila por paso, y solo pasos conocidos
        for st in ("form_ready", "form_ready", "card_complete", "pay_click", "inventado"):
            self.assertEqual(self.c.post(f"/api/ev/{lid}", json={"s": st}).status_code, 204)
        s.expire_all()
        steps = [e.step for e in s.query(FunnelEvent).filter_by(lead_id=lid)]
        self.assertEqual(steps.count("pay_form_ready"), 1)
        self.assertEqual({x for x in steps if x.startswith("pay_")}, {"pay_attempt", "pay_form_ready", "pay_card_complete", "pay_click"})
        # un comprador no cambia su correo desde aquí
        webhook(self.c, "pay_one", lid, ["plan_front"], 17, member="mber_o", pm="payt_o")
        self.c.post(f"/api/email/{lid}", json={"email": "otro@gmail.com"})
        s.expire_all()
        self.assertEqual(s.get(Lead, lid).email, "ana2@gmail.com")
        # si el pago llega sin correo guardado (enlace directo o checkout embebido), se toma el de Whop
        lid2 = self.c.post("/api/lead", json={"answers": ANSWERS}).get_json()["lead_id"]
        with mock.patch("app.mailer.send") as ms:
            webhook(self.c, "pay_two", lid2, ["plan_front"], 17, member="mber_t2", pm="payt_t2")
            self.assertEqual(ms.call_args.args[0], "test@example.com")

    def test_12_stats_before_and_after(self):
        """Cada persona cuenta en la versión en que entró, aunque vuelva después; las pruebas no cuentan."""
        import config
        from datetime import timedelta
        from models import FunnelEvent, now
        s = Session()
        s.query(FunnelEvent).update({"created_at": now() - timedelta(days=900)})
        s.query(Lead).update({"created_at": now() - timedelta(days=900)})
        s.commit()  # lo de otras pruebas queda antes de que se midiera el quiz
        cut = now() - timedelta(days=1)
        def ev(lid, step, at, data="{}"):
            s.add(FunnelEvent(lead_id=lid, step=step, created_at=at, data_json=data))
        old, new = cut - timedelta(hours=5), cut + timedelta(hours=5)
        s.query(FunnelEvent).filter(FunnelEvent.step.like("q%:%")).delete(synchronize_session=False)
        for i in range(10):
            ev(f"vold{i:05d}", "q00:genero", old)
        ev("vold00001", "q01:bienvenida", old)
        for i in range(4):
            ev(f"vnew{i:05d}", "q2_00:q_david", new)
            if i < 3:
                ev(f"vnew{i:05d}", "q2_01:respuesta1", new)
        a = Lead(email="old@example.com", created_at=old); b = Lead(created_at=new)
        t1 = Lead(email="yo@example.com", created_at=new); t2 = Lead(created_at=new, utm_json='{"utm_source": "test_claude"}')
        s.add_all([a, b, t1, t2]); s.flush()
        for x, at in ((a, old), (b, new), (t1, new), (t2, new)):
            ev(x.id, "offer_view", at, '{"ab": "tiers"}')
        ev(a.id, "checkout_started", new)  # volvió desde un correo: sigue contando en «antes»
        ev(b.id, "pay_click", new)
        s.commit()
        versions = [("1", "Antes", None, ""), ("2", "Después", cut.isoformat(), "")]
        with mock.patch.object(config, "FUNNEL_VERSIONS", versions), mock.patch.object(config, "STATS_EXCLUDE_EMAILS", {"yo@example.com"}):
            d = self.c.get("/admin/stats?token=cron&format=json").get_json()
            before = self.c.get("/admin/stats?token=cron&format=json&v=1").get_json()
            html = self.c.get("/admin/stats?token=cron").get_data(as_text=True)
        got = {r["paso"]: (r["versiones"]["1"]["n"], r["versiones"]["2"]["n"]) for r in d["comparacion"]}
        self.assertEqual(got["Abrieron el quiz"], (10, 4))
        self.assertEqual(got["Pasaron la primera pantalla"], (1, 3))
        self.assertEqual(got["Terminaron el quiz y vieron la oferta"], (1, 1))
        self.assertEqual(got["Abrieron el pago"], (1, 0))
        self.assertEqual(got["Tocaron «Pagar»"], (None, 1))
        self.assertEqual(d["version"], "2")
        self.assertEqual(d["quiz_abandono"][0]["paso"], "q_david")
        self.assertEqual(before["quiz_abandono"][0]["paso"], "genero")
        self.assertEqual(before["ab_tarifas"]["tiers"]["leads"], 1)
        self.assertIn("Antes y después", html)

    def _video_lead(self, client):
        import re
        html = client.get("/video?utm_source=fb&fbclid=abc").get_data(as_text=True)
        return re.search(r'var LEAD = "([^"]+)"', html).group(1), html

    def test_16_video_route_off_without_video(self):
        """Sin VIDEO_URL_DIRECT /video lleva al quiz con sus utm y no crea leads."""
        import config
        before = Session().query(Lead).count()
        with mock.patch.object(config, "VIDEO_URL_DIRECT", ""):
            r = app.test_client().get("/video?utm_source=fb&fbclid=abc")
        self.assertEqual(r.status_code, 302)
        self.assertEqual(r.headers["Location"], "/quiz?utm_source=fb&fbclid=abc")
        self.assertEqual(Session().query(Lead).count(), before)

    def test_14_video_route(self):
        """/video: un lead por visitante, sin quiz; elige su Biblia, paga y no recibe correos que hablan del test."""
        from datetime import timedelta
        from models import FunnelEvent, now
        from services import sequences
        c = app.test_client()
        lid, html = self._video_lead(c)
        self.assertEqual(self._video_lead(c)[0], lid)  # recargar no crea otro
        self.assertNotEqual(self._video_lead(app.test_client())[0], lid)
        self.assertIn('name="canon"', html)
        self.assertNotIn("Resultado", html)
        s = Session()
        lead = s.get(Lead, lid)
        self.assertTrue(lead.from_video and lead.fbc.endswith(".abc") and lead.utm["utm_source"] == "fb")
        self.assertEqual(s.query(FunnelEvent).filter_by(lead_id=lid, step="video_view").count(), 1)
        # el lead del quiz no se abre como video
        quiz = self._lead()
        self.assertNotEqual(self._video_lead(c)[0], quiz)
        self.assertNotIn(quiz, app.test_client().get(f"/video?l={quiz}").get_data(as_text=True))
        c.post(f"/api/canon/{lid}", json={"canon": "catolico"})
        c.post(f"/api/ev/{lid}", json={"s": "video_50"})
        c.post(f"/api/email/{lid}", json={"email": "video@example.com"})
        c.post(f"/api/checkout-started/{lid}", json={"items": ["plan90"]})
        s.expire_all()
        lead = s.get(Lead, lid)
        self.assertEqual(lead.canon, "catolico")
        self.assertEqual(s.query(FunnelEvent).filter_by(lead_id=lid, step="video_50").count(), 1)
        self.assertEqual(sequences.due_for(lead, s, now() + timedelta(hours=2)), ["B1"])  # nunca A1
        self.assertIn(f"/video?l={lid}", sequences.merge("*|PLANURL|*", lead))
        # pago fallido: vuelve a su página
        self.assertIn(f"/video?l={lid}", c.get(f"/pago/retorno/{lid}?status=failed").headers["Location"])
        d = c.get("/admin/stats?token=cron&format=json&v=video").get_json()
        row = {x["paso"]: x["versiones"]["video"]["n"] for x in d["comparacion"]}
        self.assertGreaterEqual(row["Abrieron el quiz"], 1)
        self.assertGreaterEqual(row["Abrieron el pago"], 1)
        self.assertEqual(d["quiz_abandono"][0]["paso"], "abrió la página")
        self.assertIn("Ruta video", c.get("/admin/stats?token=cron&v=video").get_data(as_text=True))
        webhook(c, "pay_vid", lid, ["plan_front"], 17, member="mber_v", pm="payt_v")
        self.assertIn("/mi-plan/", c.get("/video").headers["Location"])

    def test_15_local_currency_quote(self):
        lid = self._lead()
        quote = mock.Mock(status_code=201)
        quote.json.return_value = {"id": "pq_1", "currency": "mxn", "expires_at": "2030-01-01T00:00:00Z",
                                   "total": {"amount": "312.45", "currency": "mxn", "decimals": 2, "display_decimals": 2}}
        with mock.patch("services.whop.requests.post", return_value=quote) as m:
            q = self.c.post(f"/api/cotizar/{lid}", json={"country": "MX", "items": ["oraciones"]}).get_json()
            self.assertTrue(m.call_args.args[0].endswith("/payment_quotes"))
            self.assertEqual(m.call_args.kwargs["json"]["presentment_country"], "MX")
            self.assertEqual(len(m.call_args.kwargs["json"]["line_items"]), 2)
            self.assertEqual((q["amount"], q["currency"], q["save_card"]), (31245, "mxn", False))
            self.assertFalse(self.c.post(f"/api/cotizar/{lid}", json={"country": "US"}).get_json()["ok"])
            quote.json.return_value["currency"] = "usd"  # Whop no convirtió: se cobra en USD
            self.assertFalse(self.c.post(f"/api/cotizar/{lid}", json={"country": "MX"}).get_json()["ok"])
        with mock.patch("services.whop.requests.post", return_value=mock.Mock(status_code=400, text="no")):
            self.assertFalse(self.c.post(f"/api/cotizar/{lid}", json={"country": "MX"}).get_json()["ok"])
        paid = mock.Mock(status_code=201)
        paid.json.return_value = {"id": "pay_mx", "status": "open", "client_secret": "cs"}
        with mock.patch("services.whop.requests.post", return_value=paid) as m:
            self.c.post(f"/api/pagar/{lid}", json={"confirmation_token": "c", "items": ["plan90"], "quote_id": "pq_1", "method": "oxxo"})
            self.assertEqual(m.call_args.kwargs["json"]["quote_id"], "pq_1")
            self.c.post(f"/api/pagar/{lid}", json={"confirmation_token": "c", "items": ["plan90"], "quote_id": "otro"})
            self.assertNotIn("quote_id", m.call_args.kwargs["json"])
        # efectivo: vuelve sin haber pagado -> página de espera, sin extras; cuando paga, sigue
        waiting = mock.Mock(status_code=200)
        waiting.json.return_value = {"id": "pay_mx", "status": "open", "metadata": {"lead_id": lid}}
        with mock.patch("services.whop.requests.get", return_value=waiting):
            r = self.c.get(f"/pago/retorno/{lid}?payment=pay_mx&status=pending")
        self.assertIn(f"/pago/pendiente/{lid}", r.headers["Location"])
        self.assertIn("en cuanto llegue tu pago", self.c.get(f"/pago/pendiente/{lid}").get_data(as_text=True))
        webhook(self.c, "pay_mx", lid, ["plan_front"], 17, member="mber_mx", pm=None)
        self.assertIn(f"/oto/1/{lid}", self.c.get(f"/pago/pendiente/{lid}").headers["Location"])

    def test_13_local_price_is_optional(self):
        import app as appmod
        with mock.patch("requests.get", side_effect=OSError("sin red")):
            appmod.FX.update(at=0, rates={})
            self.assertEqual(self.c.get("/api/cambio/mxn").get_json(), {})
        appmod.FX.update(at=0, rates={})
        ok = mock.Mock(); ok.json.return_value = {"usd": {"mxn": 18.0}}
        with mock.patch("requests.get", return_value=ok):
            self.assertEqual(self.c.get("/api/cambio/MXN").get_json(), {"code": "MXN", "rate": 18.0})
        self.assertEqual(self.c.get("/api/cambio/XXX").get_json(), {})

    def test_03_catholic_plan_and_family_oto(self):
        lid = self._lead(tradicion="catolico", objetivo="familia", q_libros="73")
        lead = Session().get(Lead, lid)
        self.assertEqual(lead.canon, "catolico")
        webhook(self.c, "pay_cat", lid, ["plan_front"], 15, member="mber_2", pm="payt_2")
        self.assertIn("Biblia para niños", self.c.get(f"/oto/1/{lid}").get_data(as_text=True))
        cat = content.plan("catolico")
        self.assertEqual(cat[53]["lectura"], "Eclesiástico (Sirácida) 2:1-11")
        self.assertEqual(cat[62]["titulo"], "Tobías: Dios acompaña el camino")
        self.assertIn("Salmo 23 (22)", cat[49]["lectura"])
        self.assertEqual(content.plan("evangelico")[53]["titulo"], "Un tiempo para todo")
        Session().expire_all()
        t = Session().get(Lead, lid).access_token
        r = self.c.get(f"/mi-plan/{t}/pdf/plan90")
        self.assertTrue(r.data.startswith(b"%PDF"))

    def test_04_cron_and_stats(self):
        self.assertEqual(self.c.get("/cron/daily?token=no").status_code, 403)
        self.assertEqual(self.c.get("/cron/daily?token=cron").status_code, 200)
        self.assertEqual(self.c.get("/admin/stats?token=no").status_code, 403)
        self.assertIn("comparacion", self.c.get("/admin/stats?token=cron&format=json").get_json())

    def test_05_all_pdfs_build(self):
        from services import pdf
        for key in ("oraciones", "kit_lider", "ninos", "ninos_lite"):
            self.assertTrue(pdf.build(key).exists(), key)


if __name__ == "__main__":
    unittest.main()


class TierTest(unittest.TestCase):
    def test_10_plan_completo(self):
        """El Plan Completo entrega el plan de 90 días, el audio y los dos extras; no se cobran bumps incluidos."""
        os.environ["WHOP_PLAN_COMPLETO"] = "plan_completo"
        os.environ["AB_TIERS"] = "tiers"
        c = app.test_client()
        lid = c.post("/api/lead", json={"answers": ANSWERS, "email": "tier@example.com"}).get_json()["lead_id"]
        page = c.get(f"/resultado/{lid}").get_data(as_text=True)
        self.assertIn('value="completo"', page)
        os.environ["AB_TIERS"] = "single"
        self.assertNotIn('value="completo"', c.get(f"/resultado/{lid}").get_data(as_text=True))
        os.environ["AB_TIERS"] = "tiers"
        with mock.patch.object(whop, "create_front_payment", return_value={"ok": True, "payment_id": "pay_t", "client_secret": "cs"}) as m:
            r = c.post(f"/api/pagar/{lid}", json={"confirmation_token": "c", "front": "completo", "items": ["parabolas", "oraciones"]})
            self.assertEqual(r.status_code, 200)
            self.assertEqual(m.call_args.kwargs["plan_ids"], ["plan_completo"])
        webhook(c, "pay_tier", lid, ["plan_completo"], 27, member="mber_t", pm="payt_t")
        Session().expire_all()
        lead = Session().get(Lead, lid)
        self.assertTrue({"completo", "plan90", "audio", "parabolas", "oraciones"} <= set(lead.product_keys))
        self.assertEqual(lead.plan_days, 90)


class PwaTest(unittest.TestCase):
    def test_09_pwa(self):
        c = app.test_client()
        r = c.post("/api/lead", json={"answers": {**ANSWERS, "genero": "m"}, "email": "pwa@example.com"})
        lid = r.get_json()["lead_id"]
        webhook(c, "pay_pwa", lid, ["plan_front"], 15, member="mber_pwa", pm="payt_pwa")
        Session().expire_all()
        t = Session().get(Lead, lid).access_token
        m = c.get(f"/mi-plan/{t}/manifest.webmanifest")
        self.assertEqual(m.status_code, 200)
        self.assertEqual(m.get_json()["start_url"], f"/mi-plan/{t}?app=1")
        self.assertEqual(c.get("/mi-plan/nope/manifest.webmanifest").status_code, 404)
        sw = c.get("/sw.js")
        self.assertEqual(sw.status_code, 200)
        self.assertEqual(sw.headers.get("Service-Worker-Allowed"), "/")
        self.assertEqual(c.get("/offline").status_code, 200)
        self.assertEqual(c.get(f"/mi-plan/{t}/hoy").status_code, 302)
        page = c.get(f"/mi-plan/{t}").get_data(as_text=True)
        self.assertIn('rel="manifest"', page)
        self.assertIn('id="install"', page)
        self.assertNotIn('rel="manifest"', c.get("/quiz").get_data(as_text=True))
