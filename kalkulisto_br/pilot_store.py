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
    if lock and not frappe.db.sql("SELECT id FROM g1_mutex WHERE id=1 FOR UPDATE"):
        raise frappe.ValidationError
    practice = Practice(issuer)
    rows = frappe.db.sql(
        "SELECT command_json,result_json FROM g1_journal WHERE issuer=%s ORDER BY seq"
        + (" FOR UPDATE" if lock else ""),
        (issuer,),
    )
    for command, result in rows:
        require(
            practice.apply(json.loads(command), historical=True) == json.loads(result)
        )
    return practice


def record(command):
    issuer = config()["office_id"]
    practice = load(issuer, lock=True)
    key = command["operation"]
    previous = practice.receipts.get(key)
    c = dict(
        command, issuer=issuer, at=previous[0]["at"] if previous else int(time.time())
    )
    if not previous or "semantics" in previous[0]:
        c["semantics"] = 2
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


def portal_orders(payer, entities, actor, command):
    from datetime import datetime, timezone

    issuer = config()["office_id"]
    if command:
        if (
            command.get("schemaVersion") != 1
            or command["payer"] != payer
            or command["entity"] not in entities
            or command["action"] not in ("accept", "refund")
        ):
            raise frappe.PermissionError
        try:
            record(
                {
                    "action": "accept"
                    if command["action"] == "accept"
                    else "request_refund",
                    "request": command["request"],
                    "payer": payer,
                    "entity": command["entity"],
                    "version": command["version"],
                    "operation": command["operation"],
                    "actor": actor,
                    "evidence": command["correlation"],
                }
            )
        except (ValueError, KeyError):
            raise frappe.ValidationError("Proposta indisponível.")
    practice = load(issuer, lock=bool(command))
    orders = []
    for key, o in practice.orders.items():
        if o["payer"] != payer or o["entity"] not in entities:
            continue
        free = practice.free(payer)
        pending = sum(practice.transfers[t]["return_due"] for t in o["origins"])
        shortfall = 0
        if o["status"] in ("quoted", "pending"):
            shortfall = max(0, o["price"] - free - pending)
        orders.append(
            {
                **{
                    k: o[k]
                    for k in (
                        "payer",
                        "entity",
                        "request",
                        "version",
                        "scope",
                        "terms",
                        "supplier",
                        "beneficiary",
                        "professional",
                        "crc",
                        "price",
                        "status",
                    )
                },
                "expires": datetime.fromtimestamp(o["expires"], timezone.utc)
                .isoformat()
                .replace("+00:00", "Z"),
                "available": free,
                "reserved": sum(o["allocations"].values()),
                "shortfall": shortfall,
                "refundDue": pending,
                "refundRequested": bool(o.get("refund_requested")),
                "refundable": practice.lots.get(key, {}).get("available", 0),
                "milestones": [
                    {"label": k, "amount": v, "delivered": k in o["delivered"]}
                    for k, v in o["milestones"].items()
                ],
            }
        )
    return {"schemaVersion": 1, "orders": orders}


def check_execution(doc):
    conf = frappe.conf.get("kalkulisto_office") or {}
    if not conf.get("pilot_simulator"):
        return
    issuer = config()["office_id"]
    practice = load(issuer, lock=True)
    if doc.periodicidade == "Mensal":
        if any(
            m["request"] == doc.portal_pedido
            and m["payer"] == doc.portal_conta
            and m.get("service") == doc.servico
            and m.get("contract")
            for m in practice.monthly.values()
        ):
            return
        raise frappe.PermissionError("Cobertura mensal ausente.")
    order = practice.orders.get(doc.portal_pedido)
    if not (
        order
        and order["payer"] == doc.portal_conta
        and order["service"] == doc.servico
        and order["status"] == "authorized"
        and order.get("authorization")
    ):
        raise frappe.PermissionError("Execução sem autorização comercial.")


def activate(doc, command):
    """Internal professional action. Workflow creation and receipt share the request transaction."""
    from kalkulisto_br.office_lifecycle import INTERNAL_CHANGE

    require(command["action"] in ("authorize", "monthly"))
    require(
        command["request"] == doc.portal_pedido and command["payer"] == doc.portal_conta
    )
    require(command["actor"] == frappe.session.user)
    doc.check_permission("write")
    result = record(command)
    if doc.etapa == "Em execução":
        return result
    require(doc.etapa in ("Recebida", "Em negociação"))
    doc.flags.from_office_bridge = INTERNAL_CHANGE
    doc.aceite = f"Simulação · {command['request']} · v{command['version']}"
    doc.etapa = "Contratada"
    doc.save()
    doc.etapa = "Em execução"
    doc.save()
    return result
