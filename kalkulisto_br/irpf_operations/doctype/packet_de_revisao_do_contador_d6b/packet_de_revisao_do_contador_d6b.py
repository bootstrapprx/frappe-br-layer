"""Controller for Packet de revisao do contador D6b (generated from Odoo model irpf.review.packet).

Original addon: br_irpf_workflow
Every method listed in PARITY.md must be reviewed before production use.
"""

import frappe
from frappe import _
from frappe.model.document import Document


class PacketDeRevisaoDoContadorD6b(Document):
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
    def action_submit_for_review(self):
        """Entregar para revisao: * -> entregue_revisao."""
        self.transition_state("entregue_revisao", allowed='*')

    @frappe.whitelist()
    def action_approve(self):
        """Aprovar: * -> aprovado."""
        self.transition_state("aprovado", allowed='*')

    @frappe.whitelist()
    def action_return(self):
        """Devolver: * -> devolvido."""
        self.transition_state("devolvido", allowed='*')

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

globals()['PacketderevisaodocontadorD6b'] = PacketDeRevisaoDoContadorD6b
