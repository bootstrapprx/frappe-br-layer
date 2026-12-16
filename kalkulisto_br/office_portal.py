import base64
import binascii

import frappe
from frappe.utils.file_manager import save_file

from kalkulisto_br.office import COMPETENCE, REQUEST

ROLE = "Kalkulisto Office Bridge"
MAX_PDF = 2 * 1024 * 1024


def client(ref):
    if ROLE not in frappe.get_roles():
        raise frappe.PermissionError
    record = frappe.db.get_value(REQUEST, {"name": ref, "estado": "Aceita"}, "name")
    if not record:
        raise frappe.DoesNotExistError
    return record


def competence(ref, name):
    if not frappe.db.exists(COMPETENCE, {"name": name, "solicitacao": client(ref)}):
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
def list_competences(ref, allow_payroll=False):
    root = client(ref)
    rows = frappe.get_all(COMPETENCE, filters={"solicitacao": root},
                          fields=["name", "competencia", "estado", "arquivo_publicado", "tipo_entrega"],
                          order_by="competencia desc", limit=100)
    return [{
        "id": row.name, "period": row.competencia, "status": row.estado,
        "downloadAvailable": bool(published_file(row, allow_payroll is True)),
    } for row in rows]


@frappe.whitelist(methods=["POST"])
def upload_document(ref, name, content):
    row = competence(ref, name)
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
def download_document(ref, name, allow_payroll=False):
    row = competence(ref, name)
    file_id = published_file(row, allow_payroll is True)
    if not file_id:
        raise frappe.DoesNotExistError
    data = frappe.get_doc("File", file_id).get_content()
    if not isinstance(data, bytes) or len(data) > MAX_PDF or not data.startswith(b"%PDF-"):
        frappe.throw("O documento publicado deve ser um PDF de até 2 MiB.")
    return {"content": base64.b64encode(data).decode("ascii"), "filename": f"documento-{row.competencia}.pdf"}
