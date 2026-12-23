from unittest import TestCase
from uuid import uuid4
from copy import deepcopy

import frappe
from frappe.tests import IntegrationTestCase

from kalkulisto_br.pilot import Practice, DAY
from kalkulisto_br import pilot_store


def command(action, request="A", entity="one", **data):
    return dict(
        issuer="office",
        actor="synthetic",
        payer="payer",
        operation=str(uuid4()),
        version=1,
        at=100,
        evidence="fixture",
        action=action,
        request=request,
        entity=entity,
        **data,
    )


def quote(request="A", entity="one", price=4990):
    return command(
        "quote",
        request,
        entity,
        scope="returns",
        terms="fixture",
        crc="fixture",
        supplier="office",
        professional="accountant",
        beneficiary="office",
        service="pf-irpf",
        price=price,
        milestones={"first": 2000, "last": price - 2000},
    )


def payment(value, transfer="pix", request="A", entity="one"):
    return command(
        "bank",
        request,
        entity,
        transfer=transfer,
        amount=value,
        bank_evidence="bank",
        approved=True,
        beneficiary="office",
    )


def authorize():
    return command("authorize", approved=True, ready=True, mandate=True, coverage=True)


def full():
    return [
        quote(),
        command("accept"),
        command("hold", capacity="hold"),
        payment(4990),
        command("reserve", capacity="confirmed", mandate=True),
        authorize(),
        command("deliver", milestone="first", approved=True),
        command("deliver", milestone="last", approved=True),
    ]


class TestRules(TestCase):
    def setUp(self):
        self.p = Practice("office")
        self.run_command = self.p.apply

    def funded(self, price=4990, request="A", entity="one"):
        run = self.run_command
        run(quote(request, entity, price))
        run(command("accept", request, entity))
        due = run(command("hold", request, entity, capacity="hold"))
        if due:
            run(payment(due, request, request, entity))
        run(command("reserve", request, entity, capacity="confirmed", mandate=True))
        return due

    def test_shared_payer(self):
        self.funded()
        self.run_command(authorize())
        self.funded(request="B")
        self.run_command(
            command("monthly", "contract", coverage=True, approved=True, mandate=True)
        )
        self.assertEqual(self.p.notices, ["B"])
        self.assertEqual(self.p.free("payer"), 4990)
        self.assertRaises(ValueError, self.run_command, quote("C"))
        self.assertEqual(self.funded(request="C", entity="two"), 0)
        self.assertEqual(len(self.p.transfers), 2)
        self.assertEqual(self.p.orders["C"]["allocations"], {"B": 4990})
        self.run_command(command("tick") | {"at": 10 * DAY})
        self.assertEqual(self.p.lots["A"]["consumed"], 0)
        self.run_command(command("deliver", milestone="first", approved=True))
        self.assertEqual(self.p.lots["A"]["consumed"], 2000)

    def test_cancel(self):
        for clause, withdrawal, expected in [
            (True, False, 2490),
            (False, False, 2990),
            (True, True, 2990),
        ]:
            p = Practice("office")
            for c in full()[:-1]:
                p.apply(c)
            p.apply(
                command(
                    "cancel",
                    fee=500,
                    approved=True,
                    validated_clause=clause,
                    withdrawal=withdrawal,
                )
            )
            self.assertEqual(p.free("payer"), expected)
            self.assertEqual(
                p.movements[-1][0], "cancellation" if expected == 2490 else "delivery"
            )
            p.apply(
                command("release_refund", amount=expected, origin="pix", approved=True)
            )
            p.apply(command("refund", amount=expected, origin="pix", approved=True))
            self.assertEqual(p.lots["A"]["returned"], expected)

    def test_partial_duplicate_late(self):
        run = self.run_command
        for c in full()[:3]:
            run(c)
        self.assertRaises(ValueError, run, authorize())
        self.assertRaises(ValueError, run, payment(4000) | {"bank_evidence": None})
        run(payment(4000))
        self.assertFalse(self.p.lots)
        self.assertEqual(self.p.transfers["pix"]["return_due"], 4000)
        late = deepcopy(self.p)
        late.apply(payment(990, "second") | {"at": 2 * DAY, "revalidated": True})
        self.assertEqual(late.orders["A"]["status"], "cancelled")
        self.assertFalse(late.lots)
        run(payment(990, "second"))
        run(full()[4])
        self.assertEqual(self.p.lots["A"]["paid"], 4990)
        self.assertEqual(self.p.orders["A"]["origins"], ["pix", "second"])

    def test_excess(self):
        for c in full()[:3]:
            self.p.apply(c)
        self.p.apply(payment(6000))
        self.p.apply(full()[4])
        self.assertEqual(self.p.apply(payment(6000)), "duplicate")
        self.p.apply(payment(4990, "other"))
        self.assertEqual(
            [x["return_due"] for x in self.p.transfers.values()], [1010, 4990]
        )
        self.p.apply(command("refund", origin="pix", amount=1010, approved=True))
        self.assertRaises(
            ValueError,
            self.p.apply,
            command("refund", origin="pix", amount=1010, approved=True),
        )

    def test_independent_close(self):
        self.funded(10000)
        self.p.apply(authorize())
        self.p.apply(command("progress", gross=4000, policy="approved-v1"))
        self.assertEqual(self.p.reconcile("payer", {"free": 0, "A": 6000}), 6000)
        self.assertRaises(ValueError, self.p.reconcile, "payer", {"free": 0, "A": 5999})
        self.assertRaises(
            ValueError, self.p.reconcile, "payer", {"free": 0, "A": 6000}, True
        )
        for c in full()[-2:]:
            self.p.apply(c)
        self.assertEqual(self.p.orders["A"]["recognized"], 10000)
        self.assertEqual(self.p.reconcile("payer", {"free": 0, "A": 0}, True), 0)

    def test_notice_and_expiry(self):
        self.funded()
        for d in (5, 6, 7):
            self.p.apply(command("tick") | {"at": 100 + d * DAY})
        self.assertEqual(self.p.notices, ["A"])
        self.assertEqual(self.p.free("payer"), 4990)


class TestPilotJournal(IntegrationTestCase):
    def test_replay(self):
        issuer = str(uuid4())
        conf = dict(
            office_id=issuer,
            site_name=frappe.local.site,
            site_role="office",
            pilot_simulator=True,
        )
        previous = frappe.conf.get("kalkulisto_office")
        frappe.conf.kalkulisto_office = conf
        self.addCleanup(frappe.conf.update, {"kalkulisto_office": previous})
        for c in full():
            pilot_store.record(c)
        event = command("dispute", case="MED", amount=4990, assessment="performed")
        for c in (event, event, event | {"operation": str(uuid4())}):
            pilot_store.record(c)
        self.assertRaises(ValueError, pilot_store.record, event | {"amount": 1})
        self.assertEqual(pilot_store.load(issuer, True).lots["A"]["receivable"], 4990)
        win = command("won", case="MED")
        pilot_store.record(win)
        pilot_store.record(win)
        lot = pilot_store.load(issuer, True).lots["A"]
        self.assertEqual(
            (lot["receivable"], lot["available"], lot["consumed"]), (0, 0, 4990)
        )
        sent = []

        def timeout(c):
            sent.append(c["operation"])
            raise TimeoutError

        pilot_store.dispatch(timeout)
        pilot_store.dispatch(lambda c: (issuer, c["operation"]))
        self.assertEqual(len(sent), 11)
        pilot_store.dispatch(timeout)
        self.assertEqual(len(sent), 11)
