"""Controller for Endpoint SEFAZ por UF (generated from Odoo model br.nfe.endpoint).

Original addon: br_nfe
Every method listed in PARITY.md must be reviewed before production use.
"""

import frappe
from frappe import _
from frappe.model.document import Document


class EndpointSEFAZPorUF(Document):
    # --- lifecycle -----------------------------------------------------
    def validate(self):
        self.run_odoo_validations()

    def run_odoo_validations(self):
        pass

    # --- validations ported from Odoo ----------------------------------
        pass


    # --- computed fields -----------------------------------------------
        pass

globals()['EndpointSEFAZporUF'] = EndpointSEFAZPorUF
