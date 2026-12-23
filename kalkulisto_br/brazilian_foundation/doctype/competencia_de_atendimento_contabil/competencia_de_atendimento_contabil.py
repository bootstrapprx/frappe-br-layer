import frappe
from frappe.model.document import Document

from kalkulisto_br.office import REQUEST
from kalkulisto_br.office_lifecycle import check_period


class CompetenciadeAtendimentoContabil(Document):
    def before_insert(self):
        if self.solicitacao and self.competencia:
            self.chave = f"{self.solicitacao}-{self.competencia}"

    def validate(self):
        if self.is_new():
            try:
                check_period(self.competencia)
            except ValueError:
                frappe.throw("Competência inválida.")
            service = frappe.get_doc(REQUEST, self.solicitacao)
            if not self.flags.ignore_permissions:
                service.check_permission("write")
            if service.etapa != "Em execução" or not service.inicio_do_atendimento:
                frappe.throw("O atendimento ainda não está em execução.")
            if self.competencia < str(service.inicio_do_atendimento)[:7]:
                frappe.throw("A competência é anterior ao início do atendimento.")
            if self.chave != f"{service.name}-{self.competencia}":
                frappe.throw("Chave de competência inválida.")
            self.empresa = service.empresa
        elif any(self.has_value_changed(key) for key in ("solicitacao", "chave", "competencia", "empresa")):
            frappe.throw("O serviço e a competência de um registro existente são fixos.")
