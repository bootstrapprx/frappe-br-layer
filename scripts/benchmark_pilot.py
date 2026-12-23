"""Measure complete replay while holding the site lock, then roll back synthetic rows."""

import json
import time
from uuid import uuid4

import frappe

from kalkulisto_br.pilot_store import load
from kalkulisto_br.tests.test_pilot import quote

frappe.init(site="g1.localhost", sites_path=".")
if frappe.conf.db_name != "g1test" or not frappe.conf.db_socket.startswith("/tmp/g1."):
    raise RuntimeError("Disposable site required")
frappe.connect()
try:
    issuer = str(uuid4())
    for n in range(1, 201):
        c = quote(str(n)) | {"issuer": issuer}
        frappe.db.sql(
            "INSERT INTO g1_journal(issuer,operation,command_json,result_json) VALUES (%s,%s,%s,%s)",
            (issuer, c["operation"], json.dumps(c), json.dumps("quoted")),
        )
        if n in (10, 50, 100, 200):
            frappe.db.sql("SAVEPOINT measure_replay")
            start = time.perf_counter()
            assert len(load(issuer, True).orders) == n
            frappe.db.sql("ROLLBACK TO SAVEPOINT measure_replay")
            print(n, round((time.perf_counter() - start) * 1000, 2), "ms")
finally:
    frappe.db.rollback()
    frappe.destroy()
