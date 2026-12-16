"""Server-to-server financial endpoints (Sales Invoice & Payment Entry) for a single Company on this Frappe site."""

from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
import hashlib
import json
import re

import frappe
from frappe.utils import getdate, today
from werkzeug.exceptions import Conflict
from werkzeug.wrappers import Response

PAYMENT_RECORD = "Kalkulisto Portal Payment"
CURRENCY = "BRL"
MAX_TOTAL = 2_000_000_000
MAX_INVOICES = 200
MONTH_NAMES_PT = (
    "Jan",
    "Fev",
    "Mar",
    "Abr",
    "Mai",
    "Jun",
    "Jul",
    "Ago",
    "Set",
    "Out",
    "Nov",
    "Dez",
)
VALID_STATUS_FILTERS = frozenset(
    {"issued", "partially_paid", "paid", "overdue", "cancelled"}
)


class BadRequest(frappe.ValidationError):
    http_status_code = 400


class Unavailable(frappe.ValidationError):
    http_status_code = 503


def _conflict(code):
    return Conflict(
        response=Response(
            json.dumps({"message": {"code": code}}),
            status=409,
            mimetype="application/json",
        )
    )


def _identifier(value, maximum=140):
    return (
        isinstance(value, str)
        and 0 < len(value) <= maximum
        and value.strip() == value
        and all(character.isprintable() for character in value)
    )


