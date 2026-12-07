"""Controller for Pendencia operacional do IRPF (generated from Odoo model irpf.pendencia).

Original addon: br_irpf_workflow
Every method listed in PARITY.md must be reviewed before production use.
"""

import frappe
from frappe import _
from frappe.model.document import Document


class PendenciaOperacionalDoIRPF(Document):
    # --- lifecycle -----------------------------------------------------
    def validate(self):
        self.run_odoo_validations()

    def run_odoo_validations(self):
        pass

    # --- validations ported from Odoo ----------------------------------
        pass


    # --- computed fields -----------------------------------------------
    def _compute_is_blocker(self):
        """TODO(port): computes `is_blocker` in Odoo (see PARITY.md)."""
        return None


    # --- state machine -------------------------------------------------
    @frappe.whitelist()
    def action_resolve(self):
        """Marcar resolvida: * -> resolvida."""
        self.transition_state("resolvida", allowed='*')

    @frappe.whitelist()
    def action_discard(self):
        """Descartar: * -> descartada."""
        self.transition_state("descartada", allowed='*')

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

globals()['PendenciaoperacionaldoIRPF'] = PendenciaOperacionalDoIRPF
