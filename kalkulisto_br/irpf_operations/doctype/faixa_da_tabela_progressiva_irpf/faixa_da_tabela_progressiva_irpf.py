"""Controller for Faixa da Tabela Progressiva IRPF (generated from Odoo model irpf.tax.rule.bracket).

Original addon: br_irpf
Every method listed in PARITY.md must be reviewed before production use.
"""

import frappe
from frappe import _
from frappe.model.document import Document


class FaixaDaTabelaProgressivaIRPF(Document):
    # --- lifecycle -----------------------------------------------------
    def validate(self):
        self.run_odoo_validations()

    def run_odoo_validations(self):
        self._check_upper_limit()

    # --- validations ported from Odoo ----------------------------------
    def _check_upper_limit(self):
        """TODO(port): Odoo constraint, see PARITY.md."""
        return None


    # --- computed fields -----------------------------------------------
    def _compute_upper_limit_effective(self):
        """TODO(port): computes `upper_limit_effective` in Odoo (see PARITY.md)."""
        return None


globals()['FaixadaTabelaProgressivaIRPF'] = FaixaDaTabelaProgressivaIRPF
