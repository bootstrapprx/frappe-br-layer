import json
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch


class _FrappeDict(dict):
    def __getattr__(self, key):
        return self.get(key)

    def __setattr__(self, key, value):
        self[key] = value


class _ValidationError(Exception):
    http_status_code = 400


class _PermissionError(Exception):
    http_status_code = 403


class _FakeDB:
    def __init__(self, site_state):
        self._state = site_state

    def get_value(self, doctype, filters, fieldname="name", as_dict=False, for_update=False):
        if doctype == "Company":
            company = self._state["companies"].get(filters)
            if not company:
                return None
            return company.get(fieldname)
        if doctype == "Mode of Payment":
            mop = self._state["modes"].get(filters.get("name"))
            if not mop or mop.get("enabled") != filters.get("enabled", mop.get("enabled")):
                return None
            if as_dict and isinstance(fieldname, list):
                return _FrappeDict({k: mop.get(k) for k in fieldname})
            return mop.get(fieldname)
        if doctype == "Mode of Payment Account":
            for row in self._state["mode_accounts"]:
                if row["parent"] == filters.get("parent") and row["company"] == filters.get("company"):
                    return row.get(fieldname)
            return None
        return None

    def exists(self, doctype, filters):
        if doctype == "Account":
            acc = self._state["accounts"].get(filters.get("name"))
            if not acc:
                return False
            return all(acc.get(k) == v for k, v in filters.items())
        if doctype == "POS Profile":
            profile = self._state["pos_profiles"].get(filters.get("name"))
            if not profile:
                return False
            return all(profile.get(k) == v for k, v in filters.items())
        return False


def _make_fake_frappe(site_state):
    frappe_mod = types.ModuleType("frappe")
    frappe_mod.ValidationError = _ValidationError
    frappe_mod.PermissionError = _PermissionError
    frappe_mod._dict = _FrappeDict
    frappe_mod.flags = _FrappeDict()
    frappe_mod.local = _FrappeDict(site=site_state["site"], response={})
    frappe_mod.session = _FrappeDict(user=site_state["user"])
    frappe_mod.conf = site_state["conf"]
    frappe_mod.db = _FakeDB(site_state)
    frappe_mod.whitelist = lambda *args, **kwargs: (lambda fn: fn)

    def get_all(doctype, filters=None, fields=None, order_by=None, page_length=None):
        if doctype == "Account":
            company = (filters or {}).get("company")
            return [
                _FrappeDict(acc)
                for acc in site_state["accounts"].values()
                if acc.get("company") == company
            ]
        return []

    frappe_mod.get_all = get_all

    utils_mod = types.ModuleType("frappe.utils")
    utils_mod.getdate = lambda value: value
    utils_mod.today = lambda: "2026-12-18"
    frappe_mod.utils = utils_mod

    return {
        "frappe": frappe_mod,
        "frappe.utils": utils_mod,
        "werkzeug": types.ModuleType("werkzeug"),
        "werkzeug.exceptions": _make_module("werkzeug.exceptions", Conflict=Exception),
        "werkzeug.wrappers": _make_module("werkzeug.wrappers", Response=object),
        "erpnext": types.ModuleType("erpnext"),
        "erpnext.accounts": types.ModuleType("erpnext.accounts"),
        "erpnext.accounts.doctype": types.ModuleType("erpnext.accounts.doctype"),
        "erpnext.accounts.doctype.pos_profile": types.ModuleType("erpnext.accounts.doctype.pos_profile"),
        "erpnext.accounts.doctype.pos_profile.pos_profile": _make_module(
            "erpnext.accounts.doctype.pos_profile.pos_profile",
            get_item_groups=lambda name: [],
        ),
        "erpnext.stock": types.ModuleType("erpnext.stock"),
        "erpnext.stock.get_item_details": _make_module(
            "erpnext.stock.get_item_details",
            get_item_price=lambda *args, **kwargs: [],
        ),
    }


def _make_module(name, **attrs):
    mod = types.ModuleType(name)
    for k, v in attrs.items():
        setattr(mod, k, v)
    return mod


