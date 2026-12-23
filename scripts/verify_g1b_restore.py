"""Re-submit stored corrections on an isolated copy. Never contact a peer or a bank."""

import frappe

from kalkulisto_br.pilot import review_close
from kalkulisto_br.pilot_store import config, load, record

frappe.init(site="restored.localhost", sites_path=".")
if frappe.conf.db_name != "g1restore" or not frappe.conf.db_socket.startswith(
    "/tmp/g1."
):
    raise RuntimeError("Wrong restore target")
frappe.connect()
try:
    conf = config()
    issuer = conf["office_id"]
    p = load(issuer, True)
    count = len(p.receipts)
    seen = set()
    for cmd, result in p.receipts.values():
        if cmd["action"] in (
            "reverse_delivery",
            "settle_reversal",
            "confirm_reversal",
            "refund",
        ):
            assert record(cmd) == result
            seen.add(cmd["action"])
    assert len(seen) == 4
    frappe.db.commit()
    restored = load(issuer)
    assert len(restored.receipts) == count
    assert restored.returned == {"p1": 2000, "p2": 1010}
    assert (
        review_close(
            restored,
            conf["extract"]["payer"],
            conf["extract"],
            conf["policy"],
            int(__import__("time").time()),
        )
        == []
    )
    assert not frappe.db.sql(
        "SELECT seq FROM g1_outbox JOIN g1_journal USING(seq) WHERE issuer=%s AND acknowledged IS NULL",
        (issuer,),
    )
    print(
        "PASS restored issuer", issuer, "receipts", count, "returns", restored.returned
    )
finally:
    frappe.destroy()
