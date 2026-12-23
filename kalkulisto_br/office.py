from datetime import date

REQUEST = "Solicitacao de Servico Contabil"
COMPETENCE = "Competencia de Atendimento Contabil"


def accepted_monthly_requests(today):
    import frappe

    return frappe.get_all(
        REQUEST,
        filters={"estado": "Aceita", "etapa": "Em execução", "periodicidade": "Mensal", "inicio_do_atendimento": ["<=", today]},
        fields=["name", "empresa", "responsavel"],
    )


def insert_competence(values):
    import frappe

    # The site scheduler can retry or overlap. The primary key represents the service and month.
    frappe.get_doc({"doctype": COMPETENCE, **values}).insert(
        ignore_permissions=True, ignore_if_duplicate=True
    )


def open_monthly_competences(today=None):
    if today is None:
        from frappe.utils import nowdate

        today = nowdate()
    day = date.fromisoformat(today)
    month = day.strftime("%Y-%m")
    for request in accepted_monthly_requests(day.isoformat()):
        insert_competence({
            "chave": f"{request['name']}-{month}",
            "solicitacao": request["name"],
            "empresa": request["empresa"],
            "competencia": month,
            "responsavel": request.get("responsavel"),
        })
