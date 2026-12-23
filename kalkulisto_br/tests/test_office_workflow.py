from base64 import b64encode
from io import BytesIO
from unittest.mock import patch
from uuid import uuid4

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import today
from pypdf import PdfWriter

from kalkulisto_br import office_portal as portal
from kalkulisto_br.office import REQUEST, open_monthly_competences
from kalkulisto_br.office_catalog import ROUTES, RUN, TEMPLATE, catalog, seed
from kalkulisto_br.office_desk import operations, update_rows
from kalkulisto_br.office_workflow import change


def _pdf():
    pdf = PdfWriter()
    pdf.add_blank_page(width=100, height=100)
    stream = BytesIO()
    pdf.write(stream)
    return b64encode(stream.getvalue()).decode()


PDF = _pdf()


def answers(item):
    return {
        q["id"]: {
            "number": 1,
            "boolean": False,
            "select": (q.get("options") or [{"value": ""}])[0]["value"],
        }.get(q["type"], "Teste")
        for q in item["questions"]
    }


def request(item, account):
    args = {
        "portal_request_id": str(uuid4()),
        "portal_account_id": account,
        "service_code": item["code"],
        "applicant_name": "Ana",
        "applicant_email": "ana@example.org",
        "audience": item["audience"],
        "display_name": "Ana",
        "company_name": "Empresa Exemplo",
        "answers": answers(item),
    }
    ref = portal.create_service_request(**args)["office_request_ref"]
    assert portal.create_service_request(**args)["office_request_ref"] == ref
    return frappe.get_doc(REQUEST, ref)


def row(doc):
    return [{"name": doc.name, "modified": str(doc.modified)}]


def act(run, action, **kwargs):
    change(row(run), action, **kwargs)
    run.reload()


