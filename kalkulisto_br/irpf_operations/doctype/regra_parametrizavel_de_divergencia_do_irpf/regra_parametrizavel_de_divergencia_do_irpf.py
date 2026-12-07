"""Controller for Regra parametrizavel de divergencia do IRPF (generated from Odoo model irpf.divergence.rule).

Original addon: br_irpf_workflow
Every method listed in PARITY.md must be reviewed before production use.
"""

import frappe
from frappe import _
from frappe.model.document import Document


class RegraParametrizavelDeDivergenciaDoIRPF(Document):
    # --- lifecycle -----------------------------------------------------
    def validate(self):
        self.run_odoo_validations()

    def run_odoo_validations(self):
        self._check_domain()

    # --- validations ported from Odoo ----------------------------------
    def _check_domain(self):
        """TODO(port): Odoo constraint, see PARITY.md."""
        return None


    # --- computed fields -----------------------------------------------
        pass

globals()['RegraparametrizaveldedivergenciadoIRPF'] = RegraParametrizavelDeDivergenciaDoIRPF
