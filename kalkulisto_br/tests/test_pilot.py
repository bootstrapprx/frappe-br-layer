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


class TestCommercialWorkflow(IntegrationTestCase):
    def test_same_site_monthly_and_once(self):
        from unittest.mock import patch

        from kalkulisto_br import office_portal
        from kalkulisto_br.office_catalog import catalog, seed
        from kalkulisto_br.office_desk import operations, pilot_review
        from kalkulisto_br.tests.test_office_workflow import request

        seed()
        issuer, payer = str(uuid4()), str(uuid4())
        previous = frappe.conf.get("kalkulisto_office")
        self.addCleanup(frappe.conf.update, {"kalkulisto_office": previous})
        frappe.conf.kalkulisto_office = dict(
            office_id=issuer,
            site_name=frappe.local.site,
            site_role="office",
            pilot_simulator=True,
        )
        client = frappe.get_doc(
            dict(
                doctype="Customer",
                customer_name="Synthetic " + issuer,
                customer_type="Individual",
                customer_group=frappe.db.get_value(
                    "Customer Group", {"is_group": 0}, "name"
                ),
                territory=frappe.db.get_value("Territory", {"is_group": 0}, "name"),
            )
        ).insert()
        for monthly in [False, True]:
            item = next(
                i
                for i in catalog()["services"]
                if (
                    i["frequencyHint"] == "monthly"
                    if monthly
                    else i["code"] == "pf-irpf"
                )
            )
            with patch.object(office_portal, "attest_office_site"):
                doc = request(item, payer)
            doc.cliente = client.name
            if not monthly:
                doc.exercicio = 2026
            doc.save()
            self.assertRaises(frappe.PermissionError, pilot_review, doc.name)
            self.assertRaises(frappe.PermissionError, pilot_store.check_execution, doc)
            base = dict(payer=payer, request=doc.portal_pedido, service=doc.servico)
            if not monthly:
                for c in full()[:3]:
                    pilot_store.record(c | base)
                self.assertRaises(
                    frappe.PermissionError, pilot_store.check_execution, doc
                )
                self.assertFalse(operations(doc.name))
                for c in full()[3:5]:
                    pilot_store.record(c | base)
                action = authorize()
            else:
                action = command(
                    "monthly",
                    coverage="confirmed",
                    contract="signed",
                    approved=True,
                    mandate=True,
                )
            c = action | base | {"actor": frappe.session.user}
            pilot_store.activate(doc, c)
            pilot_store.activate(doc, c)
            self.assertEqual(len(operations(doc.name)), 1)
        practice = pilot_store.load(issuer, True)
        self.assertEqual(len(practice.monthly), 1)
        self.assertEqual(len(practice.lots), 1)
        self.assertEqual(next(iter(practice.lots.values()))["reserved"], 4990)
        self.assertEqual(
            pilot_store.portal_orders(payer, {"other"}, "user", None)["orders"], []
        )


class TestContinuity(TestCase):
    def test_grace_wind_down_and_reactivation(self):
        p = Practice("office")
        for c in full()[:6]:
            p.apply(c)
        p.apply(command("delinquent", deadline_owner="accountant"))
        self.assertEqual(p.lifecycle(100 + 7 * DAY), "suspended")
        self.assertRaises(ValueError, p.apply, quote("B"))
        other = deepcopy(p)
        other.apply(command("reactivate", settled=True) | {"at": 100 + 9 * DAY})
        self.assertEqual(other.lifecycle(100 + 10 * DAY), "active")
        self.assertEqual(
            p.apply(command("close", inventory="snapshot") | {"at": 100 + 37 * DAY}),
            100 + 127 * DAY,
        )
        self.assertRaises(ValueError, p.apply, command("reactivate", settled=True))
        p.apply(
            command("deliver", milestone="first", approved=True)
            | {"at": 100 + 40 * DAY}
        )
        self.assertEqual(p.lots["A"]["consumed"], 2000)
