"""Controller for Apuracao de DAS (generated from Odoo model br.simples.das).

Original addon: br_simples
Every method listed in PARITY.md must be reviewed before production use.
"""

import frappe
from frappe import _
from frappe.model.document import Document


class ApuracaoDeDAS(Document):
    # --- lifecycle -----------------------------------------------------
    def validate(self):
        self.run_odoo_validations()

    def run_odoo_validations(self):
        pass

    # --- validations ported from Odoo ----------------------------------
        pass


    # --- computed fields -----------------------------------------------
    def _compute_totals(self):
        """TODO(port): computes `totals` in Odoo (see PARITY.md)."""
        return None


globals()['ApuracaodeDAS'] = ApuracaoDeDAS
