import frappe
from frappe.model.document import get_controller
from frappe.tests.utils import FrappeTestCase


APP_MODULES = {
    "Audit APT",
    "Brazilian Fiscal Compliance",
    "Brazilian Fiscal Documents",
    "Brazilian Foundation",
    "Brazilian HR Compliance",
    "Brazilian Tax and Accounting",
    "IRPF Automation",
    "IRPF Documents",
    "IRPF Operations",
}


class TestDoctypeControllerImports(FrappeTestCase):
    def test_all_app_doctype_controllers_import(self):
        doctypes = frappe.get_all(
            "DocType",
            filters={"module": ["in", sorted(APP_MODULES)], "custom": 0},
            pluck="name",
        )
        self.assertTrue(doctypes)
        for doctype in doctypes:
            with self.subTest(doctype=doctype):
                controller = get_controller(doctype)
                self.assertTrue(controller)
