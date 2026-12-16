"""Replay synthetic SaaS billing events against an isolated accounting company."""
import re
from decimal import Decimal


def replay_event(event_id, kind, customer, amount_minor=None, invoice_event=None):
    import frappe

    config = frappe.conf.get("kalkulisto_saas_billing_hml")
    if not isinstance(config, dict) or not config.get("company"):
        raise frappe.PermissionError("Integração de cobrança de homologação desabilitada.")
    if not isinstance(event_id, str) or not re.fullmatch(r"sim-[a-z0-9-]{1,90}", event_id):
        raise ValueError("Use um identificador sintético iniciado por sim-.")

    if kind == "invoice":
        if type(amount_minor) is not int or not 0 < amount_minor <= 100_000_000:
            raise ValueError("Informe um valor sintético positivo em centavos.")
        return create_invoice(config, event_id, customer, amount_minor)
    if kind == "payment":
        if not isinstance(invoice_event, str) or not re.fullmatch(r"sim-[a-z0-9-]{1,90}", invoice_event):
            raise ValueError("Informe o evento sintético da fatura.")
        return create_payment(config, event_id, customer, invoice_event)
    raise ValueError("Evento sintético desconhecido.")


def create_invoice(config, event_id, customer, amount_minor):
    import frappe

    existing = frappe.db.get_value("Sales Invoice", {"kalkulisto_pilot_event": event_id},
                                   ["name", "customer", "company", "grand_total", "docstatus"], as_dict=True)
    if existing:
        if (existing.customer != customer or existing.company != config["company"] or existing.docstatus != 1
                or Decimal(str(existing.grand_total)) * 100 != amount_minor):
            raise ValueError("O evento já está vinculado a outra fatura.")
        return existing.name

    invoice = frappe.get_doc({
        "doctype": "Sales Invoice", "customer": customer, "company": config["company"],
        "currency": "BRL", "kalkulisto_pilot_event": event_id,
        "items": [{
            "item_code": config["service_item"], "qty": 1, "rate": str(Decimal(amount_minor) / 100),
            "income_account": config["income_account"], "cost_center": config["cost_center"],
        }],
    })
    invoice.insert()
    if Decimal(str(invoice.grand_total)) * 100 != amount_minor:
        raise ValueError("O modelo de homologação alterou o valor do evento.")
    invoice.submit()
    return invoice.name


def create_payment(config, event_id, customer, invoice_event):
    import frappe
    from erpnext.accounts.doctype.payment_entry.payment_entry import get_payment_entry

    invoice = frappe.db.get_value("Sales Invoice", {
        "kalkulisto_pilot_event": invoice_event, "customer": customer, "company": config["company"], "docstatus": 1,
    }, "name")
    if not invoice:
        raise ValueError("A fatura de homologação não está disponível.")

    existing = frappe.db.get_value("Payment Entry", {"kalkulisto_pilot_event": event_id}, "name")
    if existing:
        payment = frappe.get_doc("Payment Entry", existing)
        if (payment.company != config["company"] or payment.party != customer or payment.docstatus != 1
                or not any(row.reference_doctype == "Sales Invoice" and row.reference_name == invoice
                           for row in payment.references)):
            raise ValueError("O evento já está vinculado a outro recebimento.")
        return payment.name

    payment = get_payment_entry("Sales Invoice", invoice, bank_account=config["receipt_account"])
    payment.kalkulisto_pilot_event = event_id
    payment.cost_center = config["cost_center"]
    payment.reference_no = event_id
    from frappe.utils import nowdate

    payment.reference_date = nowdate()
    payment.insert()
    payment.submit()
    return payment.name
