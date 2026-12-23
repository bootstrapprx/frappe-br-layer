import frappe
from frappe.model.document import Document

from kalkulisto_br.office_catalog import APPROVAL, TEMPLATE, questions


class RoteiroContabil(Document):
    def validate(self):
        questions(self.perguntas)
        kinds = [step.tipo for step in self.etapas]
        if (
            not kinds
            or kinds[0] != "Trabalho"
            or kinds[-1] != "Entrega"
            or kinds.count("Entrega") != 1
            or kinds.count("Revisão") != 1
            or kinds.count("Prévia") > 1
            or (
                "Prévia" in kinds
                and kinds.index("Prévia") != kinds.index("Revisão") + 1
            )
            or (self.servico in APPROVAL and "Prévia" not in kinds)
        ):
            frappe.throw(
                "Use trabalho, revisão, prévia quando exigida e entrega final, nessa ordem."
            )
        if self.versao < 1 or (
            not self.is_new()
            and any(self.has_value_changed(k) for k in ("servico", "versao"))
        ):
            frappe.throw("Crie uma nova versão do roteiro.")

    def before_submit(self):
        if frappe.db.exists(
            TEMPLATE,
            {"servico": self.servico, "docstatus": 1, "versao": [">=", self.versao]},
        ):
            frappe.throw("Publique um número de versão superior ao atual.")

    def before_cancel(self):
        frappe.throw("Preserve o histórico publicando uma nova versão.")
