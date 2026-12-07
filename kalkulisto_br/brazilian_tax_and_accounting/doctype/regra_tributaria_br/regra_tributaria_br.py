"""Controller for Regra Tributaria BR (generated from Odoo model br.tax.rule).

Original addon: br_tax_engine
Every method listed in PARITY.md must be reviewed before production use.
"""

import frappe
from frappe import _
from frappe.model.document import Document


class RegraTributariaBR(Document):
    # --- lifecycle -----------------------------------------------------
    def validate(self):
        self.run_odoo_validations()

    def run_odoo_validations(self):
        self._check_overlap()

    # --- validations ported from Odoo ----------------------------------
    def _check_overlap(self):
        """TODO(port): Odoo constraint, see PARITY.md."""
        return None


    # --- computed fields -----------------------------------------------
        pass
