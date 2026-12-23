import frappe
from frappe.model.document import Document

from kalkulisto_br.office_lifecycle import INTERNAL_CHANGE


class ExecucaoContabil(Document):
    def validate(self):
        if self.flags.workflow_change is not INTERNAL_CHANGE:
            frappe.throw("Use as ações da execução.", frappe.PermissionError)
