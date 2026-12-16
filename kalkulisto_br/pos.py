"""Server-to-server PDV endpoints for a single configured Company on this Frappe site."""

import base64
import hashlib
import json
import re
from decimal import Decimal, InvalidOperation

import frappe
from erpnext.accounts.doctype.pos_profile.pos_profile import get_item_groups
from erpnext.stock.get_item_details import get_item_price
from frappe.utils import getdate, today
from werkzeug.exceptions import Conflict
from werkzeug.wrappers import Response

SALE = "Kalkulisto PDV Sale"
CURRENCY = "BRL"
MAX_TOTAL = 2_000_000_000
MAX_LINES = 100
MAX_CATALOG_ITEMS = 100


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


def _attest(site_id, company_ref, actor_id, *, for_update=False):
    frappe.flags.disable_traceback = True
    settings = frappe._dict(frappe.conf.get("kalkulisto_pdv") or {})
    if (
        not settings.user
        or frappe.session.user in ("Guest", "Administrator")
        or frappe.session.user != settings.user
    ):
        raise frappe.PermissionError("Conta de integração do PDV inválida.")
    if not all(_identifier(value) for value in (site_id, company_ref, actor_id)):
        raise BadRequest("Identificação do PDV inválida.")
    if (
        settings.site_name != frappe.local.site
        or settings.site_id != site_id
        or settings.company != company_ref
        or frappe.db.get_value("Company", company_ref, "name", for_update=for_update)
        != company_ref
    ):
        raise frappe.PermissionError("Site ou empresa do PDV inválidos.")
    return settings


def _profile(settings):
    if not settings.pos_profile or not frappe.db.exists(
        "POS Profile", settings.pos_profile
    ):
        raise Unavailable("Perfil do PDV indisponível.")
    profile = frappe.get_cached_doc("POS Profile", settings.pos_profile)
    if profile.company != settings.company:
        raise frappe.PermissionError("Perfil do PDV pertence a outra empresa.")
    if profile.disabled:
        raise Unavailable("Perfil do PDV desativado.")
    if profile.applicable_for_users and settings.user not in {
        row.user for row in profile.applicable_for_users if row.user
    }:
        raise frappe.PermissionError("Usuário de integração fora do perfil do PDV.")
    return profile


def _opening(settings, *, for_update=False):
    entry = frappe.db.get_value(
        "POS Opening Entry",
        {
            "company": settings.company,
            "pos_profile": settings.pos_profile,
            "user": settings.user,
            "docstatus": 1,
            "status": "Open",
            "pos_closing_entry": ["is", "not set"],
        },
        ["name", "period_start_date"],
        as_dict=True,
        for_update=for_update,
    )
    if entry and getdate(entry.period_start_date) == getdate():
        return entry.name


def _pricing(profile):
    customer = frappe.db.get_value(
        "Customer",
        profile.customer,
        ["disabled", "default_price_list", "customer_group"],
        as_dict=True,
    )
    if not customer or customer.disabled:
        raise Unavailable("Consumidor padrão do PDV indisponível.")
    price_list = (
        customer.default_price_list
        or frappe.db.get_value(
            "Customer Group", customer.customer_group, "default_price_list"
        )
        or profile.selling_price_list
    )
    if (
        frappe.db.get_value("Company", profile.company, "default_currency") != CURRENCY
        or profile.currency not in (None, "", CURRENCY)
        or not frappe.db.exists(
            "Price List",
            {"name": price_list, "currency": CURRENCY, "enabled": 1, "selling": 1},
        )
    ):
        raise Unavailable("Lista de preços em BRL do PDV indisponível.")
    return frappe._dict(
        price_list=price_list,
        customer=profile.customer,
        transaction_date=today(),
        batch_no="",
    )


def _item_filters(profile):
    filters = {
        "disabled": 0,
        "is_sales_item": 1,
        "has_variants": 0,
        "is_fixed_asset": 0,
        "has_serial_no": 0,
        "has_batch_no": 0,
    }
    groups = get_item_groups(profile.name)
    if groups or profile.item_groups:
        filters["item_group"] = ["in", groups]
    return filters


