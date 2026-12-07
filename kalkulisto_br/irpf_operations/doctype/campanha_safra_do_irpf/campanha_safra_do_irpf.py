"""Controller for Campanha safra do IRPF (generated from Odoo model irpf.campaign).

Original addon: br_irpf_project
Every method listed in PARITY.md must be reviewed before production use.
"""

import frappe
from frappe import _
from frappe.model.document import Document


class CampanhaSafraDoIRPF(Document):
    # --- lifecycle -----------------------------------------------------
    def validate(self):
        self.run_odoo_validations()

    def run_odoo_validations(self):
        pass

    # --- validations ported from Odoo ----------------------------------
        pass


    # --- computed fields -----------------------------------------------
    def _compute_declaracao_count(self):
        """TODO(port): computes `declaracao_count` in Odoo (see PARITY.md)."""
        return None

    def _compute_mcp_budget_consumed(self):
        """TODO(port): computes `mcp_budget_consumed` in Odoo (see PARITY.md)."""
        return None


globals()['CampanhasafradoIRPF'] = CampanhaSafraDoIRPF
