"""Internal synthetic driver. Run in the disposable Bench via rehearse-g1.js only."""

import json
import sys
from pathlib import Path

import frappe

from kalkulisto_br.pilot_store import load, record
from kalkulisto_br.tests.test_pilot import authorize, command, payment, quote


def main():
    site = "g1.localhost"
    cfg = json.loads(Path(site, "site_config.json").read_text())
    if cfg["db_name"] != "g1test" or not cfg["db_socket"].startswith("/tmp/g1."):
        raise RuntimeError("Disposable site required")
    frappe.init(site=site, sites_path=".")
    frappe.connect()
    try:
        for line in sys.stdin:
            data = json.loads(line)
            issuer = data["issuer"]
            frappe.conf.kalkulisto_office = {
                "office_id": issuer,
                "site_name": site,
                "site_role": "office",
                "pilot_simulator": True,
            }
            action = data["action"]
            base = {k: data[k] for k in ("payer", "request", "entity", "operation")}
            if action == "quote":
                c = quote()
            elif action == "bank":
                c = payment(data["amount"], data["transfer"])
            elif action == "authorize":
                c = authorize()
            elif action == "monthly":
                c = command(
                    action,
                    contract="signed",
                    coverage=data["capacity"],
                    mandate=True,
                    approved=True,
                )
            elif action in ("hold", "reserve"):
                c = command(action, capacity=data["capacity"], mandate=True)
            elif action == "deliver":
                c = command(action, milestone="first", approved=True)
            elif action in ("refund", "release_refund"):
                c = command(
                    action,
                    approved=True,
                    origin=data["transfer"],
                    amount=data["amount"],
                )
            elif action in ("accept", "cancel"):
                c = command(action)
            else:
                raise ValueError
            result = record(c | base)
            frappe.db.commit()
            practice = load(issuer)
            response = {
                "result": result,
                "free": practice.free(base["payer"]),
                "monthly": len(practice.monthly),
                "lots": practice.lots,
            }
            if data.get("ledger"):
                response["liability"] = practice.reconcile(
                    base["payer"], data["ledger"], True
                )
            frappe.db.rollback()
            print(json.dumps(response), flush=True)
    finally:
        frappe.destroy()


if __name__ == "__main__":
    main()