def _minor(amount):
    try:
        cents = Decimal(str(amount)) * 100
    except (InvalidOperation, ValueError):
        return None
    if (
        cents.is_finite()
        and 0 < cents <= MAX_TOTAL
        and cents == cents.to_integral_value()
    ):
        return int(cents)


def _unit_price(pricing, item):
    if item.sales_uom and item.sales_uom != item.stock_uom:
        return None
    prices = get_item_price(frappe._dict(pricing, uom=item.stock_uom), item.name)
    if prices and prices[0].packing_unit in (None, 0, 1):
        return _minor(prices[0].price_list_rate)


def _digest(value):
    return hashlib.sha256(
        json.dumps(value, ensure_ascii=True, separators=(",", ":")).encode()
    ).hexdigest()


def _sale_request(register_id, items, payment_method, expected_total):
    if (
        not _identifier(register_id)
        or payment_method != "cash"
        or type(expected_total) is not int
        or not 0 < expected_total <= MAX_TOTAL
        or not isinstance(items, list)
        or not 1 <= len(items) <= MAX_LINES
    ):
        raise BadRequest(
            "Carrinho, caixa, total esperado ou meio de pagamento inválido."
        )

    lines = {}
    for item in items:
        if (
            not isinstance(item, dict)
            or item.keys() != {"itemCode", "quantity"}
            or not _identifier(item["itemCode"])
            or item["itemCode"] in lines
            or type(item["quantity"]) is not int
            or not 1 <= item["quantity"] <= 9999
        ):
            raise BadRequest("Item ou quantidade do PDV inválido.")
        lines[item["itemCode"]] = item["quantity"]
    return lines, _digest(
        [register_id, sorted(lines.items()), payment_method, expected_total]
    )


def _cash_mode(settings, profile):
    cash = settings.cash_mode
    if not cash or cash not in {
        payment.mode_of_payment for payment in profile.payments
    }:
        raise Unavailable("Meio de pagamento em dinheiro fora do perfil do PDV.")
    if not frappe.db.exists(
        "Mode of Payment", {"name": cash, "type": "Cash", "enabled": 1}
    ):
        raise Unavailable("Meio de pagamento em dinheiro indisponível.")
    account = frappe.db.get_value(
        "Mode of Payment Account",
        {"parent": cash, "company": settings.company},
        "default_account",
    )
    if not account or not frappe.db.exists(
        "Account",
        {
            "name": account,
            "company": settings.company,
            "account_currency": CURRENCY,
            "account_type": "Cash",
            "is_group": 0,
        },
    ):
        raise Unavailable("Conta em dinheiro do PDV indisponível.")
    return cash, account


def _invoice(settings, profile, pricing, lines, expected_total):
    cash, account = _cash_mode(settings, profile)
    filters = _item_filters(profile)
    filters["name"] = ["in", list(lines)]
    items = frappe.get_all(
        "Item", filters=filters, fields=["name", "stock_uom", "sales_uom"]
    )
    rows = {}
    for item in items:
        if item.name not in lines:
            continue
        rate_minor = _unit_price(pricing, item)
        if rate_minor:
            rows[item.name] = {
                "item_code": item.name,
                "qty": lines[item.name],
                "uom": item.stock_uom,
                "conversion_factor": 1,
                "price_list_rate": rate_minor / 100,
                "rate": rate_minor / 100,
            }
    if rows.keys() != lines.keys():
        raise _conflict("SALE_INPUT_CHANGED")
    if sum(_minor(row["rate"]) * row["qty"] for row in rows.values()) != expected_total:
        raise _conflict("SALE_INPUT_CHANGED")

    invoice = frappe.get_doc(
        {
            "doctype": "Sales Invoice",
            "company": settings.company,
            "customer": profile.customer,
            "pos_profile": profile.name,
            "is_pos": 1,
            "is_created_using_pos": 1,
            "update_stock": profile.update_stock,
            "set_warehouse": profile.warehouse,
            "currency": CURRENCY,
            "selling_price_list": pricing.price_list,
            "ignore_pricing_rule": 1,
            "disable_rounded_total": 1,
            "posting_date": pricing.transaction_date,
            "items": [rows[code] for code in sorted(rows)],
            "payments": [
                {
                    "mode_of_payment": cash,
                    "account": account,
                    "type": "Cash",
                    "amount": expected_total / 100,
                }
            ],
        }
    )
    # Grant this server-built invoice access to ERPNext's customer defaults and document lifecycle.
    invoice.flags.ignore_permissions = True
    invoice.set_missing_values(for_validate=True)
    invoice.calculate_taxes_and_totals()
    if _minor(invoice.grand_total) != expected_total:
        raise _conflict("SALE_INPUT_CHANGED")
    invoice.insert()
    if (
        invoice.company != settings.company
        or invoice.pos_profile != profile.name
        or invoice.selling_price_list != pricing.price_list
        or invoice.currency != CURRENCY
        or _minor(invoice.grand_total) != expected_total
        or _minor(invoice.paid_amount) != expected_total
    ):
        raise _conflict("SALE_INPUT_CHANGED")
    invoice.submit()
    if (
        _minor(invoice.grand_total) != expected_total
        or _minor(invoice.paid_amount) != expected_total
    ):
        raise _conflict("SALE_INPUT_CHANGED")
    return invoice