def _iso_date(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return None
    try:
        date.fromisoformat(value)
    except ValueError:
        return None
    return value


def _minor(amount, *, allow_zero=False):
    if amount is None or isinstance(amount, bool):
        return None
    try:
        cents = Decimal(str(amount)) * 100
    except (InvalidOperation, ValueError):
        return None
    minimum = 0 if allow_zero else 1
    if (
        cents.is_finite()
        and minimum <= cents <= MAX_TOTAL
        and cents == cents.to_integral_value()
    ):
        return int(cents)
    return None


def _digest(value):
    return hashlib.sha256(
        json.dumps(value, ensure_ascii=True, separators=(",", ":")).encode()
    ).hexdigest()


def _synced_at():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _meta(settings):
    return {
        "source": "erpnext",
        "siteId": settings.site_id,
        "companyRef": settings.company,
        "syncedAt": _synced_at(),
    }


def _attest(site_id, company_ref, actor_id, *, for_update=False):
    frappe.flags.disable_traceback = True
    settings = frappe._dict(frappe.conf.get("kalkulisto_finance") or {})
    if (
        not settings.user
        or frappe.session.user in ("Guest", "Administrator")
        or frappe.session.user != settings.user
    ):
        raise frappe.PermissionError("Conta de integração financeira inválida.")
    if not all(_identifier(value) for value in (site_id, company_ref, actor_id)):
        raise BadRequest("Identificação financeira inválida.")
    if (
        settings.site_name != frappe.local.site
        or settings.site_id != site_id
        or settings.company != company_ref
        or frappe.db.get_value("Company", company_ref, "name", for_update=for_update)
        != company_ref
    ):
        raise frappe.PermissionError("Site ou empresa financeiros inválidos.")
    if frappe.db.get_value("Company", company_ref, "default_currency") != CURRENCY:
        raise Unavailable("A moeda padrão da empresa no ERPNext deve ser BRL.")
    return settings


def _allowed_payment_modes(settings):
    configured = settings.get("allowed_payment_modes")
    if not isinstance(configured, (list, tuple)) or not configured:
        raise Unavailable("Meios de pagamento financeiros não configurados no site.")

    resolved = {}
    for raw_mode in configured:
        if not _identifier(raw_mode, 140):
            continue
        mop = frappe.db.get_value(
            "Mode of Payment",
            {"name": raw_mode, "enabled": 1},
            ["name", "type"],
            as_dict=True,
        )
        if not mop or mop.type not in ("Cash", "Bank"):
            continue
        account = frappe.db.get_value(
            "Mode of Payment Account",
            {"parent": mop.name, "company": settings.company},
            "default_account",
        )
        if not account or not frappe.db.exists(
            "Account",
            {
                "name": account,
                "company": settings.company,
                "account_currency": CURRENCY,
                "account_type": mop.type,
                "is_group": 0,
                "disabled": 0,
            },
        ):
            continue
        resolved[mop.name] = {
            "mode": mop.name,
            "type": mop.type,
            "account": account,
        }

    if not resolved:
        raise Unavailable(
            "Nenhum meio de pagamento válido com conta em BRL está configurado para esta empresa."
        )
    return resolved


def _derive_status(docstatus, total_minor, outstanding_minor, due_date, current_date):
    if docstatus == 2:
        return "cancelled"
    if outstanding_minor == 0:
        return "paid"
    if 0 < outstanding_minor < total_minor:
        return "partially_paid"
    if due_date < current_date:
        return "overdue"
    return "issued"


def _load_invoice_items(invoice_names):
    if not invoice_names:
        return {}
    rows = frappe.get_all(
        "Sales Invoice Item",
        filters={"parent": ["in", invoice_names]},
        fields=[
            "parent",
            "item_code",
            "item_name",
            "description",
            "qty",
            "rate",
            "amount",
            "idx",
        ],
        order_by="idx asc",
    )
    grouped = {}
    for row in rows:
        qty = max(1, int(round(float(row.qty or 1))))
        rate_minor = _minor(row.rate, allow_zero=True)
        if rate_minor is None:
            amount_minor = _minor(row.amount, allow_zero=True) or 0
            rate_minor = round(amount_minor / qty)
        label = (
            row.item_name or row.description or row.item_code or "Item faturado"
        ).strip()
        grouped.setdefault(row.parent, []).append(
            {
                "description": label[:160],
                "quantity": qty,
                "unitPriceMinor": rate_minor,
            }
        )
    return grouped


def _load_invoice_payments(settings, invoice_names):
    if not invoice_names:
        return {}
    refs = frappe.get_all(
        "Payment Entry Reference",
        filters={
            "reference_doctype": "Sales Invoice",
            "reference_name": ["in", invoice_names],
        },
        fields=["parent", "reference_name", "allocated_amount"],
        order_by="creation asc",
    )
    if not refs:
        return {}

    pe_names = list(dict.fromkeys(r.parent for r in refs if r.parent))
    if not pe_names:
        return {}

    entries = frappe.get_all(
        "Payment Entry",
        filters={
            "name": ["in", pe_names],
            "company": settings.company,
            "docstatus": ["in", [1, 2]],
        },
        fields=[
            "name",
            "posting_date",
            "mode_of_payment",
            "docstatus",
            "reference_no",
            "kalkulisto_portal_actor_id",
            "kalkulisto_portal_actor_name",
        ],
    )
    entry_map = {entry.name: entry for entry in entries}

    grouped = {}
    for ref in refs:
        entry = entry_map.get(ref.parent)
        if not entry:
            continue
        allocated_minor = _minor(ref.allocated_amount, allow_zero=True)
        if allocated_minor is None:
            continue
        grouped.setdefault(ref.reference_name, []).append(
            {
                "paymentEntryRef": entry.name,
                "postingDate": str(entry.posting_date)[:10],
                "paymentMode": entry.mode_of_payment or "",
                "allocatedMinor": allocated_minor,
                "status": "submitted" if entry.docstatus == 1 else "cancelled",
                "referenceNo": entry.reference_no or "",
                "portalActorId": getattr(entry, "kalkulisto_portal_actor_id", None) or None,
                "portalActorName": getattr(entry, "kalkulisto_portal_actor_name", None)
                or None,
            }
        )
    return grouped


def _serialize_invoice(inv, items_by_inv, payments_by_inv, current_date):
    total_minor = _minor(inv.grand_total, allow_zero=True)
    if total_minor is None:
        raise Unavailable("Valor total inválido em fatura do ERPNext.")

    if inv.docstatus == 2:
        outstanding_minor = 0
        paid_minor = 0
    else:
        outstanding_minor = _minor(inv.outstanding_amount, allow_zero=True)
        if outstanding_minor is None:
            raise Unavailable("Saldo em aberto inválido em fatura do ERPNext.")
        paid_minor = max(0, total_minor - outstanding_minor)

    issue_date = str(inv.posting_date)[:10]
    due_date = str(inv.due_date or inv.posting_date)[:10]
    return {
        "id": inv.name,
        "number": inv.name,
        "customerId": inv.customer,
        "customerName": inv.customer_name or inv.customer,
        "issueDate": issue_date,
        "dueDate": due_date,
        "status": _derive_status(
            inv.docstatus, total_minor, outstanding_minor, due_date, current_date
        ),
        "erpStatus": inv.status or "",
        "notes": (inv.remarks or "")[:400],
        "lines": items_by_inv.get(inv.name, []),
        "totalMinor": total_minor,
        "paidMinor": paid_minor,
        "outstandingMinor": outstanding_minor,
        "currency": CURRENCY,
        "isPos": bool(inv.is_pos),
        "payments": payments_by_inv.get(inv.name, []),
    }


def _fetch_invoices(settings, *, limit=MAX_INVOICES):
    return frappe.get_all(
        "Sales Invoice",
        filters={
            "company": settings.company,
            "docstatus": ["in", [1, 2]],
            "is_return": 0,
            "currency": CURRENCY,
        },
        fields=[
            "name",
            "customer",
            "customer_name",
            "posting_date",
            "due_date",
            "grand_total",
            "outstanding_amount",
            "docstatus",
            "status",
            "remarks",
            "is_pos",
        ],
        order_by="posting_date desc, creation desc",
        page_length=limit,
    )


def _get_serialized_invoice(settings, invoice_ref, current_date):
    inv = frappe.db.get_value(
        "Sales Invoice",
        {
            "name": invoice_ref,
            "company": settings.company,
            "docstatus": ["in", [1, 2]],
            "is_return": 0,
            "currency": CURRENCY,
        },
        [
            "name",
            "customer",
            "customer_name",
            "posting_date",
            "due_date",
            "grand_total",
            "outstanding_amount",
            "docstatus",
            "status",
            "remarks",
            "is_pos",
        ],
        as_dict=True,
    )
    if not inv:
        raise frappe.DoesNotExistError("Fatura não encontrada para esta empresa.")
    items_by_inv = _load_invoice_items([inv.name])
    payments_by_inv = _load_invoice_payments(settings, [inv.name])
    return _serialize_invoice(inv, items_by_inv, payments_by_inv, current_date)


def _recent_month_keys(current_date, count=6):
    year = current_date.year
    month = current_date.month
    keys = []
    for _ in range(count):
        keys.append((year, month))
        month -= 1
        if month == 0:
            month = 12
            year -= 1
    keys.reverse()
    return keys


@frappe.whitelist(methods=["POST"])
def list_invoices(siteId, companyRef, actorId, status=None, query="", limit=100):
    settings = _attest(siteId, companyRef, actorId)
    if query is None:
        query = ""
    if not isinstance(query, str) or len(query) > 120:
        raise BadRequest("Filtro de busca inválido.")
    if status is not None and status != "":
        if not isinstance(status, str) or status not in VALID_STATUS_FILTERS:
            raise BadRequest("Filtro de situação inválido.")
    if type(limit) is not int or not 1 <= limit <= MAX_INVOICES:
        raise BadRequest("Limite de faturas inválido.")

    modes = _allowed_payment_modes(settings)
    current_date = str(today())[:10]
    raw_invoices = _fetch_invoices(settings, limit=MAX_INVOICES)
    names = [inv.name for inv in raw_invoices]
    items_by_inv = _load_invoice_items(names)
    payments_by_inv = _load_invoice_payments(settings, names)
    serialized = [
        _serialize_invoice(inv, items_by_inv, payments_by_inv, current_date)
        for inv in raw_invoices
    ]

    summary = {
        "totalBilledMinor": 0,
        "totalReceivedMinor": 0,
        "totalOutstandingMinor": 0,
        "openInvoices": 0,
        "overdueInvoices": 0,
        "paidInvoices": 0,
        "partiallyPaidInvoices": 0,
    }
    for item in serialized:
        if item["status"] == "cancelled":
            continue
        summary["totalBilledMinor"] += item["totalMinor"]
        summary["totalReceivedMinor"] += item["paidMinor"]
        summary["totalOutstandingMinor"] += item["outstandingMinor"]
        if item["status"] == "paid":
            summary["paidInvoices"] += 1
        else:
            summary["openInvoices"] += 1
            if item["status"] == "overdue":
                summary["overdueInvoices"] += 1
            elif item["status"] == "partially_paid":
                summary["partiallyPaidInvoices"] += 1

    needle = query.strip().lower()
    filtered = []
    for item in serialized:
        if status and item["status"] != status:
            continue
        if needle and needle not in item["number"].lower() and needle not in item[
            "customerName"
        ].lower():
            continue
        filtered.append(item)

    return {
        "items": filtered[:limit],
        "paymentModes": sorted(modes.keys()),
        "summary": summary,
        "meta": _meta(settings),
    }


@frappe.whitelist(methods=["POST"])
def get_invoice(siteId, companyRef, actorId, invoiceRef):
    settings = _attest(siteId, companyRef, actorId)
    if not _identifier(invoiceRef, 140):
        raise BadRequest("Referência da fatura inválida.")
    modes = _allowed_payment_modes(settings)
    current_date = str(today())[:10]
    invoice = _get_serialized_invoice(settings, invoice_ref=invoiceRef, current_date=current_date)
    return {
        "invoice": invoice,
        "paymentModes": sorted(modes.keys()),
        "meta": _meta(settings),
    }


@frappe.whitelist(methods=["POST"])
def receivables_summary(siteId, companyRef, actorId):
    settings = _attest(siteId, companyRef, actorId)
    modes = _allowed_payment_modes(settings)
    current_iso = str(today())[:10]
    current_date = getdate(current_iso)

    invoices = frappe.get_all(
        "Sales Invoice",
        filters={
            "company": settings.company,
            "docstatus": 1,
            "is_return": 0,
            "currency": CURRENCY,
        },
        fields=[
            "name",
            "customer",
            "customer_name",
            "posting_date",
            "due_date",
            "grand_total",
            "outstanding_amount",
            "docstatus",
        ],
        order_by="posting_date desc, creation desc",
        page_length=MAX_INVOICES,
    )

    payments = frappe.get_all(
        "Payment Entry",
        filters={
            "company": settings.company,
            "docstatus": 1,
            "payment_type": "Receive",
            "paid_to_account_currency": CURRENCY,
        },
        fields=[
            "name",
            "party",
            "party_name",
            "posting_date",
            "mode_of_payment",
            "received_amount",
            "paid_amount",
        ],
        order_by="posting_date desc, creation desc",
        page_length=50,
    )

    total_billed = 0
    total_received = 0
    total_outstanding = 0
    open_invoices = 0
    overdue_invoices = 0
    paid_invoices = 0
    partially_paid_invoices = 0

    month_keys = _recent_month_keys(current_date, 6)
    monthly_map = {
        key: {"revenueMinor": 0, "expensesMinor": 0, "receivablesMinor": 0}
        for key in month_keys
    }
    customer_map = {}

    for inv in invoices:
        total_minor = _minor(inv.grand_total, allow_zero=True)
        outstanding_minor = _minor(inv.outstanding_amount, allow_zero=True)
        if total_minor is None or outstanding_minor is None:
            raise Unavailable("Valores inválidos em faturas no ERPNext.")
        paid_minor = max(0, total_minor - outstanding_minor)
        due_iso = str(inv.due_date or inv.posting_date)[:10]
        status = _derive_status(
            inv.docstatus, total_minor, outstanding_minor, due_iso, current_iso
        )

        total_billed += total_minor
        total_received += paid_minor
        total_outstanding += outstanding_minor

        if status == "paid":
            paid_invoices += 1
        else:
            open_invoices += 1
            if status == "overdue":
                overdue_invoices += 1
            elif status == "partially_paid":
                partially_paid_invoices += 1

        inv_date = getdate(str(inv.posting_date)[:10])
        ym = (inv_date.year, inv_date.month)
        if ym in monthly_map:
            monthly_map[ym]["revenueMinor"] += total_minor
            monthly_map[ym]["receivablesMinor"] += outstanding_minor

        cust_key = inv.customer
        bucket = customer_map.setdefault(
            cust_key,
            {
                "customerId": inv.customer,
                "customerName": inv.customer_name or inv.customer,
                "billedMinor": 0,
                "paidMinor": 0,
                "outstandingMinor": 0,
                "openInvoices": 0,
            },
        )
        bucket["billedMinor"] += total_minor
        bucket["paidMinor"] += paid_minor
        bucket["outstandingMinor"] += outstanding_minor
        if outstanding_minor > 0:
            bucket["openInvoices"] += 1

    collection_rate = (
        round((total_received / total_billed) * 1000) / 10 if total_billed > 0 else 0
    )

    monthly_series = [
        {
            "month": f"{MONTH_NAMES_PT[month - 1]}/{str(year)[2:]}",
            **monthly_map[(year, month)],
        }
        for year, month in month_keys
    ]

    customer_balances = sorted(
        customer_map.values(),
        key=lambda row: (-row["outstandingMinor"], -row["billedMinor"], row["customerName"]),
    )

    recent_receipts = []
    for pe in payments[:10]:
        amount_minor = _minor(
            pe.received_amount if pe.received_amount is not None else pe.paid_amount,
            allow_zero=True,
        )
        if amount_minor is None:
            continue
        party_label = (pe.party_name or pe.party or "").strip()
        description = (
            f"Recebimento {pe.name} · {party_label}"
            if party_label
            else f"Recebimento {pe.name}"
        )
        recent_receipts.append(
            {
                "id": pe.name,
                "description": description,
                "category": pe.mode_of_payment or "Recebimento",
                "amountMinor": amount_minor,
                "occurredAt": str(pe.posting_date)[:10],
                "kind": "income",
            }
        )

    return {
        "kpis": {
            "revenueMinor": total_billed,
            "receivedMinor": total_received,
            "expensesMinor": 0,
            "receivablesMinor": total_outstanding,
            "netResultMinor": total_received,
            "activeCustomers": len(customer_balances),
            "openInvoices": open_invoices,
            "overdueInvoices": overdue_invoices,
            "paidInvoices": paid_invoices,
            "partiallyPaidInvoices": partially_paid_invoices,
            "collectionRatePercent": collection_rate,
        },
        "monthlySeries": monthly_series,
        "customerBalances": customer_balances,
        "recentReceipts": recent_receipts,
        "paymentModes": sorted(modes.keys()),
        "meta": _meta(settings),
    }


@frappe.whitelist(methods=["POST"])
def record_payment(
    siteId,
    companyRef,
    actorId,
    actorName="",
    invoiceRef="",
    idempotencyKey="",
    amountMinor=0,
    paymentDate="",
    paymentMode="",
    referenceNo="",
):
    from erpnext.accounts.doctype.payment_entry.payment_entry import get_payment_entry

    settings = _attest(siteId, companyRef, actorId, for_update=True)
    if not _identifier(invoiceRef, 140):
        raise BadRequest("Referência da fatura inválida.")
    if not _identifier(idempotencyKey, 128):
        raise BadRequest("Chave de idempotência inválida.")
    if type(amountMinor) is not int or not 0 < amountMinor <= MAX_TOTAL:
        raise BadRequest("Valor do recebimento inválido.")
    parsed_date = _iso_date(paymentDate)
    if not parsed_date:
        raise BadRequest("Data do recebimento inválida.")
    current_iso = str(today())[:10]
    if getdate(parsed_date) > getdate(current_iso):
        raise BadRequest("A data do recebimento não pode ser futura.")
    if not _identifier(paymentMode, 140):
        raise BadRequest("Meio de pagamento inválido.")
    if referenceNo is None:
        referenceNo = ""
    if (
        not isinstance(referenceNo, str)
        or len(referenceNo.strip()) > 64
        or not all(character.isprintable() for character in referenceNo)
    ):
        raise BadRequest("Referência do comprovante inválida.")
    if actorName is None:
        actorName = ""
    if not isinstance(actorName, str):
        raise BadRequest("Nome do autor inválido.")

    modes = _allowed_payment_modes(settings)
    if paymentMode not in modes:
        raise BadRequest("Meio de pagamento não habilitado para esta empresa.")
    mode_info = modes[paymentMode]

    clean_reference = referenceNo.strip()
    clean_actor_name = actorName.strip()[:140]
    fingerprint = _digest(
        [invoiceRef, amountMinor, parsed_date, mode_info["mode"], clean_reference]
    )
    record_id = _digest(
        [settings.site_id, settings.company, invoiceRef, idempotencyKey]
    )

    existing = frappe.db.get_value(
        PAYMENT_RECORD,
        record_id,
        [
            "name",
            "request_hash",
            "invoice_ref",
            "payment_entry_ref",
            "amount_minor",
            "payment_date",
            "payment_mode",
            "status",
        ],
        as_dict=True,
        for_update=True,
    )
    if existing:
        if existing.request_hash != fingerprint:
            raise _conflict("IDEMPOTENCY_CONFLICT")
        pe_docstatus = frappe.db.get_value(
            "Payment Entry", existing.payment_entry_ref, "docstatus"
        )
        effective_status = (
            "cancelled" if pe_docstatus == 2 else (existing.status or "submitted")
        )
        invoice_snapshot = _get_serialized_invoice(
            settings, existing.invoice_ref, current_iso
        )
        return {
            "paymentEntryRef": existing.payment_entry_ref,
            "status": effective_status,
            "amountMinor": existing.amount_minor,
            "paymentDate": str(existing.payment_date)[:10],
            "paymentMode": existing.payment_mode,
            "replayed": True,
            "invoice": invoice_snapshot,
            "meta": _meta(settings),
        }

    invoice = frappe.db.get_value(
        "Sales Invoice",
        {"name": invoiceRef, "company": settings.company},
        [
            "name",
            "company",
            "docstatus",
            "currency",
            "is_return",
            "posting_date",
            "outstanding_amount",
        ],
        as_dict=True,
        for_update=True,
    )
    if not invoice or invoice.company != settings.company:
        raise frappe.DoesNotExistError("Fatura não encontrada para esta empresa.")
    if invoice.docstatus != 1 or invoice.currency != CURRENCY or invoice.is_return:
        raise _conflict("INVOICE_NOT_PAYABLE")

    outstanding_minor = _minor(invoice.outstanding_amount, allow_zero=True)
    if outstanding_minor is None:
        raise Unavailable("Saldo em aberto inválido na fatura do ERPNext.")
    if outstanding_minor <= 0:
        raise _conflict("INVOICE_ALREADY_PAID")
    if amountMinor > outstanding_minor:
        raise _conflict("AMOUNT_EXCEEDS_OUTSTANDING")
    if getdate(parsed_date) < getdate(str(invoice.posting_date)[:10]):
        raise BadRequest("A data do recebimento é anterior à emissão da fatura.")

    amount_decimal = Decimal(amountMinor) / 100
    amount_float = float(amount_decimal)

    pe = get_payment_entry(
        "Sales Invoice",
        invoice.name,
        party_amount=amount_float,
        bank_account=mode_info["account"],
    )
    pe.company = settings.company
    pe.posting_date = parsed_date
    pe.mode_of_payment = mode_info["mode"]
    pe.paid_to = mode_info["account"]
    pe.paid_amount = amount_float
    pe.received_amount = amount_float
    pe.reference_no = clean_reference or f"KLK-{record_id[:16]}"
    pe.reference_date = parsed_date
    pe.remarks = (
        f"Recebimento via Kalkulisto | Autor: {clean_actor_name or actorId} ({actorId}) | "
        f"Site: {settings.site_id} | Empresa: {settings.company} | "
        f"Fatura: {invoice.name} | Chave: {idempotencyKey}"
    )
    pe.kalkulisto_portal_actor_id = actorId
    pe.kalkulisto_portal_actor_name = clean_actor_name
    pe.kalkulisto_idempotency_key = record_id

    allocated = False
    for ref in getattr(pe, "references", None) or []:
        if ref.reference_doctype == "Sales Invoice" and ref.reference_name == invoice.name:
            ref.allocated_amount = amount_float
            allocated = True
    if not allocated:
        pe.append(
            "references",
            {
                "reference_doctype": "Sales Invoice",
                "reference_name": invoice.name,
                "allocated_amount": amount_float,
            },
        )

    # Server-validated payment entry built strictly from Company/Account settings and Sales Invoice lock.
    pe.flags.ignore_permissions = True
    pe.insert()
    pe.submit()

    record = frappe.get_doc(
        {
            "doctype": PAYMENT_RECORD,
            "name": record_id,
            "site_id": settings.site_id,
            "company": settings.company,
            "actor_id": actorId,
            "actor_name": clean_actor_name,
            "idempotency_key": idempotencyKey,
            "request_hash": fingerprint,
            "invoice_ref": invoice.name,
            "payment_entry_ref": pe.name,
            "amount_minor": amountMinor,
            "payment_date": parsed_date,
            "payment_mode": mode_info["mode"],
            "status": "submitted",
        }
    )
    record.db_insert()

    updated_invoice = _get_serialized_invoice(settings, invoice.name, current_iso)
    frappe.local.response["http_status_code"] = 201
    return {
        "paymentEntryRef": pe.name,
        "status": "submitted",
        "amountMinor": amountMinor,
        "paymentDate": parsed_date,
        "paymentMode": mode_info["mode"],
        "replayed": False,
        "invoice": updated_invoice,
        "meta": _meta(settings),
    }
