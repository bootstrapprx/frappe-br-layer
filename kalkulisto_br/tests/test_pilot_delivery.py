from uuid import uuid4

import frappe
from frappe.tests import IntegrationTestCase

from kalkulisto_br import pilot_delivery as worker
from kalkulisto_br.pilot_store import record
from kalkulisto_br.tests.test_pilot import full


class TestLeases(IntegrationTestCase):
    def test_stale_quarantine_and_audit(self):
        issuer = str(uuid4())
        previous = frappe.conf.get("kalkulisto_office")
        self.addCleanup(frappe.conf.update, {"kalkulisto_office": previous})
        frappe.conf.kalkulisto_office = {
            "office_id": issuer,
            "site_id": str(uuid4()),
            "site_name": frappe.local.site,
            "site_role": "office",
            "pilot_simulator": True,
            "capacity_worker": True,
            "pilot_accountant": "reviewer@example.org",
        }
        for cmd in full()[:2]:
            record(cmd)
        original = worker.claim()
        seq, lease, notice = original
        self.assertEqual(
            set(notice),
            {
                "request",
                "payer",
                "entity",
                "operation",
                "stage",
                "version",
                "site",
                "evidence",
                "schemaVersion",
            },
        )
        self.assertIsNone(worker.claim())
        for i in range(5):
            frappe.db.sql(
                "UPDATE g1_outbox SET lease_until=UTC_TIMESTAMP(6)-INTERVAL 1 SECOND WHERE seq=%s",
                (seq,),
            )
            next_job = worker.claim()
            if i < 4:
                self.assertNotEqual(lease, next_job[1])
            else:
                self.assertIsNone(next_job)
            self.assertRaises(
                ValueError, worker.acknowledge, original, notice | {"active": True}
            )
        self.assertTrue(
            frappe.db.sql("SELECT quarantined FROM g1_outbox WHERE seq=%s", (seq,))[0][
                0
            ]
        )
        self.assertRaises(ValueError, worker.redrive, seq, "unauthorized")
        user = frappe.get_doc(
            {
                "doctype": "User",
                "email": "reviewer@example.org",
                "first_name": "Synthetic",
                "send_welcome_email": 0,
            }
        ).insert()
        user.add_roles("Kalkulisto Contador")
        old = frappe.session.user
        try:
            frappe.set_user(user.name)
            worker.redrive(seq, "validated evidence")
            self.assertEqual(worker.claim()[2], notice)
            self.assertEqual(
                frappe.db.sql("SELECT actor FROM g1_redrive WHERE seq=%s", (seq,))[0][
                    0
                ],
                user.name,
            )
        finally:
            frappe.set_user(old)
