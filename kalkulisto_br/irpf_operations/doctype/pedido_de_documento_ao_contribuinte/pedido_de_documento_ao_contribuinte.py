"""Controller for Pedido de documento ao contribuinte (generated from Odoo model irpf.document.request).

Original addon: br_irpf_workflow
Every method listed in PARITY.md must be reviewed before production use.
"""

import frappe
from frappe import _
from frappe.model.document import Document


class PedidoDeDocumentoAoContribuinte(Document):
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
    def action_mark_sent(self):
        """Marcar enviado: * -> enviado."""
        self.transition_state("enviado", allowed='*')

    @frappe.whitelist()
    def action_mark_received(self):
        """Marcar recebido: * -> recebido."""
        self.transition_state("recebido", allowed='*')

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

globals()['Pedidodedocumentoaocontribuinte'] = PedidoDeDocumentoAoContribuinte
