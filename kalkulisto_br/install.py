import json
from pathlib import Path

import frappe


def after_install():
    from kalkulisto_br.patches.pilot import execute
    from kalkulisto_br.patches.pilot_delivery import execute as delivery_schema

    execute()
    delivery_schema()
    setup_dir = Path(__file__).parent / "setup"
    roles_file = setup_dir / "roles.json"
    if roles_file.exists():
        for role in json.loads(roles_file.read_text(encoding="utf-8")):
            name = role.get("role_name") or role.get("name")
            if name and not frappe.db.exists("Role", name):
                frappe.get_doc(role).insert(ignore_permissions=True)

    fields_file = setup_dir / "custom_fields.json"
    if fields_file.exists():
        for field in json.loads(fields_file.read_text(encoding="utf-8")):
            dt, fieldname = field.get("dt"), field.get("fieldname")
            if not dt or not fieldname or not frappe.db.exists("DocType", dt):
                continue
            if frappe.db.exists("Custom Field", {"dt": dt, "fieldname": fieldname}):
                continue
            if frappe.get_meta(dt).has_field(fieldname):
                # Reuse ERPNext's native field (e.g. tax_id) rather than shadow it.
                continue
            frappe.get_doc(field).insert(ignore_permissions=True)
    frappe.clear_cache()
    from kalkulisto_br.office_catalog import seed

    seed()
