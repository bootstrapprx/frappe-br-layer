import frappe
from frappe.model.document import Document
from frappe.utils import today

from kalkulisto_br.office_lifecycle import (
    INTERNAL_CHANGE,
    TEAM,
    legacy_stage,
    service_status,
    validate_stage,
)


class SolicitacaodeServicoContabil(Document):
    def validate(self):
        old = self.get_doc_before_save()
        previous = (old.etapa or legacy_stage(old.estado)) if old else "Recebida"
        self.etapa = self.etapa or previous
        if self.flags.from_office_bridge is not INTERNAL_CHANGE and not TEAM.intersection(frappe.get_roles()):
            if old or self.etapa != "Recebida" or self.estado not in (None, "", "Recebida"):
                frappe.throw("Operação restrita ao escritório.", frappe.PermissionError)
            for field in self.meta.fields:
                if field.permlevel and field.fieldname not in ("estado", "etapa"):
                    self.set(field.fieldname, None)

        if old and previous != "Recebida" and old.cliente and self.cliente != old.cliente:
            frappe.throw("O cliente deste histórico já está vinculado. Abra um novo serviço para outro cliente.")
        if (old and old.empresa_contabil and previous not in ("Recebida", "Em negociação")
                and old.empresa_contabil != self.empresa_contabil):
            frappe.throw("O vínculo contábil de um contrato existente não pode ser substituído.")
        for field, doctype in (("cliente", "Customer"), ("empresa_contabil", "Company")):
            ref = self.get(field)
            if ref and (not old or old.get(field) != ref):
                linked = frappe.get_doc(doctype, ref)
                if not (linked.has_permission("read") or linked.has_permission("select")):
                    frappe.throw("Acesso insuficiente ao cadastro selecionado.", frappe.PermissionError)
                if linked.get("disabled"):
                    frappe.throw("O cadastro selecionado está desativado.")
        if self.etapa == "Em execução" and previous != self.etapa and not self.inicio_do_atendimento:
            self.inicio_do_atendimento = today()
        if old and previous == self.etapa:
            start = str(self.inicio_do_atendimento or "")
            changed_start = start != str(old.inicio_do_atendimento or "")
            if self.etapa == "Em execução" and changed_start and (not start or start > today()):
                frappe.throw("Mantenha uma data de início válida para o serviço em execução.")
            if self.etapa in ("Suspensa", "Encerrada") and old.motivo and not (self.motivo or "").strip():
                frappe.throw("Mantenha o motivo da suspensão ou do encerramento.")
        try:
            validate_stage(previous, self.etapa, self.cliente, self.inicio_do_atendimento, self.motivo, today())
        except ValueError as error:
            frappe.throw(str(error))
        if self.etapa not in ("Suspensa", "Encerrada"):
            self.motivo = None
        from kalkulisto_br.office_workflow import validate_request
        validate_request(self, old)
        self.estado = service_status(self.etapa)

    def on_update(self):
        from kalkulisto_br.office_workflow import start
        start(self)
