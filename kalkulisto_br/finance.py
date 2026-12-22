"""Server-to-server financial endpoints (Sales Invoice & Payment Entry) for a single Company on this Frappe site."""

from calendar import monthrange
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
import hashlib
import json
import re

import frappe
from frappe.utils import getdate, today
from werkzeug.exceptions import Conflict
from werkzeug.wrappers import Response

from kalkulisto_br.integration import BadRequest, Unavailable, attest_operational_site

PAYMENT_RECORD = "Kalkulisto Portal Payment"
CURRENCY = "BRL"
MAX_TRANSACTION_MINOR = 99_999_999_999  # R$ 999.999.999,99 por operação/documento/linha
MAX_AGGREGATE_MINOR = 900_000_000_000_000  # R$ 9 trilhões para totais agregados (Number.MAX_SAFE_INTEGER)
FETCH_BATCH_SIZE = 500
DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 100
MAX_TRIAL_BALANCE_ACCOUNTS = 1000
MAX_CHART_ACCOUNTS = 5000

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
VALID_PAYMENT_STATUS_FILTERS = frozenset(
    {"unpaid", "partially_paid", "paid", "cancelled"}
)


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


def _minor(amount, *, allow_zero=False, max_minor=MAX_TRANSACTION_MINOR):
    if amount is None or isinstance(amount, bool):
        return None
    try:
        cents = Decimal(str(amount)) * 100
    except (InvalidOperation, ValueError):
        return None
    minimum = 0 if allow_zero else 1
    if (
        cents.is_finite()
        and minimum <= cents <= max_minor
        and cents == cents.to_integral_value()
    ):
        return int(cents)
    return None


def _checked_aggregate(value):
    if not isinstance(value, int) or value < 0 or value > MAX_AGGREGATE_MINOR:
        raise Unavailable("Valor agregado excede o limite seguro suportado.")
    return value


def _decimal_string(amount, *, max_decimals=6, allow_zero=False):
    if amount is None or isinstance(amount, bool):
        return None
    try:
        dec = Decimal(str(amount))
    except (InvalidOperation, ValueError):
        return None
    if not dec.is_finite():
        return None
    if (dec < 0) if allow_zero else (dec <= 0):
        return None
    exponent = dec.as_tuple().exponent
    if isinstance(exponent, int) and -exponent > max_decimals:
        # Remove apenas zeros à direita antes de rejeitar precisão acima de max_decimals
        normalized_text = format(dec, "f").rstrip("0").rstrip(".") or "0"
        try:
            dec = Decimal(normalized_text)
        except (InvalidOperation, ValueError):
            return None
        exponent = dec.as_tuple().exponent
        if isinstance(exponent, int) and -exponent > max_decimals:
            return None
    text = format(dec, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    if not text:
        text = "0"
    return float(dec), text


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
        "integrationUser": settings.user,
        "syncedAt": _synced_at(),
    }


def _attest(site_id, company_ref, actor_id, *, for_update=False):
    return attest_operational_site(
        site_id,
        company_ref,
        actor_id,
        for_update=for_update,
    )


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


def _classify_invoice(docstatus, total_minor, outstanding_minor, due_date, current_date):
    if docstatus == 2:
        return {
            "status": "cancelled",
            "paymentStatus": "cancelled",
            "dueStatus": "cancelled",
            "isOverdue": False,
            "daysOverdue": 0,
        }
    if outstanding_minor == 0:
        return {
            "status": "paid",
            "paymentStatus": "paid",
            "dueStatus": "settled",
            "isOverdue": False,
            "daysOverdue": 0,
        }
    is_overdue = due_date < current_date
    days_overdue = (
        max(0, (getdate(current_date) - getdate(due_date)).days) if is_overdue else 0
    )
    due_status = (
        "overdue"
        if is_overdue
        else ("due_today" if due_date == current_date else "not_due")
    )
    payment_status = "partially_paid" if outstanding_minor < total_minor else "unpaid"
    legacy_status = (
        "partially_paid"
        if payment_status == "partially_paid"
        else ("overdue" if is_overdue else "issued")
    )
    return {
        "status": legacy_status,
        "paymentStatus": payment_status,
        "dueStatus": due_status,
        "isOverdue": is_overdue,
        "daysOverdue": days_overdue,
    }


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
            "uom",
            "qty",
            "rate",
            "amount",
            "idx",
        ],
        order_by="idx asc",
    )
    grouped = {}
    for row in rows:
        parsed_qty = _decimal_string(row.qty, max_decimals=6, allow_zero=False)
        if parsed_qty is None:
            raise Unavailable("Quantidade inválida em item de fatura do ERPNext.")
        qty_num, qty_str = parsed_qty

        subtotal_minor = _minor(row.amount, allow_zero=True)
        if subtotal_minor is None:
            raise Unavailable("Subtotal inválido em item de fatura do ERPNext.")

        rate_minor = _minor(row.rate, allow_zero=True)
        parsed_rate = _decimal_string(row.rate, max_decimals=6, allow_zero=True)
        if parsed_rate is None and rate_minor is None:
            raise Unavailable("Preço unitário inválido em item de fatura do ERPNext.")
        rate_str = parsed_rate[1] if parsed_rate is not None else None

        label = (
            row.item_name or row.description or row.item_code or "Item faturado"
        ).strip()
        item_payload = {
            "description": label[:160],
            "quantity": qty_num,
            "quantityDecimal": qty_str,
            "unitPriceMinor": rate_minor,
            "subtotalMinor": subtotal_minor,
        }
        if rate_str is not None:
            item_payload["unitPriceDecimal"] = rate_str
        uom = str(getattr(row, "uom", "") or "").strip()
        if uom:
            item_payload["uom"] = uom[:40]
        grouped.setdefault(row.parent, []).append(item_payload)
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


