import unittest
from importlib import import_module


class TestPdvContract(unittest.TestCase):
    def setUp(self):
        self.pos = import_module("kalkulisto_br.pos")

    def test_conflict_returns_machine_readable_reason(self):
        response = self.pos._conflict("SALE_INPUT_CHANGED").get_response()

        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.get_json(), {"message": {"code": "SALE_INPUT_CHANGED"}})

    def test_fingerprint_uses_sorted_lines_and_binds_register_and_total(self):
        lines = [{"itemCode": "B", "quantity": 2}, {"itemCode": "A", "quantity": 1}]
        original = self.pos._sale_request("REGISTRO-1", lines, "cash", 900)[1]
        self.assertEqual(
            self.pos._sale_request("REGISTRO-1", lines[::-1], "cash", 900)[1], original
        )
        self.assertNotEqual(
            self.pos._sale_request("REGISTRO-2", lines, "cash", 900)[1], original
        )
        self.assertNotEqual(
            self.pos._sale_request("REGISTRO-1", lines, "cash", 901)[1], original
        )

    def test_rejects_prices_duplicate_items_noninteger_quantities_and_noncash(self):
        for lines, method in (
            ([{"itemCode": "A", "quantity": 1, "rate": 1}], "cash"),
            (
                [{"itemCode": "A", "quantity": 1}, {"itemCode": "A", "quantity": 1}],
                "cash",
            ),
            ([{"itemCode": "A", "quantity": True}], "cash"),
            ([{"itemCode": "A", "quantity": 1.5}], "cash"),
            ([{"itemCode": "A", "quantity": 1}], "pix"),
        ):
            with (
                self.subTest(lines=lines, method=method),
                self.assertRaises(self.pos.BadRequest),
            ):
                self.pos._sale_request("REGISTRO-1", lines, method, 100)
