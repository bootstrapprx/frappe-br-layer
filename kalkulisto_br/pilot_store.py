"""Single-site pilot repository. The enclosing Frappe request owns commit/rollback."""

import json
import time

import frappe

from kalkulisto_br.pilot import Practice, require


def config():
    conf = frappe.conf.get("kalkulisto_office") or {}
    if not (
        conf.get("pilot_simulator") is True
        and conf.get("office_id")
        and conf.get("site_name") == frappe.local.site
        and conf.get("site_role") == "office"
        and frappe.conf.get("allow_tests")
        and frappe.local.site.endswith(".localhost")
    ):
        raise frappe.PermissionError
    return conf


def load(issuer, lock=False):
    if lock:
        if not frappe.db.sql("SELECT id FROM g1_mutex WHERE id=1 FOR UPDATE"):
            raise frappe.ValidationError
    practice = Practice(issuer)
    rows = frappe.db.sql(
        "SELECT command_json,result_json FROM g1_journal WHERE issuer=%s ORDER BY seq"
        + (" FOR UPDATE" if lock else ""),
        (issuer,),
    )
    for command, result in rows:
        require(practice.apply(json.loads(command)) == json.loads(result))
    return practice


def record(command):
    issuer = config()["office_id"]
    practice = load(issuer, lock=True)
    key = command["operation"]
    previous = practice.receipts.get(key)
    c = dict(
        command, issuer=issuer, at=previous[0]["at"] if previous else int(time.time())
    )
    result = practice.apply(c)
    if not previous:
        frappe.db.sql(
            """INSERT INTO g1_journal(issuer,operation,command_json,result_json)
                     VALUES(%s,%s,%s,%s)""",
            (issuer, key, json.dumps(c), json.dumps(result)),
        )
        frappe.db.sql("INSERT INTO g1_outbox(seq) VALUES(LAST_INSERT_ID())")
    return result


def dispatch(send):
    """One bounded pass. Caller commits attempts even when the peer is unavailable."""
    issuer = config()["office_id"]
    rows = frappe.db.sql(
        """SELECT seq,command_json FROM g1_outbox JOIN g1_journal USING(seq)
        WHERE issuer=%s AND acknowledged IS NULL AND attempts<5
        ORDER BY seq LIMIT 20 FOR UPDATE SKIP LOCKED""",
        (issuer,),
    )
    for seq, data in rows:
        command = json.loads(data)
        frappe.db.sql("UPDATE g1_outbox SET attempts=attempts+1 WHERE seq=%s", (seq,))
        try:
            receipt = send(command)
        except (TimeoutError, ConnectionError):
            continue
        if receipt == (issuer, command["operation"]):
            frappe.db.sql(
                "UPDATE g1_outbox SET acknowledged=UTC_TIMESTAMP(6) WHERE seq=%s",
                (seq,),
            )
