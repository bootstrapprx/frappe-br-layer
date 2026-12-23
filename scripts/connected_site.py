"""Disposable Bench helpers. Input and token files stay in the private test directory."""

import json
import os
import sys
from pathlib import Path

import frappe
from frappe.core.doctype.user.user import generate_keys

mode, site = sys.argv[1:3]
root = Path.cwd().parents[1]
if not (
    site in ("g1.localhost", "g1b.localhost")
    and str(root).startswith("/tmp/g1.")
    and root.stat().st_mode & 0o077 == 0
):
    raise RuntimeError("Private disposable Bench required")
path = Path(site, "site_config.json")
cfg = json.loads(path.read_text())
if cfg["db_socket"] != str(root / "m.sock") or cfg["db_name"] not in (
    "g1test",
    "g1btest",
):
    raise RuntimeError("Wrong fixture")
if mode == "serve":
    import frappe.app
    from werkzeug.serving import run_simple

    frappe.app._site = site
    run_simple("127.0.0.1", int(sys.argv[3]), frappe.app.application, threaded=True)
    sys.exit()

frappe.init(site=site, sites_path=".")
frappe.connect()
try:
    if mode == "setup":
        data = json.load(sys.stdin)
        tokens = {}
        for tag, role in [
            ("bridge_user", "Kalkulisto Office Bridge"),
            ("pilot_accountant", "Kalkulisto Contador"),
        ]:
            email = tag + "-" + site.split(".")[0] + "@example.org"
            data[tag] = email
            user = (
                frappe.get_doc("User", email)
                if frappe.db.exists("User", email)
                else frappe.get_doc(
                    {
                        "doctype": "User",
                        "email": email,
                        "first_name": "Synthetic",
                        "send_welcome_email": 0,
                        "user_type": "System User",
                    }
                ).insert()
            )
            user.add_roles(role)
            keys = generate_keys(email)
            tokens[tag] = keys["api_key"] + ":" + keys["api_secret"]
        frappe.db.commit()
        cfg = json.loads(path.read_text())
        cfg["kalkulisto_office"] = dict(
            data,
            site_role="office",
            site_name=site,
            pilot_simulator=True,
            capacity_worker=True,
        )
        path.write_text(json.dumps(cfg))
        token_path = root / (site + ".tokens")
        token_path.write_text(json.dumps(tokens))
        os.chmod(token_path, 0o600)
    elif mode == "revoke":
        frappe.get_doc(
            "User", cfg["kalkulisto_office"]["pilot_accountant"]
        ).remove_roles("Kalkulisto Contador")
        frappe.db.commit()
    elif mode == "expire":
        frappe.db.sql(
            "UPDATE g1_outbox SET lease_until=UTC_TIMESTAMP(6)-INTERVAL 1 SECOND WHERE acknowledged IS NULL AND lease IS NOT NULL"
        )
        frappe.db.commit()
    else:
        raise ValueError
finally:
    frappe.destroy()
