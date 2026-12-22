import base64
import binascii

import frappe
from frappe.utils.file_manager import save_file

from kalkulisto_br.office import COMPETENCE, REQUEST

ROLE = "Kalkulisto Office Bridge"
INTAKE_ROLE = "Kalkulisto Office Intake"
MAX_PDF = 2 * 1024 * 1024
CONTRACT_SCHEMA_VERSION = 1
OFFICE_SITE_ROLE = "office"


def attest_office_site(office_id=None, site_id=None, purpose="commercial"):
    if purpose not in ("commercial", "intake"):
        raise frappe.PermissionError("Finalidade inválida para o site comercial.")
    if frappe.session.user in ("Guest", "Administrator"):
        raise frappe.PermissionError("Usuário técnico inválido para o portal do escritório.")

    finance_conf = frappe._dict(frappe.conf.get("kalkulisto_finance") or {})
    if (
        finance_conf.get("site_role") == "operational"
        and frappe.conf.get("kalkulisto_site_role") != OFFICE_SITE_ROLE
    ):
        raise frappe.PermissionError(
            "Site operacional não pode atender endpoints comerciais do escritório."
        )

    required_role = ROLE if purpose == "commercial" else INTAKE_ROLE
    if required_role not in frappe.get_roles():
        raise frappe.PermissionError("Papel de integração do escritório ausente.")

    office_conf = frappe._dict(frappe.conf.get("kalkulisto_office") or {})
    if office_conf or office_id is not None or site_id is not None:
        if not office_conf:
            raise frappe.PermissionError("Configuração kalkulisto_office ausente neste site.")
        if office_conf.get("enabled") is False:
            raise frappe.ValidationError("Integração comercial desativada neste site.")
        if office_conf.get("site_role") != OFFICE_SITE_ROLE:
            raise frappe.PermissionError("Papel comercial explícito obrigatório neste site.")
        if office_conf.get("site_name") != frappe.local.site:
            raise frappe.PermissionError("Nome do site comercial diverge da configuração.")
        if office_id is not None and office_conf.get("office_id") != office_id:
            raise frappe.PermissionError("Escritório informado diverge do site comercial.")
        if site_id is not None and office_conf.get("site_id") != site_id:
            raise frappe.PermissionError("site_id informado diverge do site comercial.")
        expected_user = (
            office_conf.get("bridge_user")
            if purpose == "commercial"
            else office_conf.get("intake_user")
        )
        if expected_user and frappe.session.user != expected_user:
            raise frappe.PermissionError("Conta de integração do escritório inválida.")
    return office_conf


@frappe.whitelist(methods=["POST"])
def identity(officeId, siteId, purpose="commercial"):
    office_conf = attest_office_site(office_id=officeId, site_id=siteId, purpose=purpose)
    return {
        "schemaVersion": CONTRACT_SCHEMA_VERSION,
        "officeId": office_conf.office_id,
        "siteId": office_conf.site_id,
        "siteName": office_conf.site_name,
        "siteRole": OFFICE_SITE_ROLE,
        "purpose": purpose,
        "integrationUser": frappe.session.user,
        "capabilities": {
            "officePortal": True,
        },
    }


@frappe.whitelist(methods=["POST"])
def list_service_requests(offset=0, limit=100, reference=None, office_id=None, site_id=None):
    """Fila do escritório. A conta de entrada continua restrita à criação."""
    attest_office_site(office_id=office_id, site_id=site_id, purpose="commercial")
    if reference is not None and (not isinstance(reference, str) or not reference.strip()):
        raise frappe.ValidationError("Referência inválida.")
    filters = {"estado": ["in", ["Recebida", "Aceita"]]}
    if reference:
        filters["name"] = reference
    rows = frappe.get_all(
        REQUEST,
        filters=filters,
        fields=["name", "empresa", "solicitante", "email", "periodicidade", "estado", "creation"],
        order_by="creation desc, name desc",
        start=max(0, int(offset)),
        limit=1 if reference else min(101, max(1, int(limit))),
    )
    for row in rows:
        local, _, domain = (row.pop("email", "") or "").partition("@")
        row["emailMasked"] = f"{local[:1]}***@{domain}" if domain else ""
    return rows


