from html import escape

import frappe
from frappe.website.utils import clear_cache as clear_website_cache

from kalkulisto_br import BRAND_LOGO_URL, BRAND_NAME

_DEFAULT_NAMES = {"", "frappe", "erpnext"}
_NAME_FIELDS = {"app_name", "whitelabel_app_name", "title_prefix", "copyright"}


def _is_default_name(value):
    return (value or "").strip().casefold() in _DEFAULT_NAMES


def apply_whitelabel():
    """Fill unset branding when a site installs or migrates Kalkulisto."""
    website = frappe.get_single("Website Settings")
    navbar = frappe.get_single("Navbar Settings")
    system = frappe.get_single("System Settings")
    has_addon = "whitelabel" in frappe.get_installed_apps()
    addon = frappe.get_single("Whitelabel Setting") if has_addon else {}

    name = next(
        (
            value
            for value in (addon.get("whitelabel_app_name"), website.get("app_name"), system.get("app_name"))
            if not _is_default_name(value)
        ),
        BRAND_NAME,
    )
    logo = addon.get("application_logo") or website.get("app_logo") or navbar.get("app_logo") or BRAND_LOGO_URL
    brand_html = f'<img src="{escape(logo)}" width="28" height="28" alt=""> <span>{escape(name)}</span>'
    settings = [
        (
            "Website Settings",
            website,
            {
                "app_name": name,
                "title_prefix": name,
                "app_logo": logo,
                "splash_image": logo,
                "favicon": logo,
                "brand_html": brand_html,
                "footer_logo": logo,
                "copyright": name,
                "footer_powered": " ",
            },
        ),
        ("Navbar Settings", navbar, {"app_logo": logo}),
        ("System Settings", system, {"app_name": name}),
    ]
    if has_addon:
        settings.append(("Whitelabel Setting", addon, {"whitelabel_app_name": name, "application_logo": logo}))

    updated = []
    for doctype, doc, defaults in settings:
        changes = {
            field: value
            for field, value in defaults.items()
            if (_is_default_name(doc.get(field)) if field in _NAME_FIELDS else not doc.get(field))
        }
        if changes:
            # Whitelabel's controller also changes onboarding, notifications and site config.
            frappe.db.set_single_value(doctype, changes)
            updated.append(doctype)

    if "System Settings" in updated:
        frappe.db.set_default("app_name", name)
    if updated:
        frappe.clear_cache()
        clear_website_cache()
    return updated


def update_website_context(context):
    if _is_default_name(context.get("app_name")):
        name = frappe.get_website_settings("app_name")
        context["app_name"] = BRAND_NAME if _is_default_name(name) else name
