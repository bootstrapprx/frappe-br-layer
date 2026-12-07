"""Controller for Procedimento de Auditoria (generated from Odoo model audit.procedure).

Original addon: br_audit_apt_risk
Every method listed in PARITY.md must be reviewed before production use.
"""

import frappe
from frappe import _
from frappe.model.document import Document


class ProcedimentoDeAuditoria(Document):
    # --- lifecycle -----------------------------------------------------
    def validate(self):
        self.run_odoo_validations()

    def run_odoo_validations(self):
        pass

    # --- validations ported from Odoo ----------------------------------
        pass


    # --- computed fields -----------------------------------------------
        pass

    # --- state machine -------------------------------------------------
    @frappe.whitelist()
    def action_start(self):
        """Iniciar Execução: * -> in_progress."""
        self.transition_state("in_progress", allowed='*')

    @frappe.whitelist()
    def action_complete(self):
        """Concluir: * -> completed."""
        self.transition_state("completed", allowed='*')

    @frappe.whitelist()
    def action_na(self):
        """N/A: * -> not_applicable."""
        self.transition_state("not_applicable", allowed='*')

    def transition_state(self, target, allowed=None):
        current = self.get("state")
        if allowed and allowed != "*":
            allowed_states = set(allowed.split(","))
            if current not in allowed_states:
                frappe.throw(
                    _("Transicao invalida: {0} -> {1}.").format(current, target)
                )
        self.state = target
        self.save()
        return target

globals()['ProcedimentodeAuditoria'] = ProcedimentoDeAuditoria