@frappe.whitelist(methods=["POST"])
def sync_client_account(portal_account_id, kind, display_name, legal_name=None, tax_id=None,
                        office_id=None, site_id=None):
    """A referência legada de atendimento não identifica o cliente comercial."""
    attest_office_site(office_id=office_id, site_id=site_id, purpose="commercial")
    name = (legal_name or display_name or "").strip()[:140]
    if not portal_account_id or not name or kind not in ("pf", "pj"):
        raise frappe.ValidationError("Confira os dados do cliente.")
    customer_type = "Individual" if kind == "pf" else "Company"
    if tax_id:
        if not isinstance(tax_id, str) or not tax_id.isascii() or not tax_id.isdigit() or len(tax_id) != (11 if kind == "pf" else 14):
            raise frappe.ValidationError("Confira o CPF ou CNPJ.")
        formatted = (
            f"{tax_id[:3]}.{tax_id[3:6]}.{tax_id[6:9]}-{tax_id[9:]}"
            if kind == "pf"
            else f"{tax_id[:2]}.{tax_id[2:5]}.{tax_id[5:8]}/{tax_id[8:12]}-{tax_id[12:]}"
        )
        matches = frappe.get_list(
            "Customer", filters={"tax_id": ["in", [tax_id, formatted]]},
            fields=["name", "customer_type"], limit=2,
        )
        if matches:
            if len(matches) != 1 or matches[0].customer_type != customer_type:
                raise frappe.ValidationError("Confira os cadastros comerciais para este documento.")
            return {"customer_ref": matches[0].name}
    if frappe.get_list("Customer", filters={"customer_name": name}, fields=["name"], limit=1):
        raise frappe.ValidationError("Confira o documento do cliente de mesmo nome.")
    customer = frappe.get_doc({
        "doctype": "Customer", "customer_name": name, "customer_type": customer_type,
        "tax_id": tax_id or "",
    })
    customer.insert()
    return {"customer_ref": customer.name}


def client(ref, *, office_id=None, site_id=None, request_ref=None):
    attest_office_site(office_id=office_id, site_id=site_id, purpose="commercial")
    target = request_ref or ref
    record = frappe.db.get_value(REQUEST, {"name": target, "estado": "Aceita"}, "name")
    if not record:
        raise frappe.DoesNotExistError
    return record


def competence(ref, name, *, office_id=None, site_id=None, request_ref=None):
    root = client(ref, office_id=office_id, site_id=site_id, request_ref=request_ref)
    if not frappe.db.exists(COMPETENCE, {"name": name, "solicitacao": root}):
        raise frappe.DoesNotExistError
    return frappe.get_doc(COMPETENCE, name)


def published_file(row, allow_payroll):
    if row.estado != "Concluída" or not row.arquivo_publicado:
        return None
    if row.tipo_entrega == "Folha" and not allow_payroll:
        return None
    return frappe.db.get_value("File", {
        "file_url": row.arquivo_publicado, "is_private": 1,
        "attached_to_doctype": COMPETENCE, "attached_to_name": row.name,
    }, "name")


@frappe.whitelist(methods=["POST"])
def list_competences(ref, allow_payroll=False, request_ref=None, office_id=None, site_id=None):
    root = client(ref, office_id=office_id, site_id=site_id, request_ref=request_ref)
    rows = frappe.get_all(COMPETENCE, filters={"solicitacao": root},
                          fields=["name", "competencia", "estado", "arquivo_publicado", "tipo_entrega"],
                          order_by="competencia desc", limit=100)
    return [{
        "id": row.name, "period": row.competencia, "status": row.estado,
        "downloadAvailable": bool(published_file(row, allow_payroll is True)),
    } for row in rows]


@frappe.whitelist(methods=["POST"])
def upload_document(ref, name, content, request_ref=None, office_id=None, site_id=None):
    row = competence(ref, name, office_id=office_id, site_id=site_id, request_ref=request_ref)
    if row.estado == "Concluída":
        frappe.throw("Esta competência foi concluída.")
    if len(content) > 4 * ((MAX_PDF + 2) // 3):
        frappe.throw("O documento excede o limite.")
    try:
        data = base64.b64decode(content, validate=True)
    except (ValueError, binascii.Error):
        frappe.throw("Documento inválido.")
    if len(data) > MAX_PDF or not data.startswith(b"%PDF-"):
        frappe.throw("Envie um PDF válido de até 2 MiB.")
    save_file("Documento enviado pelo portal.pdf", data, COMPETENCE, row.name, is_private=1)
    return {"received": True}


@frappe.whitelist(methods=["POST"])
def download_document(ref, name, allow_payroll=False, request_ref=None, office_id=None, site_id=None):
    row = competence(ref, name, office_id=office_id, site_id=site_id, request_ref=request_ref)
    file_id = published_file(row, allow_payroll is True)
    if not file_id:
        raise frappe.DoesNotExistError
    data = frappe.get_doc("File", file_id).get_content()
    if not isinstance(data, bytes) or len(data) > MAX_PDF or not data.startswith(b"%PDF-"):
        frappe.throw("O documento publicado deve ser um PDF de até 2 MiB.")
    return {"content": base64.b64encode(data).decode("ascii"), "filename": f"documento-{row.competencia}.pdf"}
