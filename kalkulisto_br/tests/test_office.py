import json
import unittest
from pathlib import Path
from unittest.mock import patch


class OfficeTests(unittest.TestCase):
    def test_monthly_competence_can_be_opened_repeatedly_without_duplicates(self):
        from kalkulisto_br import office

        created = {}

        def insert(values):
            created.setdefault(values["chave"], values)

        rows = [{"name": "mensal-1", "empresa": "Acme"}]
        with patch.object(office, "accepted_monthly_requests", return_value=rows), patch.object(
            office, "insert_competence", side_effect=insert
        ):
            office.open_monthly_competences("2026-12-09")
            office.open_monthly_competences("2026-12-23")
            office.open_monthly_competences("2027-01-01")

        self.assertEqual([(row["solicitacao"], row["competencia"]) for row in created.values()],
                         [("mensal-1", "2026-12"), ("mensal-1", "2027-01")])

    def test_intake_identity_is_create_only(self):
        foundation = Path(__file__).resolve().parents[1] / "brazilian_foundation" / "doctype"
        name = "solicitacao_de_servico_contabil"
        data = json.loads((foundation / name / f"{name}.json").read_text())
        role = next(row for row in data["permissions"] if row["role"] == "Kalkulisto Office Intake")
        self.assertEqual(role, {"role": "Kalkulisto Office Intake", "create": 1})

    def test_saas_invoice_event_replay_reuses_the_same_accounting_document(self):
        from types import SimpleNamespace
        from unittest.mock import Mock

        from kalkulisto_br.saas_billing import replay_event

        document = SimpleNamespace(customer="Software Customer", company="HML", docstatus=1,
                                   grand_total=119, name="INV-001")
        frappe = SimpleNamespace(conf={"kalkulisto_saas_billing_hml": {"company": "HML"}},
                                 db=Mock(), get_doc=Mock(), PermissionError=PermissionError)
        frappe.db.get_value.return_value = document
        with patch.dict("sys.modules", {"frappe": frappe}):
            self.assertEqual(replay_event("sim-cobranca", "invoice", document.customer, 11900), "INV-001")
            with self.assertRaises(ValueError):
                replay_event("sim-cobranca", "invoice", document.customer, 12000)
            with self.assertRaises(ValueError):
                replay_event("production", "invoice", document.customer, 11900)
        frappe.get_doc.assert_not_called()

    def test_office_portal_identity_and_request_isolation(self):
        import sys
        from types import ModuleType, SimpleNamespace
        from unittest.mock import Mock

        class _Dict(dict):
            def __getattr__(self, key):
                return self.get(key)

        class _PermError(Exception):
            pass

        class _ValidationError(Exception):
            pass

        class _NotFound(Exception):
            pass

        office_conf = {
            "office_id": "30000000-0000-4000-8000-000000000a01",
            "site_id": "20000000-0000-4000-8000-000000000a01",
            "site_name": "ac.local",
            "site_role": "office",
            "bridge_user": "bridge@ac.local",
            "intake_user": "intake@ac.local",
            "enabled": True,
        }
        roles = ["Kalkulisto Office Bridge"]
        frappe_mod = ModuleType("frappe")
        frappe_mod._dict = _Dict
        frappe_mod.PermissionError = _PermError
        frappe_mod.ValidationError = _ValidationError
        frappe_mod.DoesNotExistError = _NotFound
        frappe_mod.whitelist = lambda methods=None: (lambda fn: fn)
        frappe_mod.local = SimpleNamespace(site="ac.local")
        frappe_mod.session = SimpleNamespace(user="bridge@ac.local")
        frappe_mod.conf = {"kalkulisto_site_role": "office", "kalkulisto_office": office_conf}
        frappe_mod.get_roles = lambda: list(roles)
        frappe_mod.throw = lambda msg: (_ for _ in ()).throw(_ValidationError(msg))

        db = Mock()
        db.get_value.side_effect = lambda dt, filters, field=None: (
            filters.get("name")
            if dt == "Solicitacao de Servico Contabil" and filters.get("estado") == "Aceita"
            else ("FILE-1" if dt == "File" else None)
        )
        db.exists.side_effect = lambda dt, filters: (
            dt == "Competencia de Atendimento Contabil"
            and filters.get("solicitacao") == "REQ-BOOK"
            and filters.get("name") == "COMP-BOOK-2026-12"
        )
        frappe_mod.db = db
        comp_payroll = SimpleNamespace(
            name="COMP-PAY-2026-12",
            competencia="2026-12",
            estado="Concluída",
            arquivo_publicado="/private/files/folha.pdf",
            tipo_entrega="Folha",
        )
        frappe_mod.get_all = lambda *a, **kw: [comp_payroll]
        frappe_mod.get_doc = Mock()

        utils_mod = ModuleType("frappe.utils")
        fm_mod = ModuleType("frappe.utils.file_manager")
        fm_mod.save_file = Mock()

        import importlib

        import kalkulisto_br
        with patch.object(kalkulisto_br, "office_portal", create=True), patch.dict(sys.modules, {
            "frappe": frappe_mod,
            "frappe.utils": utils_mod,
            "frappe.utils.file_manager": fm_mod,
        }):
            sys.modules.pop("kalkulisto_br.office_portal", None)
            office_portal = importlib.import_module("kalkulisto_br.office_portal")

            ident = office_portal.identity(
                office_conf["office_id"], office_conf["site_id"], "commercial"
            )
            self.assertEqual(ident["siteRole"], "office")
            self.assertEqual(ident["capabilities"], {"officePortal": True})

            with patch.object(frappe_mod, "get_all", return_value=[{
                "name": "REQ-1", "email": "ana@example.invalid", "estado": "Aceita",
            }]) as intake:
                with self.assertRaises(_PermError):
                    office_portal.list_service_requests(office_id="wrong-office")
                roles[:] = ["Kalkulisto Office Intake"]
                with self.assertRaises(_PermError):
                    office_portal.list_service_requests()
                intake.assert_not_called()
                roles[:] = ["Kalkulisto Office Bridge"]
                result = office_portal.list_service_requests(reference="REQ-1")
                self.assertEqual(intake.call_args.kwargs["filters"]["name"], "REQ-1")
                self.assertEqual(intake.call_args.kwargs["limit"], 1)
                self.assertNotIn("email", result[0])
                self.assertEqual(result[0]["emailMasked"], "a***@example.invalid")

            args = {"portal_account_id": "a", "kind": "pj", "display_name": "Aurora"}
            customer = SimpleNamespace(name="C-1", customer_type="Company")
            frappe_mod.get_list = Mock(return_value=[customer])
            with self.assertRaises(_ValidationError):
                office_portal.sync_client_account(**args)
            args["tax_id"] = "11222333000181"
            self.assertEqual(office_portal.sync_client_account(**args), {"customer_ref": "C-1"})
            self.assertIn("11.222.333/0001-81", frappe_mod.get_list.call_args.kwargs["filters"]["tax_id"][1])
            frappe_mod.get_list.return_value = [customer, customer]
            with self.assertRaises(_ValidationError):
                office_portal.sync_client_account(**args)
            frappe_mod.get_doc.assert_not_called()
            frappe_mod.get_list.return_value = []
            frappe_mod.get_doc.return_value.name = "C-2"
            self.assertEqual(office_portal.sync_client_account(**args), {"customer_ref": "C-2"})
            frappe_mod.get_doc.return_value.insert.assert_called_once_with()

            # Divergência de office_id / site_id / usuário é recusada
            with self.assertRaises(_PermError):
                office_portal.identity("wrong-office", office_conf["site_id"], "commercial")
            with self.assertRaises(_PermError):
                office_portal.identity(office_conf["office_id"], "wrong-site", "commercial")
            frappe_mod.session.user = "intruso@ac.local"
            with self.assertRaises(_PermError):
                office_portal.identity(office_conf["office_id"], office_conf["site_id"], "commercial")
            frappe_mod.session.user = "bridge@ac.local"

            # Site operacional puro não pode atender endpoint comercial
            frappe_mod.conf = {"kalkulisto_finance": {"site_role": "operational"}}
            with self.assertRaises(_PermError):
                office_portal.identity(office_conf["office_id"], office_conf["site_id"], "commercial")
            frappe_mod.conf = {"kalkulisto_site_role": "office", "kalkulisto_office": office_conf}

            # Competência de outra solicitação (folha) é recusada ao consultar escrituração
            with self.assertRaises(_NotFound):
                office_portal.competence(
                    "REQ-BOOK",
                    "COMP-PAY-2026-12",
                    office_id=office_conf["office_id"],
                    site_id=office_conf["site_id"],
                    request_ref="REQ-BOOK",
                )

            # Bloqueio de folha sem allow_payroll
            listed_denied = office_portal.list_competences(
                "REQ-PAY",
                allow_payroll=False,
                request_ref="REQ-PAY",
                office_id=office_conf["office_id"],
                site_id=office_conf["site_id"],
            )
            self.assertFalse(listed_denied[0]["downloadAvailable"])
            listed_allowed = office_portal.list_competences(
                "REQ-PAY",
                allow_payroll=True,
                request_ref="REQ-PAY",
                office_id=office_conf["office_id"],
                site_id=office_conf["site_id"],
            )
            self.assertTrue(listed_allowed[0]["downloadAvailable"])
