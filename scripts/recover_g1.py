"""Site journal concurrency and backup rehearsal. Only for the named disposable sites."""

import sys
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from threading import Barrier
from uuid import uuid4

import frappe

from kalkulisto_br.pilot_store import load, record
from kalkulisto_br.tests.test_pilot import command, full, quote


@contextmanager
def session(site, issuer):
    frappe.init(site=site, sites_path=".")
    try:
        if frappe.conf.db_name not in (
            "g1test",
            "g1restore",
        ) or not frappe.conf.db_socket.startswith("/tmp/g1."):
            raise RuntimeError("Disposable site required")
        frappe.connect()
        frappe.conf.kalkulisto_office = {
            "office_id": issuer,
            "site_name": site,
            "site_role": "office",
            "pilot_simulator": True,
        }
        yield
    finally:
        frappe.destroy()


def contested():
    issuer = str(uuid4())
    with session("g1.localhost", issuer):
        for c in full()[:5]:
            record(c)
        record(command("cancel"))
        for key in ("B", "C"):
            record(quote(key, price=4000))
            record(command("accept", key))
            assert record(command("hold", key, capacity="hold")) == 0
        frappe.db.commit()
    barrier = Barrier(2)

    def claim(key):
        with session("g1.localhost", issuer):
            barrier.wait(timeout=15)
            try:
                record(command("reserve", key, capacity="confirmed", mandate=True))
                frappe.db.commit()
                return "reserved"
            except ValueError:
                frappe.db.rollback()
                return "rejected"

    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(claim, ("B", "C"))) == ["rejected", "reserved"]
    with session("g1.localhost", issuer):
        practice = load(issuer)
        assert practice.free("payer") == 990
        assert practice.lots["A"]["reserved"] == 4000
        print(issuer, practice.lots["A"])


def replay(site):
    issuer = "probe"
    with session(site, issuer):
        if site == "g1.localhost" and not load(issuer).orders:
            for c in full():
                record(c)
        event = command("dispute", case="MED", amount=4990, assessment="performed") | {
            "operation": "dispute-1"
        }
        record(event)
        record(event)
        frappe.db.commit()
        lot = load(issuer).lots["A"]
        print(site, lot)
        assert lot["receivable"] == 4990
        if site == "restored.localhost":
            for _ in range(2):
                record(command("won", case="MED") | {"operation": "won"})
            frappe.db.commit()
            lot = load(issuer).lots["A"]
            print(site, lot)
            assert lot["receivable"] == lot["available"] == 0


if __name__ == "__main__":
    if sys.argv[1] == "race":
        contested()
    elif sys.argv[1] in ("g1.localhost", "restored.localhost"):
        replay(sys.argv[1])
    else:
        raise ValueError
