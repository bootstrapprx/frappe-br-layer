import json
import sys
import types
import unittest
from unittest.mock import patch


class _FrappeDict(dict):
    def __getattr__(self, key):
        return self.get(key)

    def __setattr__(self, key, value):
        self[key] = value


class _FakeSSOStore:
    def __init__(self):
        self.social_login_keys = {}
        self.system_settings = {"disable_user_pass_login": 1}
        self.users = {
            "Administrator": _FrappeDict(
                doctype="User",
                name="Administrator",
                email="admin@example.com",
                enabled=1,
                api_key="adm-key",
                api_secret="adm-sec",
            ),
            "Guest": _FrappeDict(
                doctype="User",
                name="Guest",
                email="guest@example.com",
                enabled=1,
                api_key=None,
                api_secret=None,
            ),
            "contador@kalkulisto.com.br": _FrappeDict(
                doctype="User",
                name="contador@kalkulisto.com.br",
                email="contador@kalkulisto.com.br",
                enabled=1,
                api_key="old-key",
                api_secret="old-sec",
            ),
            "legado@kalkulisto.com.br": _FrappeDict(
                doctype="User",
                name="legado@kalkulisto.com.br",
                email="legado@kalkulisto.com.br",
                enabled=1,
                api_key="legacy-key",
                api_secret="legacy-sec",
            ),
        }
        self.auth_rows = [
            {"doctype": "User", "name": "Administrator", "fieldname": "password"},
            {"doctype": "User", "name": "contador@kalkulisto.com.br", "fieldname": "password"},
            {"doctype": "User", "name": "legado@kalkulisto.com.br", "fieldname": "api_secret"},
        ]
        self.cleared_sessions = []
        self.committed = 0

    def build_module(self):
        store = self

        class _Doc(_FrappeDict):
            def insert(self, ignore_permissions=False):
                if self.doctype == "Social Login Key":
                    self.name = self.provider_name
                    store.social_login_keys[self.name] = self
                return self

            def save(self, ignore_permissions=False):
                if self.doctype == "Social Login Key":
                    store.social_login_keys[self.name] = self
                elif self.doctype == "User":
                    store.users[self.name] = self
                return self

        class _DB:
            def exists(self, doctype, name):
                if doctype == "Social Login Key":
                    return name in store.social_login_keys
                return False

            def get_value(self, doctype, filters, fieldname):
                if doctype == "User":
                    for user in store.users.values():
                        if all(user.get(k) == v for k, v in filters.items()):
                            return user.get(fieldname)
                return None

            def set_value(self, doctype, name, fieldname, value):
                if doctype == "System Settings":
                    store.system_settings[fieldname] = value

            def delete(self, table, filters):
                if table == "__Auth":
                    store.auth_rows = [
                        row
                        for row in store.auth_rows
                        if not all(row.get(k) == v for k, v in filters.items())
                    ]

            def commit(self):
                store.committed += 1

        frappe_mod = types.ModuleType("frappe")
        frappe_mod.db = _DB()
        frappe_mod.sessions = types.SimpleNamespace(
            clear_sessions=lambda user=None: store.cleared_sessions.append(user)
        )

        def get_doc(arg1, arg2=None):
            if isinstance(arg1, dict):
                return _Doc(arg1)
            if arg1 == "Social Login Key":
                return store.social_login_keys[arg2]
            if arg1 == "User":
                doc = _Doc(store.users[arg2])
                doc.doctype = "User"
                return doc
            raise KeyError(arg1)

        frappe_mod.get_doc = get_doc
        return frappe_mod


class DeskSsoTests(unittest.TestCase):
    def setUp(self):
        self.store = _FakeSSOStore()
        sys.modules.pop("kalkulisto_br.sso", None)
        self.patcher = patch.dict(sys.modules, {"frappe": self.store.build_module()})
        self.patcher.start()
        import kalkulisto_br.sso as sso

        self.sso = sso

    def tearDown(self):
        sys.modules.pop("kalkulisto_br.sso", None)
        self.patcher.stop()

    def test_configures_keycloak_idempotently_clears_obsolete_credentials_and_preserves_administrator(self):
        secret = "super-secret-desk-oidc-value"
        result = self.sso.configure_keycloak_sso(
            "https://id.kalkulisto.com.br/realms/kalkulisto",
            "kalkulisto-desk",
            secret,
            desk_public_url="https://accountant.kalkulisto.com.br",
            disable_local_passwords_for=["Administrator", "Guest", "contador@kalkulisto.com.br"],
            revoke_obsolete_api_keys_for=["Administrator", "legado@kalkulisto.com.br"],
        )

        self.assertNotIn(secret, json.dumps(result))
        self.assertEqual(result["sign_ups"], "Deny")
        self.assertTrue(result["break_glass_preserved"])
        self.assertEqual(result["passwords_cleared"], ["contador@kalkulisto.com.br"])
        self.assertEqual(result["api_keys_revoked"], ["legado@kalkulisto.com.br"])
        self.assertEqual(self.store.system_settings["disable_user_pass_login"], 0)
        self.assertEqual(self.store.committed, 1)

        slk = self.store.social_login_keys["kalkulisto"]
        self.assertEqual(slk.social_login_provider, "Keycloak")
        self.assertEqual(slk.enable_social_login, 1)
        self.assertEqual(slk.sign_ups, "Deny")
        self.assertEqual(
            slk.redirect_url,
            "https://accountant.kalkulisto.com.br/api/method/frappe.integrations.oauth2_logins.custom/kalkulisto",
        )
        self.assertEqual(
            slk.authorize_url,
            "https://id.kalkulisto.com.br/realms/kalkulisto/protocol/openid-connect/auth",
        )

        # Administrator must remain intact for break-glass recovery
        self.assertEqual(self.store.users["Administrator"].api_key, "adm-key")
        self.assertTrue(
            any(
                row["name"] == "Administrator" and row["fieldname"] == "password"
                for row in self.store.auth_rows
            )
        )
        # Migrated accounts lose obsolete local passwords and API keys
        self.assertFalse(
            any(row["name"] == "contador@kalkulisto.com.br" for row in self.store.auth_rows)
        )
        self.assertIsNone(self.store.users["legado@kalkulisto.com.br"].api_key)
        self.assertIsNone(self.store.users["legado@kalkulisto.com.br"].api_secret)
        self.assertFalse(
            any(row["name"] == "legado@kalkulisto.com.br" for row in self.store.auth_rows)
        )

        # Updating existing Social Login Key is idempotent
        updated = self.sso.configure_keycloak_sso(
            "https://id.kalkulisto.com.br/realms/kalkulisto",
            "kalkulisto-desk",
            "rotated-secret",
            desk_public_url="https://accountant.kalkulisto.com.br",
        )
        self.assertEqual(len(self.store.social_login_keys), 1)
        self.assertEqual(self.store.social_login_keys["kalkulisto"].client_secret, "rotated-secret")
        self.assertEqual(updated["passwords_cleared"], [])

    def test_rejects_insecure_issuer(self):
        with self.assertRaises(ValueError):
            self.sso.configure_keycloak_sso(
                "http://id.kalkulisto.com.br/realms/kalkulisto",
                "kalkulisto-desk",
                "secret",
            )
