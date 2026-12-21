import os
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/seq_test.db")
os.environ["BREVO_API_KEY"] = "test"
os.environ["MAIL_FROM"] = "Biblia Clara <hola@example.com>"

import config  # noqa: E402
from models import FunnelEvent, Lead, Order, Session, init_db  # noqa: E402
from services import sequences  # noqa: E402


class SequencesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if os.path.exists("/tmp/seq_test.db"):
            os.remove("/tmp/seq_test.db")
        init_db()
        # config puede haberse cargado antes (en el test de flujo) sin BREVO_API_KEY
        cls._en = mock.patch("services.mailer.enabled", return_value=True)
        cls._en.start()

    @classmethod
    def tearDownClass(cls):
        cls._en.stop()

    def _lead(self, hours_ago, goal="liderar"):
        s = Session()
        lead = Lead(email=f"x{datetime.now().timestamp()}@ex.com", canon="evangelico", goal=goal,
                    level="intermedio", minutes=10,
                    created_at=datetime.now(timezone.utc) - timedelta(hours=hours_ago))
        s.add(lead)
        s.commit()
        return lead, s

    def test_all_texts_parse(self):
        emails = sequences.load_emails()
        for sid, *_ in sequences.STEPS:
            self.assertIn(sid, emails, sid)
            self.assertTrue(emails[sid]["subject"] and emails[sid]["body"], sid)
        lead, _ = self._lead(1)
        subject, html, text = sequences.render("A1", lead, emails)
        self.assertNotIn("*|", subject + html)
        self.assertIn("/baja/", html)
        self.assertIn(f"/resultado/{lead.id}", html)

    def test_non_buyer_flow_and_gap(self):
        lead, s = self._lead(25)  # A1 (1 h) ya pasó, A2 (24 h) toca
        self.assertEqual(sequences.due_for(lead, s), ["A1"])
        s.add(FunnelEvent(lead_id=lead.id, step="seq:A1", data_json="{}"))
        s.commit()
        self.assertEqual(sequences.due_for(lead, s), [])  # A2 espera 20 h desde A1

    def test_too_late_is_skipped(self):
        lead, s = self._lead(24 * 10)  # todo atrasado más de 48 h
        self.assertEqual(sequences.due_for(lead, s), [])

    def test_buyer_gets_cross_sell_not_recovery(self):
        lead, s = self._lead(80)
        s.add(Order(lead_id=lead.id, kind="front", status="paid", amount=15, whop_payment_id="p1",
                    created_at=datetime.now(timezone.utc) - timedelta(hours=73)))
        s.commit()
        with mock.patch.object(Lead, "is_buyer", new_callable=mock.PropertyMock, return_value=True):
            self.assertEqual(sequences.due_for(lead, s), ["C1"])

    def test_unsubscribed_gets_nothing(self):
        lead, s = self._lead(2)
        s.add(FunnelEvent(lead_id=lead.id, step="unsub", data_json="{}"))
        s.commit()
        self.assertEqual(sequences.due_for(lead, s), [])

    def test_run_sends_once(self):
        lead, s = self._lead(2)
        with mock.patch("services.mailer.send", return_value=True) as send:
            sequences.run()
            sequences.run()
        sent_to = [c.args[0] for c in send.call_args_list]
        self.assertEqual(sent_to.count(lead.email), 1)
        self.assertIn("List-Unsubscribe", send.call_args_list[0].kwargs["headers"])


if __name__ == "__main__":
    unittest.main()
