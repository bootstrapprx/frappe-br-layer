app_name = "kalkulisto_br"
app_title = "Kalkulisto BR"
app_publisher = "Kalkulisto"
app_description = "Localização fiscal brasileira e fluxos especializados integrados ao ERPNext"
app_email = ""
app_license = "LGPL-3.0-or-later"

required_apps = ["erpnext"]
after_install = "kalkulisto_br.install.after_install"
after_migrate = "kalkulisto_br.install.after_install"

# HRMS, SISAPRI, KalkulistoLicitante, OCA Brazilian localization and AI/document
# connectors are intentionally optional; integrations are not silently activated.
