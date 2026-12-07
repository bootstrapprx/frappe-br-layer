"""Controller for Achado de Auditoria (generated from Odoo model audit.finding).

Original addon: br_audit_apt
Every method listed in PARITY.md must be reviewed before production use.
"""

import frappe
from frappe import _
from frappe.model.document import Document


class AchadoDeAuditoria(Document):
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
    def action_confirm(self):
        """Confirmar: * -> confirmed."""
        self.transition_state("confirmed", allowed='*')

    @frappe.whitelist()
    def action_to_management_letter(self):
        """Management Letter: * -> management_letter."""
        self.transition_state("management_letter", allowed='*')

    @frappe.whitelist()
    def action_resolve(self):
        """Resolver: * -> resolved."""
        self.transition_state("resolved", allowed='*')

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

globals()['AchadodeAuditoria'] = AchadoDeAuditoria
