"""Controller for Empresa no Simples Nacional (generated from Odoo model br.simples.empresa).

Original addon: br_simples
Every method listed in PARITY.md must be reviewed before production use.
"""

import frappe
from frappe import _
from frappe.model.document import Document


class EmpresaNoSimplesNacional(Document):
    # --- lifecycle -----------------------------------------------------
    def validate(self):
        self.run_odoo_validations()

    def run_odoo_validations(self):
        pass

    # --- validations ported from Odoo ----------------------------------
        pass


    # --- computed fields -----------------------------------------------
        pass

globals()['EmpresanoSimplesNacional'] = EmpresaNoSimplesNacional