def _sale_result(sale):
    return {
        "saleId": sale.name,
        "invoiceRef": sale.invoice_ref,
        "totalMinor": sale.total_minor,
        "currency": CURRENCY,
        "fiscalStatus": "simulated" if sale.receipt else "pending",
        "receiptAvailable": bool(sale.receipt),
    }


def _get_sale(settings, actor_id, sale_id):
    if not isinstance(sale_id, str) or not re.fullmatch("[0-9a-f]{64}", sale_id):
        raise frappe.DoesNotExistError("Venda não encontrada.")
    sale = frappe.db.get_value(
        SALE,
        {
            "name": sale_id,
            "site_id": settings.site_id,
            "company": settings.company,
            "actor_id": actor_id,
        },
        ["name", "actor_id", "invoice_ref", "total_minor", "receipt"],
        as_dict=True,
    )
    if not sale or sale.actor_id != actor_id or not sale.invoice_ref:
        raise frappe.DoesNotExistError("Venda não encontrada.")
    return sale


@frappe.whitelist(methods=["POST"])
def identity(siteId, companyRef, actorId):
    settings = _attest(siteId, companyRef, actorId)
    return {"siteId": settings.site_id, "companyRef": settings.company}


@frappe.whitelist(methods=["POST"])
def register(siteId, companyRef, actorId):
    settings = _attest(siteId, companyRef, actorId)
    _profile(settings)
    opening = _opening(settings)
    return {"registerId": opening, "status": "open" if opening else "closed"}


@frappe.whitelist(methods=["POST"])
def catalog(siteId, companyRef, actorId, query=""):
    settings = _attest(siteId, companyRef, actorId)
    if not isinstance(query, str) or len(query) > 120:
        raise BadRequest("Busca do catálogo inválida.")
    profile = _profile(settings)
    pricing = _pricing(profile)
    filters = _item_filters(profile)
    search = f"%{query.strip()}%"
    search_filters = (
        {"name": ["like", search], "item_name": ["like", search]}
        if query.strip()
        else None
    )
    result = []
    offset = 0
    while len(result) < MAX_CATALOG_ITEMS:
        candidates = frappe.get_all(
            "Item",
            filters=filters,
            or_filters=search_filters,
            fields=["name", "item_name", "stock_uom", "sales_uom"],
            order_by="name asc",
            start=offset,
            page_length=MAX_CATALOG_ITEMS,
        )
        for item in candidates:
            rate = _unit_price(pricing, item)
            if rate:
                result.append(
                    {
                        "itemCode": item.name,
                        "name": item.item_name,
                        "unitPriceMinor": rate,
                        "currency": CURRENCY,
                    }
                )
        if len(candidates) < MAX_CATALOG_ITEMS:
            break
        offset += len(candidates)
    return {"items": result[:MAX_CATALOG_ITEMS]}