class TestSiteIntegrationIdentity(unittest.TestCase):
    SITE_ID = "20000000-0000-4000-8000-000000000101"
    ACTOR_ID = "10000000-0000-4000-8000-000000000101"
    COMPANY = "Ipe Sintetica Ltda"
    SITE_NAME = "ipe-privado.local"
    BOT_USER = "kalkulisto-finance@ipe-privado.local"

    def _base_state(self):
        return {
            "site": self.SITE_NAME,
            "user": self.BOT_USER,
            "conf": {
                "kalkulisto_finance": {
                    "site_id": self.SITE_ID,
                    "site_name": self.SITE_NAME,
                    "site_role": "operational",
                    "company": self.COMPANY,
                    "user": self.BOT_USER,
                    "enabled": True,
                    "allowed_payment_modes": [],
                    "trial_balance_enabled": False,
                }
            },
            "companies": {
                self.COMPANY: _FrappeDict(name=self.COMPANY, default_currency="BRL"),
            },
            "modes": {
                "PIX": _FrappeDict(name="PIX", type="Bank", enabled=1),
            },
            "mode_accounts": [
                _FrappeDict(parent="PIX", company=self.COMPANY, default_account="1.1.2 - Banco PIX"),
            ],
            "accounts": {
                "1 - Ativo": _FrappeDict(
                    name="1 - Ativo",
                    company=self.COMPANY,
                    account_number="1",
                    account_name="Ativo",
                    parent_account=None,
                    root_type="Asset",
                    account_type="",
                    account_currency="BRL",
                    is_group=1,
                    disabled=0,
                ),
                "1.1.2 - Banco PIX": _FrappeDict(
                    name="1.1.2 - Banco PIX",
                    company=self.COMPANY,
                    account_number="1.1.2",
                    account_name="Banco PIX",
                    parent_account="1 - Ativo",
                    root_type="Asset",
                    account_type="Bank",
                    account_currency="BRL",
                    is_group=0,
                    disabled=0,
                ),
            },
            "pos_profiles": {},
        }

    def _load_modules(self, state):
        fake_modules = _make_fake_frappe(state)
        for name in ("kalkulisto_br.integration", "kalkulisto_br.finance", "kalkulisto_br.pos"):
            sys.modules.pop(name, None)
        patcher = patch.dict(sys.modules, fake_modules)
        patcher.start()
        self.addCleanup(patcher.stop)
        import kalkulisto_br.finance as finance
        import kalkulisto_br.integration as integration
        import kalkulisto_br.pos as pos

        return fake_modules["frappe"], integration, finance, pos

    def test_operational_site_without_pos_or_payment_modes_confirms_identity_and_chart(self):
        state = self._base_state()
        _, integration, finance, _ = self._load_modules(state)

        ident = integration.identity(self.SITE_ID, self.COMPANY, self.ACTOR_ID)
        self.assertEqual(ident["schemaVersion"], 1)
        self.assertEqual(ident["siteId"], self.SITE_ID)
        self.assertEqual(ident["siteName"], self.SITE_NAME)
        self.assertEqual(ident["siteRole"], "operational")
        self.assertEqual(ident["companyRef"], self.COMPANY)
        self.assertEqual(ident["integrationUser"], self.BOT_USER)
        self.assertEqual(ident["currency"], "BRL")
        self.assertEqual(
            ident["capabilities"],
            {
                "chartOfAccounts": True,
                "trialBalance": False,
                "receivables": False,
                "pos": False,
            },
        )

        chart = finance.list_accounts(self.SITE_ID, self.COMPANY, self.ACTOR_ID)
        self.assertEqual(len(chart["items"]), 2)
        self.assertEqual(chart["meta"]["companyRef"], self.COMPANY)

    def test_rejects_commercial_office_role_across_integration_finance_and_pos(self):
        state = self._base_state()
        state["conf"]["kalkulisto_finance"]["site_role"] = "office"
        state["conf"]["kalkulisto_pdv"] = {
            "site_id": self.SITE_ID,
            "site_name": self.SITE_NAME,
            "company": self.COMPANY,
            "user": self.BOT_USER,
            "pos_profile": "Caixa",
        }
        frappe_mod, integration, finance, pos = self._load_modules(state)

        with self.assertRaises(frappe_mod.PermissionError):
            integration.identity(self.SITE_ID, self.COMPANY, self.ACTOR_ID)
        with self.assertRaises(frappe_mod.PermissionError):
            finance.list_accounts(self.SITE_ID, self.COMPANY, self.ACTOR_ID)
        with self.assertRaises(frappe_mod.PermissionError):
            pos.identity(self.SITE_ID, self.COMPANY, self.ACTOR_ID)

        # Even if only the global site role marker says office, fail closed everywhere.
        state["conf"]["kalkulisto_finance"]["site_role"] = "operational"
        state["conf"]["kalkulisto_site_role"] = "office"
        with self.assertRaises(frappe_mod.PermissionError):
            integration.identity(self.SITE_ID, self.COMPANY, self.ACTOR_ID)
        with self.assertRaises(frappe_mod.PermissionError):
            pos.identity(self.SITE_ID, self.COMPANY, self.ACTOR_ID)

    def test_integration_identity_requires_explicit_operational_role_and_matching_identity(self):
        state = self._base_state()
        frappe_mod, integration, _, _ = self._load_modules(state)

        # Missing or unknown site_role rejected on integration.identity
        del state["conf"]["kalkulisto_finance"]["site_role"]
        with self.assertRaises(frappe_mod.PermissionError):
            integration.identity(self.SITE_ID, self.COMPANY, self.ACTOR_ID)

        state["conf"]["kalkulisto_finance"]["site_role"] = "commercial"
        with self.assertRaises(frappe_mod.PermissionError):
            integration.identity(self.SITE_ID, self.COMPANY, self.ACTOR_ID)

        state["conf"]["kalkulisto_finance"]["site_role"] = "operational"

        # Mismatched site_name, siteId, companyRef, user, Administrator/Guest, or currency
        frappe_mod.local.site = "outro-site.local"
        with self.assertRaises(frappe_mod.PermissionError):
            integration.identity(self.SITE_ID, self.COMPANY, self.ACTOR_ID)
        frappe_mod.local.site = self.SITE_NAME

        with self.assertRaises(frappe_mod.PermissionError):
            integration.identity("99999999-9999-4999-8999-999999999999", self.COMPANY, self.ACTOR_ID)
        with self.assertRaises(frappe_mod.PermissionError):
            integration.identity(self.SITE_ID, "Outra Empresa", self.ACTOR_ID)

        for bad_user in ("Guest", "Administrator", "intruder@local"):
            frappe_mod.session.user = bad_user
            with self.assertRaises(frappe_mod.PermissionError):
                integration.identity(self.SITE_ID, self.COMPANY, self.ACTOR_ID)
        frappe_mod.session.user = self.BOT_USER

        state["companies"][self.COMPANY].default_currency = "USD"
        with self.assertRaises(integration.Unavailable):
            integration.identity(self.SITE_ID, self.COMPANY, self.ACTOR_ID)

    def test_pos_attest_checks_common_identity_first(self):
        state = self._base_state()
        state["conf"]["kalkulisto_pdv"] = {
            "site_id": self.SITE_ID,
            "site_name": self.SITE_NAME,
            "company": self.COMPANY,
            "user": self.BOT_USER,
            "pos_profile": "PDV-01",
        }
        state["pos_profiles"]["PDV-01"] = _FrappeDict(
            name="PDV-01", company=self.COMPANY, disabled=0
        )
        frappe_mod, integration, _, pos = self._load_modules(state)

        ident = integration.identity(self.SITE_ID, self.COMPANY, self.ACTOR_ID)
        self.assertTrue(ident["capabilities"]["pos"])

        # Finance disabled blocks POS too via shared identity check
        state["conf"]["kalkulisto_finance"]["enabled"] = False
        with self.assertRaises(integration.Unavailable):
            pos.identity(self.SITE_ID, self.COMPANY, self.ACTOR_ID)
        state["conf"]["kalkulisto_finance"]["enabled"] = True

        # Common identity mismatch blocks POS before checking PDV config
        state["conf"]["kalkulisto_finance"]["site_id"] = "99999999-9999-4999-8999-999999999999"
        with self.assertRaises(frappe_mod.PermissionError):
            pos.identity(self.SITE_ID, self.COMPANY, self.ACTOR_ID)

    def test_shared_contract_fixtures_compatibility(self):
        fixtures_dir = (
            Path(__file__).resolve().parents[3]
            / "Kalkulisto"
            / "packages"
            / "contract"
            / "fixtures"
            / "activation-v1"
        )
        if not fixtures_dir.is_dir():
            self.skipTest("Shared contract fixtures directory not present")

        valid_bookkeeping = json.loads(
            (fixtures_dir / "valid" / "bookkeeping-no-members.json").read_text("utf-8")
        )
        cfg = valid_bookkeeping["frappeFinanceConfig"]
        state = self._base_state()
        state["site"] = cfg["site_name"]
        state["user"] = cfg["user"]
        state["conf"] = {"kalkulisto_finance": cfg}
        state["companies"] = {
            cfg["company"]: _FrappeDict(name=cfg["company"], default_currency="BRL")
        }
        frappe_mod, integration, _, _ = self._load_modules(state)
        result = integration.identity(cfg["site_id"], cfg["company"], self.ACTOR_ID)
        self.assertEqual(result, valid_bookkeeping["identityResponse"])

        legacy_invalid = json.loads(
            (fixtures_dir / "invalid" / "legacy-finance-config-keys.json").read_text("utf-8")
        )
        state["conf"] = {"kalkulisto_finance": legacy_invalid["frappeFinanceConfig"]}
        with self.assertRaises(frappe_mod.PermissionError):
            integration.identity(
                legacy_invalid["frappeFinanceConfig"]["site_id"],
                legacy_invalid["frappeFinanceConfig"]["company_ref"],
                self.ACTOR_ID,
            )
