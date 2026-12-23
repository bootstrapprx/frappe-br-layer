import json
from pathlib import Path
from unittest import TestCase
from uuid import uuid4

import frappe
from frappe.tests import IntegrationTestCase

from kalkulisto_br.pilot import Practice
from kalkulisto_br.tests.test_pilot import command, full


def reverse(milestone, **kw):
    return command(
        "reverse_delivery", milestone=milestone, original="fixture", approved=True, **kw
    )


class TestRecovery(TestCase):
    def prepared(self, n=8):
        p = Practice("office")
        for c in full()[:n]:
            p.apply(c)
        return p

    def test_progress_cancel(self):
        p = self.prepared(6)
        p.apply(command("progress", gross=2000, policy="approved"))
        p.apply(command("cancel"))
        self.assertEqual(p.free("payer"), 4990)
        self.assertTrue(p.orders["A"].get("review"))
        with self.assertRaises(ValueError):
            p.reconcile("payer", {"free": 4990, "A": 0}, True)
        adjust = command("adjust_progress", amount=2000, approved=True, posting="JE1")
        self.assertEqual(p.apply(adjust), 2000)
        self.assertEqual(p.apply(adjust), 2000)
        self.assertEqual(p.reconcile("payer", {"free": 4990, "A": 0}, True), 4990)

    def test_reversal(self):
        p = self.prepared()
        for m in ("first", "last"):
            p.apply(reverse(m))
        self.assertEqual(p.transfers["pix"]["return_due"], 4990)
        self.assertEqual(p.free("payer"), 0)
        self.assertEqual(p.lots["A"]["consumed"], 4990)

    def test_dispute_bound(self):
        p = self.prepared()
        p.apply(reverse("first"))
        with self.assertRaises(ValueError):
            p.apply(command("dispute", case="MED", amount=4990, assessment="performed"))

    def test_capture(self):
        for rows in json.loads(
            Path(__file__).with_name("g1_journals.json").read_text()
        ).values():
            p = Practice("office")
            for c, result in rows:
                self.assertEqual(p.apply(c, historical=True), result)
            if "reversals" in p.orders["A"]:
                self.assertRaises(
                    ValueError, p.reconcile, "payer", {"free": 0, "A": 0}, True
                )
                for m in ("first", "last"):
                    p.apply(reverse(m) | {"action": "repair_delivery"})
                self.assertEqual(p.transfers["pix"]["return_due"], 4990)

    def test_cancel_decisions(self):
        for clause, withdrawal, delivery, earned in [
            (True, False, False, 500),
            (False, False, False, 0),
            (True, True, False, 0),
            (True, False, True, 2500),
        ]:
            p = self.prepared(6)
            p.apply(command("progress", gross=3000 if delivery else 2000, policy="v"))
            if delivery:
                p.apply(full()[6])
            p.apply(
                command(
                    "cancel",
                    fee=500,
                    approved=True,
                    validated_clause=clause,
                    withdrawal=withdrawal,
                )
            )
            adjustment = command(
                "adjust_progress",
                amount=(3000 if delivery else 2000) - earned,
                approved=True,
                posting="entry",
            )
            self.assertRaises(ValueError, p.apply, adjustment | {"posting": ""})
            self.assertNotIn(adjustment["operation"], p.receipts)
            p.apply(adjustment)
            self.assertEqual(p.free("payer"), 4990 - earned)
            self.assertEqual(p.orders["A"]["recognized"], earned)
            self.assertEqual(len(p.orders["A"]["delivered"]), int(delivery))
            self.assertRaises(
                ValueError, p.apply, adjustment | {"operation": "another"}
            )

    def test_settle_confirm_and_close(self):
        from kalkulisto_br.pilot import review_close

        p = self.prepared()
        for m, value in (("first", 2000), ("last", 2990)):
            p.apply(reverse(m) | {"operation": m})
            self.assertRaises(ValueError, p.apply, reverse(m))
            confirm = command(
                "confirm_reversal", movement=m, posting=m, approved=True, amount=value
            )
            self.assertRaises(ValueError, p.apply, confirm)
            settle = command(
                "settle_reversal",
                movement=m,
                origin="pix",
                approved=True,
                amount=value,
                external_event="event-" + m,
                bank_evidence="statement-" + m,
            )
            self.assertRaises(ValueError, p.apply, settle | {"bank_evidence": ""})
            p.apply(settle)
            p.apply(settle | {"operation": "retry-" + m})
            self.assertRaises(
                ValueError, p.apply, settle | {"operation": "changed", "amount": 1}
            )
            self.assertRaises(
                ValueError, p.reconcile, "payer", {"free": 0, "A": 0}, True
            )
            p.apply(confirm)
            p.apply(confirm)
        self.assertEqual(p.orders["A"]["corrected"], 4990)
        self.assertEqual(p.free("payer"), 0)
        policy = {
            "approved_by": "fixture",
            "version": 1,
            "effective": 0,
            "issuer": "office",
            "liability_account": "L",
        }
        snapshot = {
            "currency": "BRL",
            "issuer": "office",
            "payer": "payer",
            "policy": 1,
            "bank": {"pix": 4990},
            "performance": {"A": 0},
            "tax_review": {"pix": "t"},
            "adjustments": {"first": -2000, "last": -2990},
            "bank_returns": {"pix": 4990},
            "receivables": {},
            "postings": [
                {"reference": k, "account": "L", "scope": k, "gross": 0}
                for k in ("A", "free")
            ],
        }
        self.assertEqual(review_close(p, "payer", snapshot, policy, 100), [])
        for name, data in (
            ("bank_returns", {"pix": 4989}),
            ("adjustments", {"first": -1999, "last": -2990}),
            ("receivables", {"A": 1}),
        ):
            self.assertIn(
                (name, "payer"),
                review_close(p, "payer", snapshot | {name: data}, policy, 100),
            )

    def test_multiple_lots_and_transfers(self):
        from kalkulisto_br.tests.test_pilot import authorize, payment, quote

        p = self.prepared(3)
        p.apply(payment(3000))
        p.apply(payment(1990, "second"))
        for c in full()[4:7]:
            p.apply(c)
        p.apply(command("cancel"))
        p.apply(quote("B") | {"milestones": {"all": 4990}})
        p.apply(command("accept", "B"))
        self.assertEqual(p.apply(command("hold", "B", capacity="slot")), 2000)
        p.apply(payment(2000, "third", "B"))
        p.apply(command("reserve", "B", capacity="confirmed", mandate=True))
        p.apply(authorize() | {"request": "B"})
        p.apply(command("deliver", "B", milestone="all", approved=True))
        p.apply(reverse("all", amount=3990) | {"request": "B", "operation": "partial"})
        self.assertEqual(
            p.corrections["partial"]["due"],
            {"pix": 1000, "second": 1990, "third": 1000},
        )
        self.assertEqual(p.free("payer"), 0)
        self.assertRaises(
            ValueError,
            p.apply,
            command("refund", origin="pix", amount=1, approved=True),
        )

    def test_progress_dispute_cancel(self):
        p = self.prepared(6)
        p.apply(command("progress", gross=2000, policy="approved"))
        d = command("dispute", amount=4990, assessment="partial", case="dispute")
        p.apply(d)
        self.assertRaises(ValueError, p.apply, command("cancel"))
        p.apply(command("won", case="dispute"))
        p.apply(command("cancel"))
        self.assertEqual(p.orders["A"]["review"], 2000)
        self.assertEqual(p.lots["A"]["receivable"], 0)


