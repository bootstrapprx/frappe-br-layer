"""Controller for Declaracao IRPF (generated from Odoo model irpf.declaracao).

Original addon: br_irpf
Every method listed in PARITY.md must be reviewed before production use.
"""

import frappe
from frappe import _
from frappe.model.document import Document


class DeclaracaoIRPF(Document):
    # --- lifecycle -----------------------------------------------------
    def validate(self):
        self.run_odoo_validations()

    def run_odoo_validations(self):
        self._check_cpf_formato()

    # --- validations ported from Odoo ----------------------------------
    def _check_cpf_formato(self):
        """TODO(port): Odoo constraint, see PARITY.md."""
        return None


    # --- computed fields -----------------------------------------------
    def _compute_partner_context(self):
        """TODO(port): computes `partner_context` in Odoo (see PARITY.md)."""
        return None

    def _compute_display_name_computed(self):
        """TODO(port): computes `display_name_computed` in Odoo (see PARITY.md)."""
        return None

    def _compute_exercicio(self):
        """TODO(port): computes `exercicio` in Odoo (see PARITY.md)."""
        return None

    def _compute_tax_context_summary(self):
        """TODO(port): computes `tax_context_summary` in Odoo (see PARITY.md)."""
        return None

    def _compute_totais(self):
        """TODO(port): computes `totais` in Odoo (see PARITY.md)."""
        return None

    def _compute_calculo_efetivo(self):
        """TODO(port): computes `calculo_efetivo` in Odoo (see PARITY.md)."""
        return None

    def _compute_calculo_ir(self):
        """TODO(port): computes `calculo_ir` in Odoo (see PARITY.md)."""
        return None

    def _compute_historical_comparison(self):
        """TODO(port): computes `historical_comparison` in Odoo (see PARITY.md)."""
        return None

    def _compute_checklist_status(self):
        """TODO(port): computes `checklist_status` in Odoo (see PARITY.md)."""
        return None


    # --- state machine -------------------------------------------------
    @frappe.whitelist()
    def action_iniciar_revisao(self):
        """Iniciar Revisao: * -> em_revisao."""
        self.transition_state("em_revisao", allowed='*')

    @frappe.whitelist()
    def action_marcar_pronta(self):
        """Marcar como Pronta: * -> pronta."""
        self.transition_state("pronta", allowed='*')

    @frappe.whitelist()
    def action_registrar_entrega(self):
        """Registrar Entrega: * -> entregue."""
        self.transition_state("entregue", allowed='*')

    @frappe.whitelist()
    def action_voltar_rascunho(self):
        """Voltar a Rascunho: * -> rascunho."""
        self.transition_state("rascunho", allowed='*')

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
