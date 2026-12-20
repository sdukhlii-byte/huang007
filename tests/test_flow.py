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
})
PLANS = {"plan90": "plan_front", "parabolas": "plan_bump1", "oraciones": "plan_bump2", "kit_lider": "plan_kit",
         "ninos": "plan_ninos", "kit_lider_lite": "plan_kitlite", "ninos_lite": "plan_ninoslite", "audio": "plan_audio"}
for k, v in PLANS.items():
    os.environ[f"WHOP_PLAN_{k.upper()}"] = v

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app import app  # noqa: E402
from models import Entitlement, Lead, Order, Session  # noqa: E402
from services import content, whop  # noqa: E402

ANSWERS = {"tradicion": "evangelico", "edad": "45-54", "frecuencia": "rara", "entiendes": "partes",
           "barrera": "dificil", "objetivo": "liderar", "q_libros": "66", "q_cartas": "pablo",
           "q_mar": "genesis", "minutos": "15", "compromiso": "si"}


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
        self.assertEqual(lead.level, "intermedio")  # 2 aciertos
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
        stats = self.c.get("/admin/stats?token=cron").get_json()
        self.assertIn("lead", stats["leads_por_paso"])

    def test_05_all_pdfs_build(self):
        from services import pdf
        for key in ("oraciones", "kit_lider", "ninos", "ninos_lite"):
            self.assertTrue(pdf.build(key).exists(), key)


if __name__ == "__main__":
    unittest.main()
