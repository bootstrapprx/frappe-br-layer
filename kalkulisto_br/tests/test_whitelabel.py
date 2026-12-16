from unittest import TestCase
from unittest.mock import patch

from kalkulisto_br import hooks, whitelabel


class TestWhitelabel(TestCase):
    def setUp(self):
        self.settings = {
            "Website Settings": {"app_name": "Frappe", "home_page": "portal"},
            "Navbar Settings": {},
            "System Settings": {"app_name": "ERPNext"},
            "Whitelabel Setting": {},
        }
        frappe_patch = patch.object(whitelabel, "frappe")
        cache_patch = patch.object(whitelabel, "clear_website_cache")
        self.frappe = frappe_patch.start()
        self.clear_website_cache = cache_patch.start()
        self.addCleanup(frappe_patch.stop)
        self.addCleanup(cache_patch.stop)
        self.frappe.get_installed_apps.return_value = ["frappe", "erpnext", "kalkulisto_br"]
        self.frappe.get_single.side_effect = self.settings.__getitem__
        self.frappe.db.set_single_value.side_effect = (
            lambda doctype, values: self.settings[doctype].update(values)
        )

    def test_install_and_migrate_brand_the_native_settings_without_the_addon(self):
        method = "kalkulisto_br.whitelabel.apply_whitelabel"
        self.assertIn(method, hooks.after_install)
        self.assertIn(method, hooks.after_migrate)

        updated = whitelabel.apply_whitelabel()
        self.assertEqual(set(updated), {"Website Settings", "Navbar Settings", "System Settings"})
        website = self.settings["Website Settings"]
        self.assertEqual(website["app_name"], "Kalkulisto")
        self.assertEqual(website["home_page"], "portal")
        self.assertEqual(website["favicon"], hooks.app_logo_url)
        self.assertEqual(self.settings["Navbar Settings"]["app_logo"], hooks.app_logo_url)
        self.assertEqual(self.settings["System Settings"]["app_name"], "Kalkulisto")
        self.assertEqual(whitelabel.apply_whitelabel(), [])
        self.clear_website_cache.assert_called_once()

    def test_syncs_the_addon_without_replacing_site_customizations(self):
        self.frappe.get_installed_apps.return_value.append("whitelabel")
        self.settings["Whitelabel Setting"].update(
            application_logo="/files/identidade.svg",
            whitelabel_app_name="Portal & Contabilidade",
            disable_new_update_popup=0,
        )
        website = self.settings["Website Settings"]
        website.update(title_prefix="Portal Fiscal", favicon="/files/icone.svg")

        whitelabel.apply_whitelabel()
        self.assertEqual(website["app_name"], "Portal & Contabilidade")
        self.assertEqual(website["app_logo"], "/files/identidade.svg")
        self.assertEqual(website["title_prefix"], "Portal Fiscal")
        self.assertEqual(website["favicon"], "/files/icone.svg")
        self.assertIn("Portal &amp; Contabilidade", website["brand_html"])
        self.assertEqual(self.settings["Whitelabel Setting"]["disable_new_update_popup"], 0)

        self.settings["Whitelabel Setting"].pop("application_logo")
        self.assertEqual(whitelabel.apply_whitelabel(), ["Whitelabel Setting"])
        self.assertEqual(self.settings["Whitelabel Setting"]["application_logo"], "/files/identidade.svg")

    def test_website_context_uses_site_name_and_preserves_custom_page_name(self):
        self.frappe.get_website_settings.return_value = "Portal Fiscal"
        context = {"app_name": "Frappe"}
        whitelabel.update_website_context(context)
        self.assertEqual(context["app_name"], "Portal Fiscal")

        context = {"app_name": "Página Fiscal"}
        whitelabel.update_website_context(context)
        self.assertEqual(context["app_name"], "Página Fiscal")
        self.frappe.db.set_single_value.assert_not_called()