class TestOfficeWorkflow(IntegrationTestCase):
    @patch.object(portal, "attest_office_site")
    def test_catalog_and_delivery(self, _):
        seed()
        items = catalog()["services"]
        self.assertTrue(len(items) >= 11)
        group = frappe.get_all(
            "Customer Group", filters={"is_group": 0}, pluck="name", limit=1
        )
        territory = frappe.get_all(
            "Territory", filters={"is_group": 0}, pluck="name", limit=1
        )
        client = frappe.get_doc(
            {
                "doctype": "Customer",
                "customer_name": "Teste de fluxo " + str(uuid4()),
                "customer_type": "Individual",
                "customer_group": group[0] if group else None,
                "territory": territory[0] if territory else None,
            }
        ).insert()
        for item in items:
            if item["code"] not in ROUTES:
                continue
            account = str(uuid4())
            code = item["code"]
            doc = request(item, account)
            doc.cliente = client.name
            if code == "pf-irpf":
                doc.exercicio = 2026
            doc.save()
            with self.assertRaises(frappe.ValidationError):
                update_rows(row(doc), "stage", value="Contratada")
            args = (
                account,
                str(uuid4()),
                1,
                [code],
                "Ana",
                "ana@example.org",
                today(),
                "Ana",
            )
            portal.prepare_services(*args)
            portal.prepare_services(*args)
            doc.reload()
            self.assertTrue(doc.aceite)
            update_rows(row(doc), "activate", value="ok")
            if item["frequencyHint"] == "monthly":
                open_monthly_competences()
                open_monthly_competences()
            rows = operations(doc.name)
            self.assertEqual(len(rows), 1)
            run = frappe.get_doc(RUN, rows[0]["name"])
            self.assertEqual(
                portal.list_service_competences(str(uuid4()), ["*"])["items"], []
            )
            self.assertEqual(
                portal.list_service_competences(account, ["unknown"])["items"], []
            )
            if code == "pj-folha-pagamento":
                self.assertEqual(
                    portal.list_service_competences(account, ["*"])["items"], []
                )
            for d in list(run.exigencias):
                with self.assertRaises(frappe.ValidationError):
                    act(run, "complete", note="Sem documento")
                portal.register_document_version(
                    account,
                    ["*"],
                    True,
                    run.name,
                    str(run.modified),
                    d.name,
                    PDF,
                    "Ana",
                )
                run.reload()
                act(run, "accept", value=d.name)
            if code == "indeciso-orientacao":
                while run.estado == "Em andamento":
                    act(run, "complete", note="Análise")
                act(
                    run,
                    "complete",
                    note="Revisão",
                    value="Profissional único",
                    request_preview=1,
                )
                self.assertEqual(run.estado, "Prévia")
                act(run, "preview", content=PDF)
                act(run, "external", note="Aceite recebido", content=PDF)
            for step in [t for t in run.tarefas if not t.conclusao]:
                if step.tipo == "Prévia":
                    act(run, "preview", content=PDF)
                    portal.submit_preview_decision(
                        account,
                        ["*"],
                        True,
                        run.name,
                        str(run.modified),
                        1,
                        False,
                        "Revisar",
                        "Ana",
                    )
                    run.reload()
                    self.assertEqual(run.estado, "Revisão")
                    act(run, "complete", note="Ajustado", value="Único profissional")
                    act(run, "preview", content=PDF)
                    with self.assertRaises(frappe.ValidationError):
                        portal.submit_preview_decision(
                            account,
                            ["*"],
                            True,
                            run.name,
                            str(run.modified),
                            1,
                            True,
                            "",
                            "Ana",
                        )
                    portal.submit_preview_decision(
                        account,
                        ["*"],
                        True,
                        run.name,
                        str(run.modified),
                        2,
                        True,
                        "",
                        "Ana",
                    )
                    run.reload()
                else:
                    if step.tipo == "Revisão":
                        with self.assertRaises(frappe.ValidationError):
                            act(run, "complete", note="Sem justificativa")
                    act(
                        run,
                        "complete",
                        note="Conferido",
                        value="Profissional único",
                        content=PDF if step.tipo == "Entrega" else "",
                    )
            self.assertEqual(run.estado, "Concluída")
            self.assertEqual(
                portal.workflow_pdf(account, ["*"], True, run.name)["content"], PDF
            )
            self.assertEqual(doc.reload().etapa, "Em execução")
            self.assertEqual(run.roteiro, doc.roteiro)

    @patch.object(portal, "attest_office_site")
    def test_versions_pin_triage_and_prevent_silent_replacement(self, _):
        item = next(s for s in catalog()["services"] if s["code"] == "pf-irpf")
        existing = request(item, str(uuid4()))
        original = frappe.get_doc(TEMPLATE, existing.roteiro)
        draft = frappe.copy_doc(original)
        draft.versao = original.versao + 1
        draft.etapas[0].dias = 3
        draft.insert()
        draft.submit()
        existing.save()
        self.assertEqual(existing.roteiro, original.name)
        self.assertEqual(request(item, str(uuid4())).roteiro, draft.name)
        with self.assertRaises(frappe.ValidationError):
            original.cancel()

    @patch.object(portal, "attest_office_site")
    def test_manual_requests_require_explicit_reference_and_payroll_permission(self, _):
        doc = frappe.get_doc(
            {
                "doctype": REQUEST,
                "empresa": "Estúdio",
                "solicitante": "Ana",
                "email": "ana@example.org",
                "servico": "pj-folha-pagamento",
            }
        ).insert()
        account = str(uuid4())
        links = {doc.name: str(uuid4())}
        self.assertFalse(portal.list_service_competences(account, ["*"], True)["items"])
        self.assertFalse(
            portal.list_service_competences(
                account, ["*"], False, linked_requests=links
            )["items"]
        )
        result = portal.list_service_competences(
            account, ["*"], True, linked_requests=links
        )
        self.assertEqual(result["items"][0]["requestId"], links[doc.name])