def _extract_invoice_amounts(inv):
    total_minor = _minor(inv.grand_total, allow_zero=True)
    if total_minor is None:
        raise Unavailable("Valor total inválido em fatura do ERPNext.")
    if inv.docstatus == 2:
        return total_minor, 0, 0
    outstanding_minor = _minor(inv.outstanding_amount, allow_zero=True)
    if outstanding_minor is None:
        raise Unavailable("Saldo em aberto inválido em fatura do ERPNext.")
    paid_minor = max(0, total_minor - outstanding_minor)
    return total_minor, paid_minor, outstanding_minor


def _serialize_invoice(inv, items_by_inv, payments_by_inv, current_date, *, classification=None, amounts=None):
    total_minor, paid_minor, outstanding_minor = (
        amounts if amounts is not None else _extract_invoice_amounts(inv)
    )
    issue_date = str(inv.posting_date)[:10]
    due_date = str(inv.due_date or inv.posting_date)[:10]
    state = (
        classification
        if classification is not None
        else _classify_invoice(
            inv.docstatus, total_minor, outstanding_minor, due_date, current_date
        )
    )
    return {
        "id": inv.name,
        "number": inv.name,
        "customerId": inv.customer,
        "customerName": inv.customer_name or inv.customer,
        "issueDate": issue_date,
        "dueDate": due_date,
        "status": state["status"],
        "paymentStatus": state["paymentStatus"],
        "dueStatus": state["dueStatus"],
        "isOverdue": state["isOverdue"],
        "daysOverdue": state["daysOverdue"],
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


def _iter_sales_invoices(
    filters,
    fields,
    *,
    order_by="posting_date desc, creation desc, name desc",
    or_filters=None,
):
    seen = set()
    offset = 0
    while True:
        kwargs = {
            "filters": filters,
            "fields": fields,
            "order_by": order_by,
            "start": offset,
            "page_length": FETCH_BATCH_SIZE,
        }
        if or_filters:
            kwargs["or_filters"] = or_filters
        batch = frappe.get_all("Sales Invoice", **kwargs)
        if not batch:
            break
        for row in batch:
            if row.name in seen:
                continue
            seen.add(row.name)
            yield row
        if len(batch) < FETCH_BATCH_SIZE:
            break
        offset += len(batch)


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
            "company",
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
    if inv.company != settings.company:
        raise frappe.PermissionError("Fatura pertence a outra empresa no ERPNext.")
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


def _parse_bool_flag(value, name="filtro"):
    if value is None or value == "":
        return False
    if isinstance(value, bool):
        return value
    if value in (0, 1):
        return bool(value)
    if isinstance(value, str) and value.lower() in ("true", "1"):
        return True
    if isinstance(value, str) and value.lower() in ("false", "0"):
        return False
    raise BadRequest(f"Parâmetro booleano inválido para {name}.")


def _validate_date_range(from_val, to_val, label):
    clean_from = None
    clean_to = None
    if from_val not in (None, ""):
        clean_from = _iso_date(from_val)
        if not clean_from:
            raise BadRequest(f"Data inicial inválida em {label}.")
    if to_val not in (None, ""):
        clean_to = _iso_date(to_val)
        if not clean_to:
            raise BadRequest(f"Data final inválida em {label}.")
    if clean_from and clean_to and clean_from > clean_to:
        raise BadRequest(f"Data inicial maior que a final em {label}.")
    return clean_from, clean_to


def _indicator_definitions(period):
    period_desc = (
        f"de {period['fromDate'] or 'o início'} até {period['toDate'] or period['asOfDate']}"
        if period["mode"] == "custom"
        else f"todo o histórico submetido até {period['asOfDate']}"
    )
    return {
        "billed": {
            "label": "Total faturado",
            "source": "erpnext:Sales Invoice (docstatus=1, is_return=0)",
            "formula": "Soma de grand_total das faturas comerciais submetidas",
            "periodScope": f"Emissão (posting_date) {period_desc}",
        },
        "received": {
            "label": "Total recebido",
            "source": "erpnext:Sales Invoice (grand_total - outstanding_amount)",
            "formula": "Valor baixado das faturas confirmadas",
            "periodScope": f"Faturas emitidas {period_desc}",
        },
        "outstanding": {
            "label": "Em aberto",
            "source": "erpnext:Sales Invoice (docstatus=1, outstanding_amount > 0)",
            "formula": "Soma de outstanding_amount de todos os títulos ainda em aberto",
            "periodScope": f"Carteira em aberto acumulada até {period['toDate'] or period['asOfDate']} (inclui títulos antigos)",
        },
        "overdue": {
            "label": "Vencido",
            "source": "erpnext:Sales Invoice (docstatus=1, outstanding_amount > 0, due_date < hoje)",
            "formula": "Soma de outstanding_amount dos títulos em aberto vencidos (inclui baixa parcial vencida)",
            "periodScope": f"Carteira em aberto até {period['toDate'] or period['asOfDate']} com due_date < {period['asOfDate']}",
        },
        "expenses": {
            "label": "Despesas",
            "source": "Indisponível (sem leitura de Purchase Invoice / Expense Claim integrada)",
            "formula": "Não preenchido com zero nem misturado com plano de contas local",
            "periodScope": "Indisponível",
        },
        "netResult": {
            "label": "Resultado do período",
            "source": "Indisponível até a consulta de despesas",
            "formula": "Não calculado como faturamento menos zero nem como valor recebido",
            "periodScope": "Indisponível",
        },
    }


@frappe.whitelist(methods=["POST"])
def list_invoices(
    siteId,
    companyRef,
    actorId,
    status=None,
    paymentStatus=None,
    overdueOnly=False,
    customerRef=None,
    fromDate=None,
    toDate=None,
    dueFrom=None,
    dueTo=None,
    query="",
    page=1,
    pageSize=None,
    limit=None,
):
    settings = _attest(siteId, companyRef, actorId)
    if query is None:
        query = ""
    if not isinstance(query, str) or len(query) > 120:
        raise BadRequest("Filtro de busca inválido.")
    if status not in (None, ""):
        if not isinstance(status, str) or status not in VALID_STATUS_FILTERS:
            raise BadRequest("Filtro de situação inválido.")
    else:
        status = None
    if paymentStatus not in (None, ""):
        if not isinstance(paymentStatus, str) or paymentStatus not in VALID_PAYMENT_STATUS_FILTERS:
            raise BadRequest("Filtro de status de pagamento inválido.")
    else:
        paymentStatus = None

    overdue_only = _parse_bool_flag(overdueOnly, "overdueOnly")
    clean_customer = None
    if customerRef not in (None, ""):
        if not _identifier(customerRef, 140):
            raise BadRequest("Identificador de cliente inválido.")
        clean_customer = customerRef

    clean_from, clean_to = _validate_date_range(fromDate, toDate, "período de emissão")
    clean_due_from, clean_due_to = _validate_date_range(dueFrom, dueTo, "vencimento")

    if type(page) is not int or page < 1:
        raise BadRequest("Número de página inválido.")
    raw_page_size = pageSize if pageSize is not None else (limit if limit is not None else DEFAULT_PAGE_SIZE)
    if type(raw_page_size) is not int or not 1 <= raw_page_size <= MAX_PAGE_SIZE:
        raise BadRequest("Tamanho de página inválido.")

    modes = _allowed_payment_modes(settings)
    current_date = str(today())[:10]

    filters = [
        ["Sales Invoice", "company", "=", settings.company],
        ["Sales Invoice", "is_return", "=", 0],
        ["Sales Invoice", "currency", "=", CURRENCY],
    ]
    if status == "cancelled" or paymentStatus == "cancelled":
        filters.append(["Sales Invoice", "docstatus", "=", 2])
    elif status or paymentStatus or overdue_only:
        filters.append(["Sales Invoice", "docstatus", "=", 1])
    else:
        filters.append(["Sales Invoice", "docstatus", "in", [1, 2]])

    if clean_customer:
        filters.append(["Sales Invoice", "customer", "=", clean_customer])
    if clean_from:
        filters.append(["Sales Invoice", "posting_date", ">=", clean_from])
    if clean_to:
        filters.append(["Sales Invoice", "posting_date", "<=", clean_to])
    if clean_due_from:
        filters.append(["Sales Invoice", "due_date", ">=", clean_due_from])
    if clean_due_to:
        filters.append(["Sales Invoice", "due_date", "<=", clean_due_to])
    if overdue_only or status == "overdue":
        filters.append(["Sales Invoice", "outstanding_amount", ">", 0])
        filters.append(["Sales Invoice", "due_date", "<", current_date])

    needle = query.strip().lower()
    or_filters = None
    if needle:
        pattern = f"%{needle}%"
        or_filters = [
            ["Sales Invoice", "name", "like", pattern],
            ["Sales Invoice", "customer", "like", pattern],
            ["Sales Invoice", "customer_name", "like", pattern],
        ]

    summary = {
        "totalBilledMinor": 0,
        "totalReceivedMinor": 0,
        "totalOutstandingMinor": 0,
        "totalOverdueMinor": 0,
        "openInvoices": 0,
        "overdueInvoices": 0,
        "paidInvoices": 0,
        "partiallyPaidInvoices": 0,
        "partiallyPaidOverdueInvoices": 0,
    }

    fields = [
        "name",
        "company",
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
    ]
    matched_rows = []
    for inv in _iter_sales_invoices(filters, fields, or_filters=or_filters):
        if inv.company != settings.company:
            raise frappe.PermissionError("Fatura de outra empresa retornada na consulta.")
        amounts = _extract_invoice_amounts(inv)
        total_minor, paid_minor, outstanding_minor = amounts
        issue_iso = str(inv.posting_date)[:10]
        due_iso = str(inv.due_date or inv.posting_date)[:10]
        classification = _classify_invoice(
            inv.docstatus, total_minor, outstanding_minor, due_iso, current_date
        )

        # Aplicação uniforme em memória após origem para garantir correspondência entre filtros combinados
        if clean_customer and inv.customer != clean_customer:
            continue
        if clean_from and issue_iso < clean_from:
            continue
        if clean_to and issue_iso > clean_to:
            continue
        if clean_due_from and due_iso < clean_due_from:
            continue
        if clean_due_to and due_iso > clean_due_to:
            continue
        if paymentStatus and classification["paymentStatus"] != paymentStatus:
            continue
        if overdue_only and not classification["isOverdue"]:
            continue
        if status:
            if status == "overdue":
                if not classification["isOverdue"]:
                    continue
            elif status == "issued":
                if classification["paymentStatus"] != "unpaid" or classification["isOverdue"]:
                    continue
            elif classification["paymentStatus"] != status:
                continue
        if needle:
            cust_label = (inv.customer_name or inv.customer or "").lower()
            cust_id = (inv.customer or "").lower()
            if (
                needle not in inv.name.lower()
                and needle not in cust_label
                and needle not in cust_id
            ):
                continue

        matched_rows.append((inv, classification, amounts))
        if classification["paymentStatus"] != "cancelled":
            summary["totalBilledMinor"] = _checked_aggregate(
                summary["totalBilledMinor"] + total_minor
            )
            summary["totalReceivedMinor"] = _checked_aggregate(
                summary["totalReceivedMinor"] + paid_minor
            )
            summary["totalOutstandingMinor"] = _checked_aggregate(
                summary["totalOutstandingMinor"] + outstanding_minor
            )
            if classification["isOverdue"]:
                summary["overdueInvoices"] += 1
                summary["totalOverdueMinor"] = _checked_aggregate(
                    summary["totalOverdueMinor"] + outstanding_minor
                )
            if classification["paymentStatus"] == "paid":
                summary["paidInvoices"] += 1
            else:
                summary["openInvoices"] += 1
                if classification["paymentStatus"] == "partially_paid":
                    summary["partiallyPaidInvoices"] += 1
                    if classification["isOverdue"]:
                        summary["partiallyPaidOverdueInvoices"] += 1

    total_items = len(matched_rows)
    total_pages = max(1, (total_items + raw_page_size - 1) // raw_page_size)
    offset = (page - 1) * raw_page_size
    page_rows = matched_rows[offset : offset + raw_page_size]
    page_names = [inv.name for inv, _, _ in page_rows]
    items_by_inv = _load_invoice_items(page_names)
    payments_by_inv = _load_invoice_payments(settings, page_names)
    serialized = [
        _serialize_invoice(
            inv,
            items_by_inv,
            payments_by_inv,
            current_date,
            classification=classification,
            amounts=amounts,
        )
        for inv, classification, amounts in page_rows
    ]

    return {
        "items": serialized,
        "paymentModes": sorted(modes.keys()),
        "summary": summary,
        "pagination": {
            "page": page,
            "pageSize": raw_page_size,
            "totalItems": total_items,
            "totalPages": total_pages,
            "hasNextPage": page < total_pages,
            "hasPreviousPage": page > 1,
        },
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
def list_customers(siteId, companyRef, actorId, query="", customerRef=None, limit=50):
    settings = _attest(siteId, companyRef, actorId)
    if query is None:
        query = ""
    if not isinstance(query, str) or len(query) > 120:
        raise BadRequest("Filtro de busca de cliente inválido.")
    if customerRef not in (None, "") and not _identifier(customerRef, 140):
        raise BadRequest("Identificador de cliente inválido.")
    if type(limit) is not int or not 1 <= limit <= 200:
        raise BadRequest("Limite de clientes inválido.")

    filters = {"name": customerRef} if customerRef else {"disabled": 0}
    needle = query.strip().lower()
    or_filters = None
    if needle and not customerRef:
        pattern = f"%{needle}%"
        or_filters = [
            ["Customer", "name", "like", pattern],
            ["Customer", "customer_name", "like", pattern],
            ["Customer", "tax_id", "like", pattern],
        ]

    rows = frappe.get_all(
        "Customer",
        filters=filters,
        or_filters=or_filters,
        fields=["name", "customer_name", "tax_id", "disabled"],
        order_by="customer_name asc, name asc",
        page_length=limit,
    )
    items = []
    for row in rows:
        if customerRef and row.name != customerRef:
            continue
        if needle:
            haystack = " ".join(
                str(v or "") for v in (row.name, row.customer_name, getattr(row, "tax_id", ""))
            ).lower()
            if needle not in haystack:
                continue
        items.append(
            {
                "customerId": row.name,
                "customerName": row.customer_name or row.name,
                "taxId": str(getattr(row, "tax_id", "") or ""),
                "disabled": bool(getattr(row, "disabled", 0)),
            }
        )

    return {
        "items": items[:limit],
        "meta": _meta(settings),
    }


@frappe.whitelist(methods=["POST"])
def list_accounts(siteId, companyRef, actorId):
    """Read the full company tree, independently of postings or closing privileges."""
    settings = _attest(siteId, companyRef, actorId)
    rows = frappe.get_all(
        "Account",
        filters={"company": settings.company},
        fields=[
            "name", "account_number", "account_name", "parent_account",
            "root_type", "is_group", "disabled",
        ],
        order_by="lft asc",
        page_length=MAX_CHART_ACCOUNTS + 1,
    )
    if len(rows) > MAX_CHART_ACCOUNTS:
        raise Unavailable("O plano de contas excede o limite de consulta.")
    items = []
    for row in rows:
        if row.root_type not in ("Asset", "Liability", "Equity", "Income", "Expense"):
            raise Unavailable("Há uma conta sem natureza contábil válida.")
        items.append({
            "id": row.name,
            "code": row.account_number or "",
            "name": row.account_name,
            "parentId": row.parent_account or None,
            "accountType": row.root_type.lower(),
            "isGroup": bool(row.is_group),
            "active": not row.disabled,
        })
    return {"items": items, "meta": _meta(settings)}


@frappe.whitelist(methods=["POST"])
def period_trial_balance(siteId, companyRef, actorId, period):
    """Read base-BRL posted GL movements only; never closes or locks a period."""
    settings = _attest(siteId, companyRef, actorId)
    if settings.get("trial_balance_enabled") is not True:
        raise Unavailable("Prévia de balancete não habilitada neste site.")
    if not isinstance(period, str) or not re.fullmatch(r"[0-9]{4}-(0[1-9]|1[0-2])", period):
        raise BadRequest("Informe a competência no formato AAAA-MM.")
    year, month = map(int, period.split("-"))
    if year < 1900 or year > 9998:
        raise BadRequest("Competência fora do intervalo suportado.")
    first = date(year, month, 1)
    last = date(year, month, monthrange(year, month)[1])
    current = getdate(today())
    if not isinstance(current, date):
        raise Unavailable("Não foi possível confirmar a data de referência.")
    finance_book = frappe.db.get_value("Company", settings.company, "default_finance_book") or ""

    # One consistent GL aggregation. The account join can never pull another
    # company's name; incompatible rows are counted and rejected, not omitted.
    # Keep decimal aggregation in SQL and transport it as text because Frappe's
    # MariaDB driver normally converts returned DECIMAL columns into floats.
    rows = frappe.db.sql(
        """
        SELECT gl.account AS account_ref,
               MAX(acc.account_name) AS account_label,
               COUNT(CASE WHEN gl.posting_date >= %(first)s THEN 1 END) AS period_count,
               MAX(CASE WHEN acc.name IS NULL
                          OR COALESCE(gl.account_currency, '') <> %(currency)s
                          OR COALESCE(acc.account_currency, '') <> %(currency)s
                          OR (COALESCE(gl.finance_book, '') NOT IN ('', %(finance_book)s))
                          OR gl.debit IS NULL OR gl.credit IS NULL
                          OR gl.debit < 0 OR gl.credit < 0
                          OR gl.debit <> ROUND(gl.debit, 2)
                          OR gl.credit <> ROUND(gl.credit, 2)
                        THEN 1 ELSE 0 END) AS unsupported,
               CAST(CAST(SUM(CASE WHEN gl.posting_date < %(first)s THEN gl.debit ELSE 0 END) AS DECIMAL(30,2)) AS CHAR) AS opening_debit,
               CAST(CAST(SUM(CASE WHEN gl.posting_date < %(first)s THEN gl.credit ELSE 0 END) AS DECIMAL(30,2)) AS CHAR) AS opening_credit,
               CAST(CAST(SUM(CASE WHEN gl.posting_date >= %(first)s THEN gl.debit ELSE 0 END) AS DECIMAL(30,2)) AS CHAR) AS period_debit,
               CAST(CAST(SUM(CASE WHEN gl.posting_date >= %(first)s THEN gl.credit ELSE 0 END) AS DECIMAL(30,2)) AS CHAR) AS period_credit
          FROM `tabGL Entry` gl
          LEFT JOIN `tabAccount` acc ON acc.name = gl.account AND acc.company = gl.company
         WHERE gl.company = %(company)s
           AND gl.docstatus = 1
           AND gl.is_cancelled = 0
           AND gl.posting_date <= %(observed_until)s
           AND %(first)s <= %(current)s
         GROUP BY gl.account
         ORDER BY gl.account
         LIMIT %(limit)s
        """,
        {
            "company": settings.company,
            "currency": CURRENCY,
            "finance_book": finance_book,
            "first": first.isoformat(),
            "observed_until": min(last, current).isoformat(),
            "current": current.isoformat(),
            "limit": MAX_TRIAL_BALANCE_ACCOUNTS + 1,
        },
        as_dict=True,
    )
    if len(rows) > MAX_TRIAL_BALANCE_ACCOUNTS:
        raise Unavailable("O número de contas excede o limite da prévia.")
    movement_fields = {
        "openingDebitMinor": "opening_debit",
        "openingCreditMinor": "opening_credit",
        "periodDebitMinor": "period_debit",
        "periodCreditMinor": "period_credit",
    }
    totals = dict.fromkeys(movement_fields, 0)
    accounts = []
    period_count = 0
    for row in rows:
        if row.unsupported:
            raise Unavailable("O razão contém dados fora da cobertura BRL do livro padrão.")
        if not _identifier(row.account_ref) or not _identifier(row.account_label):
            raise Unavailable("O razão contém referência contábil inválida.")
        account = {"accountRef": row.account_ref, "label": row.account_label}
        for key, field in movement_fields.items():
            amount = _minor(row[field], allow_zero=True, max_minor=MAX_AGGREGATE_MINOR)
            if amount is None:
                raise Unavailable("O razão contém valor fora da precisão segura de centavos.")
            account[key] = amount
            totals[key] = _checked_aggregate(totals[key] + amount)
        period_count = _checked_aggregate(period_count + row.period_count)
        accounts.append(account)

    return {
        "meta": _meta(settings),
        "currency": CURRENCY,
        "period": period,
        "fromDate": first.isoformat(),
        "toDate": last.isoformat(),
        "asOfDate": current.isoformat(),
        "ledgerRowCount": period_count,
        "periodComplete": current > last,
        "accounts": accounts,
    }


@frappe.whitelist(methods=["POST"])
def receivables_summary(siteId, companyRef, actorId, fromDate=None, toDate=None, customerRefs=None):
    settings = _attest(siteId, companyRef, actorId)
    modes = _allowed_payment_modes(settings)
    current_iso = str(today())[:10]
    current_date = getdate(current_iso)

    clean_from, clean_to = _validate_date_range(fromDate, toDate, "período")
    clean_customer_refs = []
    if customerRefs is not None:
        if not isinstance(customerRefs, (list, tuple)) or len(customerRefs) > 500:
            raise BadRequest("Lista de referências de clientes inválida.")
        for ref in customerRefs:
            if not _identifier(ref, 140):
                raise BadRequest("Referência de cliente inválida.")
            if ref not in clean_customer_refs:
                clean_customer_refs.append(ref)

    invoice_filters = [
        ["Sales Invoice", "company", "=", settings.company],
        ["Sales Invoice", "docstatus", "=", 1],
        ["Sales Invoice", "is_return", "=", 0],
        ["Sales Invoice", "currency", "=", CURRENCY],
    ]
    if clean_to:
        invoice_filters.append(["Sales Invoice", "posting_date", "<=", clean_to])

    invoice_fields = [
        "name",
        "company",
        "customer",
        "customer_name",
        "posting_date",
        "due_date",
        "grand_total",
        "outstanding_amount",
        "docstatus",
    ]

    payment_filters = [
        ["Payment Entry", "company", "=", settings.company],
        ["Payment Entry", "docstatus", "=", 1],
        ["Payment Entry", "payment_type", "=", "Receive"],
        ["Payment Entry", "paid_to_account_currency", "=", CURRENCY],
    ]
    if clean_from:
        payment_filters.append(["Payment Entry", "posting_date", ">=", clean_from])
    if clean_to:
        payment_filters.append(["Payment Entry", "posting_date", "<=", clean_to])

    payments = frappe.get_all(
        "Payment Entry",
        filters=payment_filters,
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
        page_length=20,
    )

    total_billed = 0
    total_received = 0
    total_outstanding = 0
    total_overdue = 0
    open_invoices = 0
    overdue_invoices = 0
    paid_invoices = 0
    partially_paid_invoices = 0
    partially_paid_overdue_invoices = 0

    month_keys = _recent_month_keys(getdate(clean_to) if clean_to else current_date, 6)
    monthly_map = {
        key: {
            "billedMinor": 0,
            "revenueMinor": 0,
            "receivedMinor": 0,
            "receivablesMinor": 0,
            "overdueMinor": 0,
            "expensesMinor": None,
        }
        for key in month_keys
    }
    customer_map = {}

    for inv in _iter_sales_invoices(invoice_filters, invoice_fields):
        if inv.company != settings.company:
            raise frappe.PermissionError("Fatura de outra empresa retornada no resumo.")
        total_minor, paid_minor, outstanding_minor = _extract_invoice_amounts(inv)
        posting_iso = str(inv.posting_date)[:10]
        if clean_to and posting_iso > clean_to:
            continue

        due_iso = str(inv.due_date or inv.posting_date)[:10]
        classification = _classify_invoice(
            inv.docstatus, total_minor, outstanding_minor, due_iso, current_iso
        )
        in_flow_period = (not clean_from or posting_iso >= clean_from) and (
            not clean_to or posting_iso <= clean_to
        )

        # Fluxo do período: faturado e valor baixado nas faturas emitidas no período selecionado.
        if in_flow_period:
            total_billed = _checked_aggregate(total_billed + total_minor)
            total_received = _checked_aggregate(total_received + paid_minor)

        # Carteira em aberto: inclui títulos antigos ainda não liquidados até a data de corte.
        total_outstanding = _checked_aggregate(total_outstanding + outstanding_minor)
        if classification["isOverdue"]:
            overdue_invoices += 1
            total_overdue = _checked_aggregate(total_overdue + outstanding_minor)
            if classification["paymentStatus"] == "partially_paid":
                partially_paid_overdue_invoices += 1

        if in_flow_period:
            if classification["paymentStatus"] == "paid":
                paid_invoices += 1
            elif classification["paymentStatus"] == "partially_paid":
                partially_paid_invoices += 1

        if outstanding_minor > 0:
            open_invoices += 1

        inv_date = getdate(posting_iso)
        ym = (inv_date.year, inv_date.month)
        if ym in monthly_map:
            if in_flow_period:
                monthly_map[ym]["billedMinor"] = _checked_aggregate(
                    monthly_map[ym]["billedMinor"] + total_minor
                )
                monthly_map[ym]["revenueMinor"] = monthly_map[ym]["billedMinor"]
                monthly_map[ym]["receivedMinor"] = _checked_aggregate(
                    monthly_map[ym]["receivedMinor"] + paid_minor
                )
            monthly_map[ym]["receivablesMinor"] = _checked_aggregate(
                monthly_map[ym]["receivablesMinor"] + outstanding_minor
            )
            if classification["isOverdue"]:
                monthly_map[ym]["overdueMinor"] = _checked_aggregate(
                    monthly_map[ym]["overdueMinor"] + outstanding_minor
                )

        cust_key = inv.customer
        bucket = customer_map.setdefault(
            cust_key,
            {
                "customerId": inv.customer,
                "customerName": inv.customer_name or inv.customer,
                "billedMinor": 0,
                "paidMinor": 0,
                "outstandingMinor": 0,
                "overdueMinor": 0,
                "openInvoices": 0,
                "overdueInvoices": 0,
            },
        )
        if in_flow_period:
            bucket["billedMinor"] = _checked_aggregate(bucket["billedMinor"] + total_minor)
            bucket["paidMinor"] = _checked_aggregate(bucket["paidMinor"] + paid_minor)
        bucket["outstandingMinor"] = _checked_aggregate(
            bucket["outstandingMinor"] + outstanding_minor
        )
        if outstanding_minor > 0:
            bucket["openInvoices"] += 1
        if classification["isOverdue"]:
            bucket["overdueInvoices"] += 1
            bucket["overdueMinor"] = _checked_aggregate(
                bucket["overdueMinor"] + outstanding_minor
            )

    verified_customer_refs = None
    if clean_customer_refs:
        verified_set = set()
        for idx in range(0, len(clean_customer_refs), FETCH_BATCH_SIZE):
            chunk = clean_customer_refs[idx : idx + FETCH_BATCH_SIZE]
            existing_custs = frappe.get_all(
                "Customer",
                filters={"name": ["in", chunk]},
                fields=["name"],
                page_length=len(chunk),
            )
            for row in existing_custs:
                if row.name:
                    verified_set.add(row.name)
        verified_customer_refs = [ref for ref in clean_customer_refs if ref in verified_set]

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
        pe_date = str(pe.posting_date)[:10]
        if clean_from and pe_date < clean_from:
            continue
        if clean_to and pe_date > clean_to:
            continue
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
                "occurredAt": pe_date,
                "kind": "income",
            }
        )

    period = {
        "mode": "custom" if (clean_from or clean_to) else "all_time",
        "fromDate": clean_from,
        "toDate": clean_to,
        "asOfDate": current_iso,
        "openReceivablesScope": "all_open_up_to_as_of_date",
    }

    payload = {
        "kpis": {
            "billedMinor": total_billed,
            "revenueMinor": total_billed,
            "receivedMinor": total_received,
            "outstandingMinor": total_outstanding,
            "receivablesMinor": total_outstanding,
            "overdueMinor": total_overdue,
            "expensesMinor": None,
            "expensesStatus": "unavailable",
            "expensesUnavailableReason": "A consulta de despesas ainda não está disponível.",
            "netResultMinor": None,
            "netResultStatus": "unavailable",
            "netResultUnavailableReason": "O cálculo depende dos dados de despesas.",
            "activeCustomers": len(customer_balances),
            "openInvoices": open_invoices,
            "overdueInvoices": overdue_invoices,
            "paidInvoices": paid_invoices,
            "partiallyPaidInvoices": partially_paid_invoices,
            "partiallyPaidOverdueInvoices": partially_paid_overdue_invoices,
            "collectionRatePercent": collection_rate,
        },
        "period": period,
        "indicatorDefinitions": _indicator_definitions(period),
        "monthlySeries": monthly_series,
        "customerBalances": customer_balances,
        "recentReceipts": recent_receipts,
        "paymentModes": sorted(modes.keys()),
        "meta": _meta(settings),
    }
    if verified_customer_refs is not None:
        payload["verifiedCustomerRefs"] = verified_customer_refs
    return payload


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
    if type(amountMinor) is not int or not 0 < amountMinor <= MAX_TRANSACTION_MINOR:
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
        [settings.site_id, settings.company, invoiceRef, amountMinor, parsed_date, mode_info["mode"], clean_reference]
    )
    record_id = _digest(
        [settings.site_id, settings.company, idempotencyKey]
    )

    existing = frappe.db.get_value(
        PAYMENT_RECORD,
        record_id,
        [
            "name",
            "site_id",
            "company",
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
        if (
            existing.site_id != settings.site_id
            or existing.company != settings.company
            or existing.invoice_ref != invoiceRef
            or existing.request_hash != fingerprint
        ):
            raise _conflict("IDEMPOTENCY_CONFLICT")
        pe_docstatus = frappe.db.get_value(
            "Payment Entry",
            {"name": existing.payment_entry_ref, "company": settings.company},
            "docstatus",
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
            "customer",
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

    amount_decimal = Decimal(amountMinor) / Decimal("100")
    amount_float = float(amount_decimal)

    pe = get_payment_entry(
        "Sales Invoice",
        invoice.name,
        party_amount=amount_float,
        bank_account=mode_info["account"],
    )
    if (
        getattr(pe, "company", None) != settings.company
        or getattr(pe, "party_type", "Customer") != "Customer"
        or (invoice.customer and getattr(pe, "party", None) != invoice.customer)
    ):
        raise Unavailable("Payment Entry gerado fora do escopo da empresa ou cliente da fatura.")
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

    target_refs = [
        ref
        for ref in (getattr(pe, "references", None) or [])
        if ref.reference_doctype == "Sales Invoice" and ref.reference_name == invoice.name
    ]
    if len(target_refs) == 1:
        target_refs[0].allocated_amount = amount_float
        pe.references = target_refs
    else:
        pe.references = []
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


@frappe.whitelist(methods=["POST"])
def ledger_movements(siteId, companyRef, actorId, period, accountId=None):
    """Monthly posted entries. Opening amounts and lines share one database snapshot."""
    settings = _attest(siteId, companyRef, actorId)
    if settings.get("ledger_enabled") is not True:
        raise Unavailable("Consulta de lançamentos não habilitada para esta empresa.")
    if not isinstance(period, str) or not re.fullmatch(r"[0-9]{4}-(0[1-9]|1[0-2])", period):
        raise BadRequest("Competência inválida.")
    year, month = map(int, period.split("-"))
    if not 1900 <= year <= 9998:
        raise BadRequest("Competência inválida.")
    first = date(year, month, 1)
    current = getdate(today())
    if first > current:
        raise BadRequest("Escolha uma competência até o mês atual.")
    through = min(date(year, month, monthrange(year, month)[1]), current)
    if accountId is not None and not _identifier(accountId):
        raise BadRequest("Conta inválida.")
    book = frappe.db.get_value("Company", settings.company, "default_finance_book") or ""
    # Prior entries collapse to a single opening row per account. Keep the
    # original posting sequence within a day and do not return private remarks.
    rows = frappe.db.sql(
        """
        SELECT gl.account AS account_id,
               CASE WHEN gl.posting_date >= %(first)s THEN gl.name END AS entry_id,
               MAX(gl.posting_date) AS posted,
               MAX(gl.voucher_type) AS kind,
               MAX(gl.voucher_no) AS reference,
               MAX(CASE WHEN acc.name IS NULL OR acc.is_group <> 0
                          OR COALESCE(acc.account_currency, '') <> 'BRL'
                          OR COALESCE(gl.account_currency, '') <> 'BRL'
                          OR COALESCE(gl.finance_book, '') NOT IN ('', %(book)s)
                          OR gl.debit IS NULL OR gl.credit IS NULL
                          OR gl.debit < 0 OR gl.credit < 0
                          OR gl.debit <> ROUND(gl.debit, 2) OR gl.credit <> ROUND(gl.credit, 2)
                        THEN 1 ELSE 0 END) AS unsupported,
               CAST(SUM(gl.debit) AS CHAR) AS dr, CAST(SUM(gl.credit) AS CHAR) AS cr
          FROM `tabGL Entry` gl
          LEFT JOIN `tabAccount` acc ON acc.name = gl.account AND acc.company = gl.company
         WHERE gl.company = %(company)s AND gl.docstatus = 1 AND gl.is_cancelled = 0
           AND gl.posting_date <= %(through)s
           AND (%(account)s IS NULL OR gl.account = %(account)s)
         GROUP BY gl.account, CASE WHEN gl.posting_date >= %(first)s THEN gl.name END
         ORDER BY MAX(gl.posting_date), MAX(gl.creation), entry_id
         LIMIT %(limit)s
        """,
        {"company": settings.company, "account": accountId, "book": book,
         "first": first.isoformat(), "through": through.isoformat(), "limit": MAX_CHART_ACCOUNTS + 2001},
        as_dict=True,
    )
    opening, entries = [], []
    for row in rows:
        if row.unsupported or not _identifier(row.account_id) or (accountId and row.account_id != accountId):
            raise Unavailable("Movimento incompatível com a conta ou o livro em reais.")
        debit = _minor(row.dr, allow_zero=True, max_minor=MAX_AGGREGATE_MINOR)
        credit = _minor(row.cr, allow_zero=True, max_minor=MAX_AGGREGATE_MINOR)
        if debit is None or credit is None:
            raise Unavailable("Valor fora da precisão de centavos.")
        if row.entry_id is None:
            opening.append({"accountId": row.account_id, "balanceMinor": debit - credit})
        else:
            entries.append({
                "id": row.entry_id, "accountId": row.account_id,
                "date": str(row.posted), "reference": row.reference, "kind": row.kind,
                "debitMinor": debit, "creditMinor": credit,
            })
        if len(entries) > 2000 or len(opening) > MAX_CHART_ACCOUNTS:
            raise Unavailable("Consulta muito extensa. Selecione uma conta.")
    return {"meta": _meta(settings), "currency": CURRENCY, "period": period,
            "through": through.isoformat(), "opening": opening, "entries": entries}