@frappe.whitelist(methods=["POST"])
def create_sale(
    siteId,
    companyRef,
    actorId,
    registerId,
    idempotencyKey,
    items,
    paymentMethod,
    expectedTotalMinor,
):
    # Serialize claims against the configured Company before checking the unique key.
    settings = _attest(siteId, companyRef, actorId, for_update=True)
    if not _identifier(idempotencyKey, 128):
        raise BadRequest("Chave de idempotência inválida.")
    lines, fingerprint = _sale_request(
        registerId, items, paymentMethod, expectedTotalMinor
    )
    sale_id = _digest([settings.site_id, settings.company, actorId, idempotencyKey])

    sale = frappe.db.get_value(
        SALE,
        sale_id,
        ["name", "request_hash", "invoice_ref", "total_minor", "receipt"],
        as_dict=True,
        for_update=True,
    )
    if sale:
        if sale.request_hash != fingerprint:
            raise _conflict("IDEMPOTENCY_CONFLICT")
        return {**_sale_result(sale), "replayed": True}

    profile = _profile(settings)
    if _opening(settings, for_update=True) != registerId:
        raise _conflict("SALE_INPUT_CHANGED")
    if frappe.db.get_single_value("POS Settings", "invoice_type") != "Sales Invoice":
        raise Unavailable("O PDV deve estar configurado para Sales Invoice.")
    invoice = _invoice(settings, profile, _pricing(profile), lines, expectedTotalMinor)
    sale = frappe.get_doc(
        {
            "doctype": SALE,
            "name": sale_id,
            "site_id": settings.site_id,
            "company": settings.company,
            "actor_id": actorId,
            "request_hash": fingerprint,
            "invoice_ref": invoice.name,
            "total_minor": expectedTotalMinor,
            "register_ref": registerId,
        }
    )
    sale.db_insert()
    frappe.db.after_commit.add(lambda: _enqueue_receipt(sale_id))
    frappe.local.response["http_status_code"] = 201
    return {**_sale_result(sale), "replayed": False}


@frappe.whitelist(methods=["POST"])
def get_sale(siteId, companyRef, actorId, saleId):
    return _sale_result(
        _get_sale(_attest(siteId, companyRef, actorId), actorId, saleId)
    )


@frappe.whitelist(methods=["POST"])
def download(siteId, companyRef, actorId, saleId):
    sale = _get_sale(_attest(siteId, companyRef, actorId), actorId, saleId)
    if not sale.receipt:
        raise _conflict("RECEIPT_PENDING")
    return {
        "filename": f"comprovante-simulado-{sale.name}.txt",
        "contentType": "text/plain; charset=utf-8",
        "contentBase64": base64.b64encode(sale.receipt.encode("utf-8")).decode("ascii"),
    }


def _enqueue_receipt(sale_id):
    try:
        frappe.enqueue("kalkulisto_br.pos.simulate_receipt", sale_id=sale_id)
    except Exception:  # noqa: BLE001 - the scheduler retries after any enqueue failure.
        frappe.logger("kalkulisto_pdv").warning(
            "Falha ao enfileirar o comprovante do PDV", exc_info=True
        )


def simulate_receipt(sale_id):
    sale = frappe.get_doc(SALE, sale_id, for_update=True)
    if sale.receipt or not sale.invoice_ref:
        return
    reais, cents = divmod(sale.total_minor, 100)
    sale.db_set(
        "receipt",
        "COMPROVANTE SIMULADO — SEM VALOR FISCAL\n"
        f"Empresa: {sale.company}\n"
        f"Venda: {sale.name}\n"
        f"Fatura: {sale.invoice_ref}\n"
        f"Total: R$ {reais},{cents:02d}\n"
        "Pagamento: Dinheiro\n",
    )


def process_pending_sales():
    names = frappe.get_all(
        SALE,
        filters={"receipt": ["is", "not set"], "invoice_ref": ["is", "set"]},
        order_by="creation asc",
        page_length=100,
        pluck="name",
    )
    for name in names:
        simulate_receipt(name)
