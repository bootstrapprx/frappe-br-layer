import frappe

from kalkulisto_br.office import REQUEST
from kalkulisto_br.office_lifecycle import legacy_stage


def execute():
    # Não alterar datas, protocolos, clientes ou histórico na migração.
    for state in ("Recebida", "Aceita", "Encerrada", "Suspensa"):
        frappe.db.set_value(
            REQUEST, {"estado": state, "etapa": ["is", "not set"]},
            "etapa", legacy_stage(state), update_modified=False,
        )
