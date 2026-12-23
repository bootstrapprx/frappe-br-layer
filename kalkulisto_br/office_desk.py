"""Carteira do Desk. Todas as alterações passam pelas permissões e pelos controllers."""

import frappe
from frappe.utils import today

from kalkulisto_br.office import COMPETENCE, REQUEST
from kalkulisto_br.office_lifecycle import TEAM, check_period, summarize


def _authorize():
    if not TEAM.intersection(frappe.get_roles()):
        frappe.throw("Acesso restrito à equipe do escritório.", frappe.PermissionError)


def _period(value):
    try:
        check_period(value)
    except ValueError:
        frappe.throw("Informe a competência no formato AAAA-MM.")
    return value


@frappe.whitelist(methods=["POST"])
def portfolio(period=None):
    _authorize()
    period = _period(period or today()[:7])
    common = ["name", "modified", "responsavel", "prazo", "estado", "empresa"]
    services = frappe.get_list(
        REQUEST, fields=common + [
            "cliente", "empresa_contabil", "etapa", "tipo_servico", "periodicidade",
            "inicio_do_atendimento", "proxima_acao", "solicitante", "descricao",
        ],
        order_by="modified desc, name asc", limit_page_length=0,
    )
    # O texto livre do pedido pode incluir informações pessoais e anexos descritos pelo cliente.
    for row in services:
        description = row.pop("descricao", "") or ""
        if not row.get("tipo_servico"):
            row["tipo_servico"] = description.partition(" — ")[0].partition("\n")[0][:90]
    periods = frappe.get_list(
        COMPETENCE, filters={"competencia": period}, fields=common + [
            "competencia", "solicitacao", "tipo_entrega",
        ],
        order_by="modified desc, name asc", limit_page_length=0,
    )
    return {**summarize(services, periods), "today": today(), "period": period}


def _selected(rows):
    if isinstance(rows, str):
        rows = frappe.parse_json(rows)
    if not isinstance(rows, list) or not 1 <= len(rows) <= 100:
        frappe.throw("Selecione entre 1 e 100 registros.")
    names = set()
    for item in rows:
        if not isinstance(item, dict) or not isinstance(item.get("name"), str) or not item.get("modified"):
            frappe.throw("Seleção inválida. Atualize a carteira.")
        if item["name"] in names:
            frappe.throw("Seleção repetida.")
        names.add(item["name"])
    return sorted(rows, key=lambda row: row["name"])


def _open_period(service, period):
    if service.etapa != "Em execução":
        frappe.throw("Abra competências somente para serviços em execução.")
    if not service.inicio_do_atendimento or period < str(service.inicio_do_atendimento)[:7]:
        frappe.throw("Confira o início do atendimento antes de abrir a competência.")
    key = f"{service.name}-{period}"
    if frappe.db.exists(COMPETENCE, key):
        return False
    frappe.get_doc({
        "doctype": COMPETENCE, "chave": key, "solicitacao": service.name,
        "empresa": service.empresa, "competencia": period, "responsavel": service.responsavel,
    }).insert()
    return True


@frappe.whitelist(methods=["POST"])
def update_rows(rows, action, kind="services", value=None, reason=None):
    _authorize()
    doctype = {"services": REQUEST, "periods": COMPETENCE}.get(kind)
    if not doctype or action not in ("assign", "deadline", "stage", "open_period", "link"):
        frappe.throw("Operação indisponível.")
    if action in ("open_period", "link") and kind != "services":
        frappe.throw("Selecione serviços para esta ação.")
    if not isinstance(value, str) or not value.strip():
        frappe.throw("Informe o novo valor.")
    if reason is not None and not isinstance(reason, str):
        frappe.throw("Informe um motivo válido.")
    if action == "assign" and not frappe.db.exists("User", {"name": value, "enabled": 1, "user_type": "System User"}):
        frappe.throw("Selecione um usuário ativo do escritório.")
    if action == "deadline" and str(frappe.utils.getdate(value)) != value:
        frappe.throw("Informe uma data válida.")
    if action == "open_period":
        _period(value)
    selected = _selected(rows)
    changed = 0
    for row in selected:
        doc = frappe.get_doc(doctype, row["name"], for_update=True)
        doc.check_permission("write")
        if str(doc.modified) != row["modified"]:
            frappe.throw("A seleção mudou. Atualize a carteira e confira os registros antes de continuar.")
        if action == "open_period":
            changed += int(_open_period(doc, value))
            continue
        if action == "link":
            if doc.cliente:
                frappe.throw("Um serviço selecionado já tem cliente. Confira os vínculos.")
            doc.cliente = value
        elif action == "assign":
            doc.responsavel = value
        elif action == "deadline":
            doc.prazo = value
        elif kind == "services":
            doc.etapa = value
            doc.motivo = reason
        else:
            doc.estado = value
        doc.save()
        changed += 1
    return {"changed": changed, "existing": len(selected) - changed}
