"""One site-local outbox. Only the dedicated worker owns transaction boundaries."""

import json
from datetime import datetime, timezone
from uuid import uuid4

import frappe

from kalkulisto_br.pilot import require
from kalkulisto_br.pilot_store import config, record


def enqueue(practice, c, result):
    conf = config()
    if not conf.get("capacity_worker"):
        return
    action = c["action"]
    if action in ("accept", "monthly_intent"):
        stage = "hold"
        evidence = c.get("holder", c["actor"])
    elif action == "monthly_held" or (action == "hold" and result == 0):
        stage = "confirm"
        evidence = c["capacity"]
    elif action == "bank" and result == "complete":
        order = practice.orders[c["request"]]
        total = sum(practice.transfers[t]["amount"] for t in order["origins"])
        if total - c["amount"] >= order["due"]:
            return
        stage = "confirm"
        evidence = order["hold_operation"]
    else:
        return
    notice = {k: c[k] for k in ("request", "entity", "payer", "version", "operation")}
    notice.update(schemaVersion=1, site=conf["site_id"], stage=stage, evidence=evidence)
    frappe.db.sql(
        "INSERT INTO g1_outbox(seq,request_id,notice) VALUES(LAST_INSERT_ID(),%s,%s)",
        (c["request"], json.dumps(notice)),
    )


def claim():
    issuer = config()["office_id"]
    frappe.db.sql("""UPDATE g1_outbox SET quarantined=UTC_TIMESTAMP(6)
        WHERE notice IS NOT NULL AND attempts>=5 AND acknowledged IS NULL AND quarantined IS NULL
        AND lease_until<=UTC_TIMESTAMP(6)""")
    rows = frappe.db.sql(
        """SELECT b.seq,b.notice FROM g1_outbox b JOIN g1_journal j ON j.seq=b.seq
        WHERE j.issuer=%s AND b.notice IS NOT NULL AND b.acknowledged IS NULL AND b.quarantined IS NULL
        AND b.attempts<5 AND (b.lease_until IS NULL OR b.lease_until<=UTC_TIMESTAMP(6))
        AND NOT EXISTS(SELECT 1 FROM g1_outbox earlier WHERE earlier.request_id=b.request_id
          AND earlier.seq<b.seq AND earlier.acknowledged IS NULL)
        ORDER BY b.seq LIMIT 1 FOR UPDATE SKIP LOCKED""",
        (issuer,),
    )
    if not rows:
        return None
    seq, notice = rows[0]
    lease = str(uuid4())
    frappe.db.sql(
        """UPDATE g1_outbox SET attempts=attempts+1,lease=%s,
        lease_until=UTC_TIMESTAMP(6)+INTERVAL 15 SECOND WHERE seq=%s""",
        (lease, seq),
    )
    return seq, lease, json.loads(notice)


def acknowledge(job, receipt):
    seq, lease, notice = job
    require(all(notice[k] == receipt.get(k) for k in ("operation", "request", "stage")))
    require(receipt.get("active") is True)
    rows = frappe.db.sql(
        """SELECT j.command_json FROM g1_outbox b JOIN g1_journal j USING(seq)
        WHERE b.seq=%s AND b.lease=%s AND b.lease_until>UTC_TIMESTAMP(6)
        AND b.acknowledged IS NULL AND j.issuer=%s FOR UPDATE""",
        (seq, lease, config()["office_id"]),
    )
    require(rows)
    original = json.loads(rows[0][0])
    c = {k: notice[k] for k in ("request", "payer", "entity", "version")}
    c.update(
        operation=str(uuid4()),
        capacity=notice["operation"],
        actor="capacity-worker",
        evidence=notice["operation"],
    )
    if notice["stage"] == "hold":
        expires = datetime.fromisoformat(receipt["expires"])
        require(expires > datetime.now(timezone.utc))
        c.update(action="hold", central_expiry=int(expires.timestamp()))
        if original["action"] == "monthly_intent":
            c.update(
                action="monthly_held",
                contract=original["contract"],
                professional=original["professional"],
            )
    elif original["action"] == "monthly_held":
        c.update(
            action="monthly",
            contract=original["contract"],
            approved=original["professional"],
            coverage=notice["operation"],
            mandate=notice["operation"],
        )
    else:
        c.update(action="reserve", mandate=notice["operation"], revalidated=True)
    record(c)
    frappe.db.sql(
        "UPDATE g1_outbox SET acknowledged=UTC_TIMESTAMP(6) WHERE seq=%s", (seq,)
    )


def dispatch(send):
    """Claim and commit before HTTP. A crash leaves a lease for the next process."""
    try:
        job = claim()
        frappe.db.commit()
        if not job:
            return False
        result = send(job[2])
        acknowledge(job, result)
        frappe.db.commit()
        return True
    except Exception:
        frappe.db.rollback()
        raise


def redrive(seq, reason):
    conf = config()
    require(
        frappe.session.user == conf.get("pilot_accountant")
        and "Kalkulisto Contador" in frappe.get_roles()
    )
    require(reason.strip())
    require(
        frappe.db.sql(
            """SELECT b.seq FROM g1_outbox b JOIN g1_journal j USING(seq)
        WHERE b.seq=%s AND b.quarantined IS NOT NULL AND b.acknowledged IS NULL AND j.issuer=%s FOR UPDATE""",
            (seq, conf["office_id"]),
        )
    )
    frappe.db.sql(
        "INSERT INTO g1_redrive(seq,actor,reason,recorded) VALUES(%s,%s,%s,UTC_TIMESTAMP(6))",
        (seq, frappe.session.user, reason),
    )
    frappe.db.sql(
        "UPDATE g1_outbox SET attempts=0,lease=NULL,lease_until=NULL,quarantined=NULL WHERE seq=%s",
        (seq,),
    )
