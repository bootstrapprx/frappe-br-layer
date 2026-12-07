"""Controller for Insight LM Studio da Declaracao IRPF (generated from Odoo model irpf.declaracao.insight).

Original addon: br_irpf_mcp
Every method listed in PARITY.md must be reviewed before production use.
"""

import frappe
from frappe import _
from frappe.model.document import Document


class InsightLMStudioDaDeclaracaoIRPF(Document):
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
    def action_generate_insight(self):
        """Generate Insight: * -> done."""
        self.transition_state("done", allowed='*')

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

globals()['InsightLMStudiodaDeclaracaoIRPF'] = InsightLMStudioDaDeclaracaoIRPF
