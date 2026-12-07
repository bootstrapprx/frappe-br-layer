"""Controller for Papel de Trabalho (generated from Odoo model audit.working.paper).

Original addon: br_audit_apt
Every method listed in PARITY.md must be reviewed before production use.
"""

import frappe
from frappe import _
from frappe.model.document import Document


class PapelDeTrabalho(Document):
    # --- lifecycle -----------------------------------------------------
    def validate(self):
        self.run_odoo_validations()

    def run_odoo_validations(self):
        pass

    # --- validations ported from Odoo ----------------------------------
        pass


    # --- computed fields -----------------------------------------------
    def _compute_evidence_count(self):
        """TODO(port): computes `evidence_count` in Odoo (see PARITY.md)."""
        return None


    # --- state machine -------------------------------------------------
    @frappe.whitelist()
    def action_complete(self):
        """Concluir: * -> completed."""
        self.transition_state("completed", allowed='*')

    @frappe.whitelist()
    def action_review(self):
        """Revisar: * -> reviewed."""
        self.transition_state("reviewed", allowed='*')

    @frappe.whitelist()
    def action_approve(self):
        """Aprovar: * -> approved."""
        self.transition_state("approved", allowed='*')

    @frappe.whitelist()
    def action_lock(self):
        """Bloquear (Final): * -> locked."""
        self.transition_state("locked", allowed='*')

    @frappe.whitelist()
    def action_create_revision(self):
        """Criar Revisão: * -> draft."""
        self.transition_state("draft", allowed='*')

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

globals()['PapeldeTrabalho'] = PapelDeTrabalho
