import unittest

from kalkulisto_br.office_lifecycle import (
    CLIENT_STAGES,
    STAGES,
    check_period,
    legacy_stage,
    service_status,
    summarize,
    validate_stage,
)


class OfficeLifecycleTests(unittest.TestCase):
    def test_client_stage_uses_active_services_without_merging_namesakes(self):
        rows = [
            {"name": "s1", "cliente": "A", "etapa": "Em execução"},
            {"name": "s2", "cliente": "A", "etapa": "Em negociação"},
            {"name": "s3", "cliente": "B", "etapa": "Suspensa"},
            {"name": "s4", "estado": "Recebida"},
            {"name": "s5", "estado": "Encerrada"},
        ]
        for row in rows:
            row["empresa"] = "Mesmo nome"
        result = summarize(rows, [{"solicitacao": "s1"}, {"solicitacao": "hidden"}])
        self.assertEqual([r["client_stage"] for r in rows], ["Ativa", "Ativa", "Suspensa", "Interessada", "Encerrada"])
        self.assertEqual(len({r["group"] for r in rows}), 4)
        self.assertEqual(result["periods"], [{"solicitacao": "s1"}])

    def test_compatibility_and_valid_paths(self):
        self.assertEqual(set(STAGES), set(CLIENT_STAGES))
        for legacy in ("Recebida", "Aceita", "Suspensa", "Encerrada"):
            self.assertEqual(service_status(legacy_stage(legacy)), legacy)
        for current, targets in STAGES.items():
            for target in targets:
                validate_stage(current, target, "C-1", "2026-01-01", "Teste", "2026-12-01")

    def test_refuses_unconfirmed_contracts_invalid_dates_and_silent_closures(self):
        for previous, stage, customer, start in [
            ("Encerrada", "Recebida", "C", None),
            ("Recebida", "Em execução", "C", None),
            ("Em negociação", "Contratada", None, None),
            ("Contratada", "Em execução", "C", "2027-01-01"),
            ("Em execução", "Suspensa", "C", None),
            ("Suspensa", "Encerrada", "C", None),
        ]:
            with self.subTest(target=stage), self.assertRaises(ValueError):
                validate_stage(previous, stage, customer, start, " ", "2026-12-01")

    def test_competence_key_requires_a_real_calendar_month(self):
        check_period("2026-12")
        for bad in ["2026-00", "2026-13", "12/2026", "2026-2", None]:
            with self.assertRaises(ValueError):
                check_period(bad)
