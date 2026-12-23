from kalkulisto_br import BRAND_LOGO_URL as _brand_logo_url
from kalkulisto_br import BRAND_NAME as _brand_name

app_name = "kalkulisto_br"
app_title = "Kalkulisto BR"
app_publisher = "Kalkulisto"
app_description = "Localização fiscal brasileira e fluxos especializados integrados ao ERPNext"
app_email = ""
app_license = "LGPL-3.0-or-later"
app_logo_url = _brand_logo_url

required_apps = ["erpnext"]
after_install = [
    "kalkulisto_br.install.after_install",
    "kalkulisto_br.whitelabel.apply_whitelabel",
]
after_migrate = after_install
update_website_context = "kalkulisto_br.whitelabel.update_website_context"
add_to_apps_screen = [
    {
        "name": app_name,
        "title": _brand_name,
        "logo": app_logo_url,
        "route": "/desk/base-brasileira",
    }
]

# HRMS, SISAPRI, KalkulistoLicitante, OCA Brazilian localization and AI/document
# connectors are intentionally optional; integrations are not silently activated.

scheduler_events = {
    "daily": ["kalkulisto_br.office.open_monthly_competences"],
    "cron": {"* * * * *": ["kalkulisto_br.pos.process_pending_sales"]},
}

doctype_js = {
    "Customer": "public/js/office_links.js",
    "Company": "public/js/office_links.js",
}

app_include_js = ["/assets/kalkulisto_br/js/office_workflow.js"]
