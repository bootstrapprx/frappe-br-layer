"""Controller for Risco de Auditoria ISA 315 (generated from Odoo model audit.risk).

Original addon: br_audit_apt_risk
Every method listed in PARITY.md must be reviewed before production use.
"""

import frappe
from frappe import _
from frappe.model.document import Document


class RiscoDeAuditoriaISA315(Document):
    # --- lifecycle -----------------------------------------------------
    def validate(self):
        self.run_odoo_validations()

    def run_odoo_validations(self):
        pass

    # --- validations ported from Odoo ----------------------------------
        pass


    # --- computed fields -----------------------------------------------
    def _compute_score(self):
        """TODO(port): computes `score` in Odoo (see PARITY.md)."""
        return None


    # --- state machine -------------------------------------------------
    @frappe.whitelist()
    def action_mitigate(self):
        """Mitigar: * -> mitigated."""
        self.transition_state("mitigated", allowed='*')

    @frappe.whitelist()
    def action_residual(self):
        """Risco Residual: * -> residual."""
        self.transition_state("residual", allowed='*')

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

globals()['RiscodeAuditoriaISA315'] = RiscoDeAuditoriaISA315
