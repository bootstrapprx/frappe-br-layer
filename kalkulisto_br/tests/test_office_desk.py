import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from kalkulisto_br.office import COMPETENCE, REQUEST
from kalkulisto_br.office_desk import portfolio, update_rows
from kalkulisto_br.patches.office_stages import execute


def _request():
    return frappe.get_doc({
        "doctype": REQUEST, "empresa": "Teste de carteira", "solicitante": "Teste",
        "email": "teste@example.com", "descricao": "Escrituração", "periodicidade": "Mensal",
    }).insert()


def _selection(*docs):
    return [{"name": d.name, "modified": str(d.modified)} for d in docs]


class TestOfficeDesk(IntegrationTestCase):
    def test_legacy_request_preserves_identity_and_periods(self):
        service = _request()
        original = service.name
        frappe.db.set_value(REQUEST, original, {
            "estado": "Aceita", "etapa": None, "inicio_do_atendimento": today(),
        })
        execute()
        execute()
        service.reload()
        self.assertEqual(service.etapa, "Em execução")
        self.assertFalse(service.cliente)
        month = today()[:7]
        args = {"rows": _selection(service), "action": "open_period", "value": month}
        self.assertEqual(update_rows(**args)["changed"], 1)
        self.assertEqual(update_rows(**args)["existing"], 1)
        self.assertEqual(frappe.db.count(COMPETENCE, {"solicitacao": original}), 1)
        update_rows(_selection(service), "stage", value="Suspensa", reason="Pausa solicitada")
        service.reload()
        self.assertEqual(service.estado, "Suspensa")
        with self.assertRaises(frappe.ValidationError):
            update_rows(_selection(service), "open_period", value=month)
        self.assertTrue(frappe.db.exists(COMPETENCE, f"{original}-{month}"))

    def test_editing_a_service_preserves_start_and_reason(self):
        service = _request()
        frappe.db.set_value(REQUEST, service.name, {
            "estado": "Aceita", "etapa": "Em execução", "inicio_do_atendimento": today(),
        })
        for start in (None, add_days(today(), 1)):
            service.reload()
            service.inicio_do_atendimento = start
            with self.assertRaises(frappe.ValidationError):
                service.save()
        service.reload()
        service.etapa = "Encerrada"
        service.motivo = "Contrato concluído"
        service.save()
        service.motivo = ""
        with self.assertRaises(frappe.ValidationError):
            service.save()

    def test_batch_and_stale_selection(self):
        a, b = _request(), _request()
        records = _selection(a, b)
        self.assertEqual(update_rows(records, "stage", value="Em negociação")["changed"], 2)
        self.assertEqual(a.reload().estado, "Recebida")
        self.assertEqual(b.reload().etapa, "Em negociação")
        with self.assertRaises(frappe.ValidationError):
            update_rows(records, "stage", value="Encerrada", reason="Teste")
        with self.assertRaises(frappe.ValidationError):
            update_rows(_selection(a), "stage", value="Contratada")

    def test_guest_cannot_read_or_mutate_portfolio(self):
        service = _request()
        user = frappe.session.user
        try:
            frappe.set_user("Guest")
            with self.assertRaises(frappe.PermissionError):
                portfolio()
            with self.assertRaises(frappe.PermissionError):
                update_rows(_selection(service), "deadline", value=today())
        finally:
            frappe.set_user(user)
