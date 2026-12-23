"""Narrow, localhost-only professional actions against pre-verified synthetic evidence."""

from uuid import UUID

import frappe

from kalkulisto_br.pilot_store import config, load, record


def context(request, operation):
    conf = config()
    actor = frappe.session.user
    if (
        not conf.get("capacity_worker")
        or actor != conf.get("pilot_accountant")
        or actor
        in ("Administrator", "Guest", conf.get("bridge_user"), conf.get("intake_user"))
        or "Kalkulisto Contador" not in frappe.get_roles()
    ):
        raise frappe.PermissionError
    fact = conf.get("verified", {}).get(request)
    if not fact or not fact["approval"] or not fact["mandate"]:
        raise frappe.PermissionError
    c = {k: fact[k] for k in ("payer", "entity", "version")}
    c.update(
        request=request,
        operation=str(UUID(operation)),
        actor=actor,
        evidence=fact["approval"],
    )
    return fact, c


@frappe.whitelist(methods=["POST"])
def issue(request, operation):
    from kalkulisto_br.office_catalog import published

    fact, c = context(request, operation)
    if fact.get("contract"):
        return record(
            dict(
                c,
                action="monthly_intent",
                contract=fact["contract"],
                professional=c["actor"],
                holder=fact["holder"],
            )
        )
    published(fact["service"])
    return record(
        dict(
            c,
            action="quote",
            professional=c["actor"],
            **{
                k: fact[k]
                for k in (
                    "service",
                    "price",
                    "milestones",
                    "scope",
                    "terms",
                    "beneficiary",
                    "supplier",
                    "crc",
                )
            },
        )
    )


@frappe.whitelist(methods=["POST"])
def verify_pix(request, operation, transfer):
    fact, c = context(request, operation)
    bank = config()["statement"].get(transfer)
    if (
        not bank
        or bank["request"] != request
        or bank["beneficiary"] != fact["beneficiary"]
        or not bank["reference"]
    ):
        raise frappe.PermissionError
    return record(
        dict(
            c,
            action="bank",
            bank_evidence=bank["reference"],
            approved=True,
            transfer=transfer,
            beneficiary=bank["beneficiary"],
            amount=bank["amount"],
        )
    )


@frappe.whitelist(methods=["POST"])
def authorize(request, operation):
    fact, c = context(request, operation)
    return record(
        dict(
            c,
            action="authorize",
            mandate=fact["mandate"],
            approved=True,
            ready=fact["readiness"],
            coverage=fact["approval"],
        )
    )


@frappe.whitelist(methods=["POST"])
def deliver(request, operation, milestone):
    fact, c = context(request, operation)
    c["evidence"] = fact["delivery"][milestone]
    return record(dict(c, action="deliver", milestone=milestone, approved=True))


@frappe.whitelist(methods=["POST"])
def cancel(request, operation):
    fact, c = context(request, operation)
    c["evidence"] = fact["cancellation"]
    return record(dict(c, action="cancel"))


@frappe.whitelist(methods=["POST"])
def reverse(request, operation, milestone):
    fact, c = context(request, operation)
    c["evidence"] = fact["correction"]
    return record(
        dict(
            c,
            action="reverse_delivery",
            original=fact["delivery"][milestone],
            milestone=milestone,
            approved=True,
        )
    )


@frappe.whitelist(methods=["POST"])
def settle(request, operation, reference):
    _fact, c = context(request, operation)
    bank = config()["returns"][reference]
    if bank["request"] != request:
        raise frappe.PermissionError
    return record(
        dict(
            c,
            action="settle_reversal",
            origin=bank["origin"],
            movement=bank["movement"],
            amount=bank["amount"],
            external_event=reference,
            bank_evidence=bank["statement"],
            approved=True,
        )
    )


@frappe.whitelist(methods=["POST"])
def confirm(request, operation, posting):
    _fact, c = context(request, operation)
    entry = config()["adjustments"][posting]
    if entry["request"] != request:
        raise frappe.PermissionError
    return record(
        dict(
            c,
            action="confirm_reversal",
            amount=entry["amount"],
            movement=entry["movement"],
            posting=posting,
            approved=True,
        )
    )


@frappe.whitelist(methods=["POST"])
def review(request, operation):
    import time

    from kalkulisto_br.pilot import review_close

    _fact, c = context(request, operation)
    conf = config()
    return review_close(
        load(conf["office_id"]),
        c["payer"],
        conf["extract"],
        conf["policy"],
        int(time.time()),
    )


@frappe.whitelist(methods=["POST"])
def return_excess(request, operation, reference):
    _fact, c = context(request, operation)
    bank = config()["returns"][reference]
    if bank["request"] != request or bank.get("movement") or not bank["statement"]:
        raise frappe.PermissionError
    return record(
        dict(
            c,
            action="refund",
            origin=bank["origin"],
            amount=bank["amount"],
            external_event=reference,
            evidence=bank["statement"],
            approved=True,
        )
    )
