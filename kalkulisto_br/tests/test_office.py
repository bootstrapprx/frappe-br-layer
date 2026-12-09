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