class TestStoredRecovery(IntegrationTestCase):
    def test_old_rows_and_new_effects(self):
        from kalkulisto_br import pilot_store

        issuer = str(uuid4())
        previous = frappe.conf.get("kalkulisto_office")
        self.addCleanup(frappe.conf.update, {"kalkulisto_office": previous})
        frappe.conf.kalkulisto_office = {
            "office_id": issuer,
            "site_name": frappe.local.site,
            "site_role": "office",
            "pilot_simulator": True,
        }
        rows = json.loads(Path(__file__).with_name("g1_journals.json").read_text())[
            "delivery"
        ]
        for c, result in rows:
            c["issuer"] = issuer
            frappe.db.sql(
                "INSERT INTO g1_journal(issuer,operation,command_json,result_json) VALUES (%s,%s,%s,%s)",
                (issuer, c["operation"], json.dumps(c), json.dumps(result)),
            )
        self.assertEqual(pilot_store.record(rows[-1][0]), 2990)
        for m, v in (("first", 2000), ("last", 2990)):
            pilot_store.record(
                reverse(m) | {"action": "repair_delivery", "operation": m}
            )
            settle = command(
                "settle_reversal",
                movement=m,
                origin="pix",
                approved=True,
                amount=v,
                external_event="return-" + m,
                bank_evidence="bank",
            )
            pilot_store.record(settle)
            pilot_store.record(settle)
            pilot_store.record(
                command(
                    "confirm_reversal",
                    movement=m,
                    amount=v,
                    posting="JE-" + m,
                    approved=True,
                )
            )
        p = pilot_store.load(issuer, True)
        self.assertEqual(p.returned, {"pix": 4990})
        self.assertEqual(p.reconcile("payer", {"free": 0, "A": 0}, True), 0)
