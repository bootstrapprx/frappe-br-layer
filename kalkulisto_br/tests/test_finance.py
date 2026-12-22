import datetime
import json
import sys
import types
import unittest
from decimal import Decimal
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


class _DoesNotExistError(Exception):
    http_status_code = 404


class _FakeERPNext:
    def __init__(self, current_date="2026-12-16"):
        self.current_date = current_date
        self.site = "loja-a-hml.localhost"
        self.user = "finance-bot@loja-a.local"
        self.conf = {
            "kalkulisto_finance": {
                "site_id": "11111111-1111-4111-8111-111111111111",
                "site_name": "loja-a-hml.localhost",
                "company": "Loja A Comercio Ltda",
                "user": "finance-bot@loja-a.local",
                "allowed_payment_modes": ["Dinheiro", "PIX"],
            }
        }
        self.companies = {
            "Loja A Comercio Ltda": _FrappeDict(
                name="Loja A Comercio Ltda", default_currency="BRL"
            ),
            "Loja B Outra Ltda": _FrappeDict(
                name="Loja B Outra Ltda", default_currency="BRL"
            ),
        }
        self.modes = {
            "Dinheiro": _FrappeDict(name="Dinheiro", type="Cash", enabled=1),
            "PIX": _FrappeDict(name="PIX", type="Bank", enabled=1),
        }
        self.mode_accounts = [
            _FrappeDict(
                parent="Dinheiro",
                company="Loja A Comercio Ltda",
                default_account="1.1.1 - Caixa Loja A",
            ),
            _FrappeDict(
                parent="PIX",
                company="Loja A Comercio Ltda",
                default_account="1.1.2 - Banco PIX Loja A",
            ),
        ]
        self.accounts = {
            "1.1.1 - Caixa Loja A": _FrappeDict(
                name="1.1.1 - Caixa Loja A",
                company="Loja A Comercio Ltda",
                account_currency="BRL",
                account_type="Cash",
                is_group=0,
                disabled=0,
            ),
            "1.1.2 - Banco PIX Loja A": _FrappeDict(
                name="1.1.2 - Banco PIX Loja A",
                company="Loja A Comercio Ltda",
                account_currency="BRL",
                account_type="Bank",
                is_group=0,
                disabled=0,
            ),
        }
        self.customers = {
            "CUST-01": _FrappeDict(
                name="CUST-01",
                customer_name="Cliente Alfa Ltda",
                tax_id="12.345.678/0001-90",
                disabled=0,
            ),
        }
        self.invoices = {}
        self.invoice_items = []
        self.payment_entries = {}
        self.payment_references = []
        self.portal_payments = {}
        self.pe_seq = 0
        self.last_response = {}

    def add_invoice(
        self,
        name,
        *,
        company="Loja A Comercio Ltda",
        customer="CUST-01",
        customer_name="Cliente Alfa Ltda",
        posting_date="2026-12-01",
        due_date="2026-12-20",
        total=1000.0,
        items=None,
        docstatus=1,
        is_pos=0,
        remarks="",
    ):
        self.invoices[name] = _FrappeDict(
            name=name,
            company=company,
            customer=customer,
            customer_name=customer_name,
            posting_date=posting_date,
            due_date=due_date,
            grand_total=total,
            outstanding_amount=total if docstatus == 1 else 0.0,
            docstatus=docstatus,
            status="Unpaid" if docstatus == 1 else "Cancelled",
            currency="BRL",
            is_return=0,
            is_pos=is_pos,
            remarks=remarks,
            creation=f"{posting_date} 10:00:00",
        )
        for idx, item in enumerate(
            items
            or [
                {
                    "item_code": "SERV-01",
                    "item_name": "Consultoria Mensal",
                    "description": "Consultoria Mensal",
                    "qty": 1,
                    "rate": total,
                    "amount": total,
                }
            ],
            start=1,
        ):
            self.invoice_items.append(
                _FrappeDict(parent=name, idx=idx, **item)
            )

    def recalculate_invoice(self, invoice_name):
        inv = self.invoices[invoice_name]
        if inv.docstatus != 1:
            inv.outstanding_amount = 0.0
            inv.status = "Cancelled"
            return
        allocated = Decimal("0")
        for ref in self.payment_references:
            if ref.reference_doctype == "Sales Invoice" and ref.reference_name == invoice_name:
                pe = self.payment_entries.get(ref.parent)
                if pe and pe.docstatus == 1:
                    allocated += Decimal(str(ref.allocated_amount))
        outstanding = max(Decimal("0"), Decimal(str(inv.grand_total)) - allocated)
        inv.outstanding_amount = float(outstanding)
        if outstanding == 0:
            inv.status = "Paid"
        elif allocated > 0:
            inv.status = "Partly Paid"
        else:
            inv.status = "Unpaid"

    def submit_desk_payment(
        self,
        *,
        company="Loja A Comercio Ltda",
        invoice_name,
        amount,
        posting_date="2026-12-16",
        mode_of_payment="PIX",
        reference_no="DESK-001",
    ):
        self.pe_seq += 1
        pe_name = f"ACC-PAY-2026-{self.pe_seq:05d}"
        inv = self.invoices[invoice_name]
        pe = _FrappeDict(
            name=pe_name,
            company=company,
            payment_type="Receive",
            party=inv.customer,
            party_name=inv.customer_name,
            posting_date=posting_date,
            mode_of_payment=mode_of_payment,
            paid_to="1.1.2 - Banco PIX Loja A",
            paid_to_account_currency="BRL",
            paid_amount=float(amount),
            received_amount=float(amount),
            reference_no=reference_no,
            reference_date=posting_date,
            docstatus=1,
            kalkulisto_portal_actor_id=None,
            kalkulisto_portal_actor_name=None,
            creation=f"{posting_date} 12:00:00",
        )
        self.payment_entries[pe_name] = pe
        self.payment_references.append(
            _FrappeDict(
                parent=pe_name,
                reference_doctype="Sales Invoice",
                reference_name=invoice_name,
                allocated_amount=float(amount),
                creation=f"{posting_date} 12:00:00",
            )
        )
        self.recalculate_invoice(invoice_name)
        return pe_name

    def cancel_payment_entry(self, pe_name):
        pe = self.payment_entries[pe_name]
        pe.docstatus = 2
        for ref in self.payment_references:
            if ref.parent == pe_name and ref.reference_doctype == "Sales Invoice":
                self.recalculate_invoice(ref.reference_name)

    def build_modules(self):
        erp = self

        class _FakeDoc(_FrappeDict):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, **kwargs)
                self.setdefault("flags", _FrappeDict())

            def append(self, table, row):
                self.setdefault(table, []).append(_FrappeDict(row))

            def insert(self):
                if self.doctype == "Payment Entry":
                    erp.pe_seq += 1
                    self.name = f"ACC-PAY-2026-{erp.pe_seq:05d}"
                    self.docstatus = 0
                    self.payment_type = "Receive"
                    self.paid_to_account_currency = "BRL"
                    self.creation = f"{self.posting_date} 11:00:00"
                    erp.payment_entries[self.name] = self
                    for row in self.get("references", []):
                        erp.payment_references.append(
                            _FrappeDict(
                                parent=self.name,
                                reference_doctype=row.reference_doctype,
                                reference_name=row.reference_name,
                                allocated_amount=row.allocated_amount,
                                creation=self.creation,
                            )
                        )
                return self

            def submit(self):
                self.docstatus = 1
                if self.doctype == "Payment Entry":
                    for row in self.get("references", []):
                        if row.reference_doctype == "Sales Invoice":
                            erp.recalculate_invoice(row.reference_name)
                return self

            def db_insert(self):
                if self.doctype == "Kalkulisto Portal Payment":
                    erp.portal_payments[self.name] = _FrappeDict(self)
                return self

        def _match_op(val, op, target):
            if op == "=":
                return val == target
            if op == "in":
                return val in target
            if op == "<":
                return str(val) < str(target) if isinstance(target, str) else val < target
            if op == "<=":
                return str(val) <= str(target) if isinstance(target, str) else val <= target
            if op == ">":
                return str(val) > str(target) if isinstance(target, str) else val > target
            if op == ">=":
                return str(val) >= str(target) if isinstance(target, str) else val >= target
            if op == "like":
                needle = str(target).strip("%").lower()
                return needle in str(val or "").lower()
            return False

        def _match(row, filters, or_filters=None):
            if isinstance(filters, str):
                ok = row.get("name") == filters
            elif isinstance(filters, list):
                ok = True
                for clause in filters:
                    if len(clause) == 4:
                        _, field, op, target = clause
                    elif len(clause) == 3:
                        field, op, target = clause
                    else:
                        ok = False
                        break
                    if not _match_op(row.get(field), op, target):
                        ok = False
                        break
            else:
                ok = True
                for key, cond in (filters or {}).items():
                    val = row.get(key)
                    if isinstance(cond, list) and len(cond) == 2 and cond[0] == "in":
                        if val not in cond[1]:
                            ok = False
                            break
                    elif val != cond:
                        ok = False
                        break
            if not ok:
                return False
            if or_filters:
                any_ok = False
                for clause in or_filters:
                    field, op, target = (clause[1], clause[2], clause[3]) if len(clause) == 4 else clause
                    if _match_op(row.get(field), op, target):
                        any_ok = True
                        break
                return any_ok
            return True

        def _table(doctype):
            return {
                "Company": list(erp.companies.values()),
                "Customer": list(erp.customers.values()),
                "Mode of Payment": list(erp.modes.values()),
                "Mode of Payment Account": erp.mode_accounts,
                "Account": list(erp.accounts.values()),
                "Sales Invoice": list(erp.invoices.values()),
                "Sales Invoice Item": erp.invoice_items,
                "Payment Entry": list(erp.payment_entries.values()),
                "Payment Entry Reference": erp.payment_references,
                "Kalkulisto Portal Payment": list(erp.portal_payments.values()),
            }.get(doctype, [])

        class _DB:
            def get_value(self, doctype, filters, fieldname, as_dict=False, for_update=False):
                for row in _table(doctype):
                    if _match(row, filters):
                        if isinstance(fieldname, list):
                            picked = _FrappeDict({k: row.get(k) for k in fieldname})
                            return picked if as_dict else tuple(picked.values())
                        val = row.get(fieldname)
                        return _FrappeDict({fieldname: val}) if as_dict else val
                return None

            def exists(self, doctype, filters):
                return any(_match(row, filters) for row in _table(doctype))

        frappe_mod = types.ModuleType("frappe")
        frappe_mod._dict = _FrappeDict
        frappe_mod.ValidationError = _ValidationError
        frappe_mod.PermissionError = _PermissionError
        frappe_mod.DoesNotExistError = _DoesNotExistError
        frappe_mod.whitelist = lambda methods=None: (lambda fn: fn)
        frappe_mod.flags = _FrappeDict(disable_traceback=False)
        frappe_mod.local = _FrappeDict(site=erp.site, response=erp.last_response)
        frappe_mod.session = _FrappeDict(user=erp.user)
        frappe_mod.conf = erp.conf
        frappe_mod.db = _DB()

        def get_all(doctype, filters=None, or_filters=None, fields=None, order_by=None, start=0, page_length=None):
            rows = [row for row in _table(doctype) if _match(row, filters, or_filters=or_filters)]
            if doctype == "Sales Invoice":
                rows.sort(
                    key=lambda r: (str(r.get("posting_date") or ""), str(r.get("creation") or ""), str(r.get("name") or "")),
                    reverse=True,
                )
            start_idx = int(start or 0)
            if page_length is not None:
                rows = rows[start_idx : start_idx + int(page_length)]
            elif start_idx:
                rows = rows[start_idx:]
            if not fields:
                return rows
            return [_FrappeDict({k: row.get(k) for k in fields}) for row in rows]

        frappe_mod.get_all = get_all
        frappe_mod.get_doc = lambda data: _FakeDoc(data)

        frappe_utils = types.ModuleType("frappe.utils")
        frappe_utils.today = lambda: erp.current_date
        frappe_utils.getdate = lambda val: datetime.date.fromisoformat(str(val)[:10])
        frappe_mod.utils = frappe_utils

        erpnext_mod = types.ModuleType("erpnext")
        erpnext_acc = types.ModuleType("erpnext.accounts")
        erpnext_dt = types.ModuleType("erpnext.accounts.doctype")
        erpnext_pe_pkg = types.ModuleType("erpnext.accounts.doctype.payment_entry")
        erpnext_pe = types.ModuleType("erpnext.accounts.doctype.payment_entry.payment_entry")

        def get_payment_entry(dt, dn, party_amount=None, bank_account=None):
            inv = erp.invoices[dn]
            return _FakeDoc(
                {
                    "doctype": "Payment Entry",
                    "company": inv.company,
                    "party_type": "Customer",
                    "party": inv.customer,
                    "party_name": inv.customer_name,
                    "paid_to": bank_account,
                    "paid_amount": party_amount,
                    "received_amount": party_amount,
                    "references": [
                        _FrappeDict(
                            {
                                "reference_doctype": dt,
                                "reference_name": dn,
                                "allocated_amount": party_amount,
                            }
                        )
                    ],
                }
            )

        erpnext_pe.get_payment_entry = get_payment_entry

        class _FakeResponse:
            def __init__(self, body, status=200, mimetype="application/json"):
                self._body = body
                self.status_code = status
                self.mimetype = mimetype

            def get_json(self):
                return json.loads(self._body)

        class _Conflict(Exception):
            def __init__(self, response=None):
                super().__init__("Conflict")
                self._response = response

            def get_response(self):
                return self._response

        werkzeug_mod = types.ModuleType("werkzeug")
        werkzeug_exc = types.ModuleType("werkzeug.exceptions")
        werkzeug_exc.Conflict = _Conflict
        werkzeug_wrap = types.ModuleType("werkzeug.wrappers")
        werkzeug_wrap.Response = _FakeResponse

        return {
            "frappe": frappe_mod,
            "frappe.utils": frappe_utils,
            "erpnext": erpnext_mod,
            "erpnext.accounts": erpnext_acc,
            "erpnext.accounts.doctype": erpnext_dt,
            "erpnext.accounts.doctype.payment_entry": erpnext_pe_pkg,
            "erpnext.accounts.doctype.payment_entry.payment_entry": erpnext_pe,
            "werkzeug": werkzeug_mod,
            "werkzeug.exceptions": werkzeug_exc,
            "werkzeug.wrappers": werkzeug_wrap,
        }


class FinanceIntegrationContractTests(unittest.TestCase):
    SITE_ID = "11111111-1111-4111-8111-111111111111"
    COMPANY = "Loja A Comercio Ltda"
    ACTOR_ID = "user-manager-1"

    def setUp(self):
        self.erp = _FakeERPNext()
        self.erp.add_invoice("ACC-SINV-2026-00001", total=1000.0)
        self.modules = self.erp.build_modules()
        sys.modules.pop("kalkulisto_br.finance", None)
        self.patcher = patch.dict(sys.modules, self.modules)
        self.patcher.start()
        import kalkulisto_br.finance as finance

        self.finance = finance

    def tearDown(self):
        sys.modules.pop("kalkulisto_br.finance", None)
        self.patcher.stop()

    def test_chart_includes_groups_inactive_and_unnumbered_accounts_only_for_company(self):
        self.erp.accounts = {
            "root": _FrappeDict(name="Ativo - A", company=self.COMPANY, account_name="Ativo",
                                root_type="Asset", is_group=1, disabled=0),
            "cash": _FrappeDict(name="1.01 - Caixa - A", company=self.COMPANY, account_name="Caixa",
                                parent_account="Ativo - A", root_type="Asset", account_number="1.01",
                                is_group=0, disabled=1),
            "foreign": _FrappeDict(name="Banco - B", company="Loja B Outra Ltda", root_type="Asset"),
        }
        result = self.finance.list_accounts(self.SITE_ID, self.COMPANY, self.ACTOR_ID)
        self.assertEqual(result["meta"]["companyRef"], self.COMPANY)
        self.assertEqual(result["items"], [
            {"id": "Ativo - A", "code": "", "name": "Ativo", "parentId": None,
             "accountType": "asset", "isGroup": True, "active": True},
            {"id": "1.01 - Caixa - A", "code": "1.01", "name": "Caixa", "parentId": "Ativo - A",
             "accountType": "asset", "isGroup": False, "active": False},
        ])
        with patch.object(self.finance, "MAX_CHART_ACCOUNTS", 1), self.assertRaises(self.finance.Unavailable):
            self.finance.list_accounts(self.SITE_ID, self.COMPANY, self.ACTOR_ID)
        with self.assertRaises(self.finance.frappe.PermissionError):
            self.finance.list_accounts(self.SITE_ID, "Loja B Outra Ltda", self.ACTOR_ID)
        self.finance.frappe.session.user = "Guest"
        with self.assertRaises(self.finance.frappe.PermissionError):
            self.finance.list_accounts(self.SITE_ID, self.COMPANY, self.ACTOR_ID)

    def test_trial_balance_uses_exact_scoped_ledger_and_opening_cents(self):
        self.erp.conf["kalkulisto_finance"]["trial_balance_enabled"] = True
        rows = [
            _FrappeDict(account_ref="A-Cash", account_label="Caixa", period_count=1, unsupported=0,
                        opening_debit=Decimal("3.00"), opening_credit=Decimal("2.95"),
                        period_debit=Decimal("300.00"), period_credit=Decimal("0.00")),
            _FrappeDict(account_ref="A-Debtors", account_label="Clientes", period_count=2, unsupported=0,
                        opening_debit=Decimal("0.00"), opening_credit=Decimal("0.00"),
                        period_debit=Decimal("1250.00"), period_credit=Decimal("300.00")),
            _FrappeDict(account_ref="A-Sales", account_label="Vendas", period_count=1, unsupported=0,
                        opening_debit=Decimal("0.00"), opening_credit=Decimal("0.05"),
                        period_debit=Decimal("0.00"), period_credit=Decimal("1250.00")),
        ]
        with patch.object(self.finance.frappe.db, "sql", return_value=rows, create=True) as select:
            result = self.finance.period_trial_balance(self.SITE_ID, self.COMPANY, self.ACTOR_ID, "2026-12")
            query, args = select.call_args.args
        self.assertTrue(query.strip().startswith("SELECT"))
        for predicate in ("gl.company = %(company)s", "acc.company = gl.company",
                          "gl.docstatus = 1", "gl.is_cancelled = 0",
                          "gl.posting_date <= %(observed_until)s", "gl.finance_book",
                          "ROUND(gl.debit, 2)", "gl.account_currency"):
            self.assertIn(predicate, query)
        self.assertEqual(args["company"], self.COMPANY)
        self.assertEqual(args["currency"], "BRL")
        self.assertEqual(args["observed_until"], "2026-12-16")
        self.assertEqual(
            {field: result[field] for field in ("fromDate", "toDate", "asOfDate", "ledgerRowCount", "periodComplete")},
            {"fromDate": "2026-12-01", "toDate": "2026-12-31", "asOfDate": "2026-12-16",
             "ledgerRowCount": 4, "periodComplete": False},
        )
        self.assertEqual(result["meta"]["companyRef"], self.COMPANY)
        self.assertEqual(result["meta"]["siteId"], self.SITE_ID)
        self.assertEqual(result["currency"], "BRL")
        self.assertEqual(result["accounts"][0]["openingCreditMinor"], 295)
        self.assertEqual(sum(row["periodDebitMinor"] for row in result["accounts"]), 155000)
        self.assertEqual(sum(row["periodCreditMinor"] for row in result["accounts"]), 155000)

    def test_ledger_rejects_wrong_scope_and_reads_opening_and_postings(self):
        read = self.finance.ledger_movements
        args = (self.SITE_ID, self.COMPANY, self.ACTOR_ID, "2026-12")
        with patch.object(self.finance.frappe.db, "sql", create=True) as query:
            with self.assertRaises(self.finance.Unavailable):
                read(*args)
            self.erp.conf["kalkulisto_finance"]["ledger_enabled"] = True
            with self.assertRaises(_PermissionError):
                read(self.SITE_ID, "Outra", self.ACTOR_ID, "2026-12")
            with self.assertRaises(self.finance.BadRequest):
                read(*args[:3], "2026-13")
            query.assert_not_called()
            opening = _FrappeDict(account_id="Caixa", entry_id=None, dr="10.05", cr="15.60")
            line = _FrappeDict(account_id="Caixa", entry_id="001", dr="9.02", cr="0.00",
                               kind="Payment Entry", reference="REC-1", posted="2026-12-12")
            query.return_value = [opening, line]
            result = read(*args, accountId="Caixa")
            self.assertEqual(result["opening"][0]["balanceMinor"], -555)
            self.assertEqual(result["entries"][0]["debitMinor"], 902)
            self.assertEqual(query.call_args.args[1]["company"], self.COMPANY)
            self.assertEqual(query.call_args.args[1]["through"], "2026-12-16")
            self.assertIn("gl.is_cancelled = 0", query.call_args.args[0])
            with self.assertRaises(self.finance.Unavailable):
                read(*args, accountId="Banco")
            line.dr = "12.001"
            with self.assertRaises(self.finance.Unavailable):
                read(*args)
            line.dr = "12.00"
            query.return_value = [line] * 2001
            with self.assertRaises(self.finance.Unavailable):
                read(*args)

    def test_trial_balance_defaults_to_denial_and_respects_original_attestation(self):
        with patch.object(self.finance.frappe.db, "sql", create=True) as select:
            with self.assertRaises(self.finance.Unavailable):
                self.finance.period_trial_balance(self.SITE_ID, self.COMPANY, self.ACTOR_ID, "2026-12")
            self.erp.conf["kalkulisto_finance"]["trial_balance_enabled"] = True
            with self.assertRaises(_PermissionError):
                self.finance.period_trial_balance(self.SITE_ID, "Loja B Outra Ltda", self.ACTOR_ID, "2026-12")
            with self.assertRaises(_PermissionError):
                self.finance.period_trial_balance("wrong-site", self.COMPANY, self.ACTOR_ID, "2026-12")
            self.finance.frappe.session.user = "Guest"
            with self.assertRaises(_PermissionError):
                self.finance.period_trial_balance(self.SITE_ID, self.COMPANY, self.ACTOR_ID, "2026-12")
            select.assert_not_called()

    def test_trial_balance_distinguishes_empty_partial_prior_and_unavailable(self):
        self.erp.conf["kalkulisto_finance"]["trial_balance_enabled"] = True
        with patch.object(self.finance.frappe.db, "sql", return_value=[], create=True) as select:
            empty = self.finance.period_trial_balance(self.SITE_ID, self.COMPANY, self.ACTOR_ID, "2024-02")
            self.assertEqual(empty["toDate"], "2024-02-29")
            self.assertEqual(empty["ledgerRowCount"], 0)
            self.assertEqual(empty["accounts"], [])
            self.assertTrue(empty["periodComplete"])
            future = self.finance.period_trial_balance(self.SITE_ID, self.COMPANY, self.ACTOR_ID, "2027-01")
            self.assertFalse(future["periodComplete"])
            self.assertEqual(future["accounts"], [])
            self.assertEqual(select.call_args.args[1]["observed_until"], "2026-12-16")
            with self.assertRaises(self.finance.BadRequest):
                self.finance.period_trial_balance(self.SITE_ID, self.COMPANY, self.ACTOR_ID, "2026-13")
            select.return_value = [_FrappeDict(unsupported=1)]
            with self.assertRaisesRegex(self.finance.Unavailable, "fora da cobertura"):
                self.finance.period_trial_balance(self.SITE_ID, self.COMPANY, self.ACTOR_ID, "2026-12")

    def test_trial_balance_refuses_subcent_and_unsafe_aggregates(self):
        self.erp.conf["kalkulisto_finance"]["trial_balance_enabled"] = True
        row = _FrappeDict(account_ref="A-Cash", account_label="Caixa", period_count=1, unsupported=0,
                          opening_debit="0.01", opening_credit="0.001", period_debit="0.00", period_credit="0.00")
        with patch.object(self.finance.frappe.db, "sql", return_value=[row], create=True) as select:
            with self.assertRaisesRegex(self.finance.Unavailable, "precisão segura"):
                self.finance.period_trial_balance(self.SITE_ID, self.COMPANY, self.ACTOR_ID, "2026-12")
            row.opening_credit = "0.01"
            row.period_debit = str(Decimal(self.finance.MAX_AGGREGATE_MINOR) / 100)
            select.return_value = [row, row]
            with self.assertRaisesRegex(self.finance.Unavailable, "limite seguro"):
                self.finance.period_trial_balance(self.SITE_ID, self.COMPANY, self.ACTOR_ID, "2026-12")

    def test_full_lifecycle_portal_idempotency_desk_payment_and_cancellation(self):
        # Cenário 1: Fatura a prazo de R$ 1.000 no ERPNext -> mesma fatura e saldo 100000
        listed = self.finance.list_invoices(self.SITE_ID, self.COMPANY, self.ACTOR_ID)
        self.assertEqual(len(listed["items"]), 1)
        inv = listed["items"][0]
        self.assertEqual(inv["id"], "ACC-SINV-2026-00001")
        self.assertEqual(inv["totalMinor"], 100000)
        self.assertEqual(inv["paidMinor"], 0)
        self.assertEqual(inv["outstandingMinor"], 100000)
        self.assertEqual(inv["status"], "issued")
        self.assertEqual(listed["paymentModes"], ["Dinheiro", "PIX"])

        summary = self.finance.receivables_summary(self.SITE_ID, self.COMPANY, self.ACTOR_ID)
        self.assertEqual(summary["kpis"]["receivablesMinor"], 100000)
        self.assertEqual(summary["kpis"]["openInvoices"], 1)

        # Cenário 2: Receber R$ 400 pelo portal -> 1 Payment Entry e saldo aberto R$ 600
        res1 = self.finance.record_payment(
            siteId=self.SITE_ID,
            companyRef=self.COMPANY,
            actorId=self.ACTOR_ID,
            actorName="Marina Gestora",
            invoiceRef="ACC-SINV-2026-00001",
            idempotencyKey="key-400",
            amountMinor=40000,
            paymentDate="2026-12-16",
            paymentMode="PIX",
            referenceNo="PIX-TX-400",
        )
        self.assertEqual(self.erp.last_response["http_status_code"], 201)
        self.assertFalse(res1["replayed"])
        self.assertEqual(len(self.erp.payment_entries), 1)
        pe = self.erp.payment_entries[res1["paymentEntryRef"]]
        self.assertEqual(pe.paid_to, "1.1.2 - Banco PIX Loja A")
        self.assertEqual(pe.kalkulisto_portal_actor_id, self.ACTOR_ID)
        self.assertEqual(pe.kalkulisto_portal_actor_name, "Marina Gestora")
        self.assertEqual(res1["invoice"]["outstandingMinor"], 60000)
        self.assertEqual(res1["invoice"]["paidMinor"], 40000)
        self.assertEqual(res1["invoice"]["status"], "partially_paid")
        self.assertEqual(self.erp.invoices["ACC-SINV-2026-00001"].outstanding_amount, 600.0)

        # Cenário 3: Repetir a mesma operação -> não duplica Payment Entry
        res_replay = self.finance.record_payment(
            siteId=self.SITE_ID,
            companyRef=self.COMPANY,
            actorId=self.ACTOR_ID,
            actorName="Marina Gestora",
            invoiceRef="ACC-SINV-2026-00001",
            idempotencyKey="key-400",
            amountMinor=40000,
            paymentDate="2026-12-16",
            paymentMode="PIX",
            referenceNo="PIX-TX-400",
        )
        self.assertTrue(res_replay["replayed"])
        self.assertEqual(res_replay["paymentEntryRef"], res1["paymentEntryRef"])
        self.assertEqual(len(self.erp.payment_entries), 1)
        self.assertEqual(res_replay["invoice"]["outstandingMinor"], 60000)

        # Mesma chave com valor diferente -> 409 IDEMPOTENCY_CONFLICT
        with self.assertRaises(self.modules["werkzeug.exceptions"].Conflict) as conflict_ctx:
            self.finance.record_payment(
                siteId=self.SITE_ID,
                companyRef=self.COMPANY,
                actorId=self.ACTOR_ID,
                invoiceRef="ACC-SINV-2026-00001",
                idempotencyKey="key-400",
                amountMinor=50000,
                paymentDate="2026-12-16",
                paymentMode="PIX",
            )
        self.assertEqual(
            conflict_ctx.exception.get_response().get_json(),
            {"message": {"code": "IDEMPOTENCY_CONFLICT"}},
        )

        # Cenário 4: Receber os R$ 600 restantes pelo Desk -> saldo zero no portal e no ERP
        desk_pe = self.erp.submit_desk_payment(
            invoice_name="ACC-SINV-2026-00001", amount=600.0
        )
        after_desk = self.finance.get_invoice(
            self.SITE_ID, self.COMPANY, self.ACTOR_ID, "ACC-SINV-2026-00001"
        )
        self.assertEqual(after_desk["invoice"]["outstandingMinor"], 0)
        self.assertEqual(after_desk["invoice"]["paidMinor"], 100000)
        self.assertEqual(after_desk["invoice"]["status"], "paid")
        self.assertEqual(len(after_desk["invoice"]["payments"]), 2)

        # Cenário 5: Cancelar o segundo recebimento pelo Desk -> volta a saldo em aberto R$ 600
        self.erp.cancel_payment_entry(desk_pe)
        after_cancel = self.finance.get_invoice(
            self.SITE_ID, self.COMPANY, self.ACTOR_ID, "ACC-SINV-2026-00001"
        )
        self.assertEqual(after_cancel["invoice"]["outstandingMinor"], 60000)
        self.assertEqual(after_cancel["invoice"]["paidMinor"], 40000)
        self.assertEqual(after_cancel["invoice"]["status"], "partially_paid")
        cancelled_entry = next(
            p
            for p in after_cancel["invoice"]["payments"]
            if p["paymentEntryRef"] == desk_pe
        )
        self.assertEqual(cancelled_entry["status"], "cancelled")

    def test_rejects_foreign_company_excess_amount_invalid_mode_and_untrusted_user(self):
        # Fatura pertencente a outra Company no ERPNext -> bloqueio
        self.erp.add_invoice(
            "ACC-SINV-OUTRA-001", company="Loja B Outra Ltda", total=500.0
        )
        with self.assertRaises(self.modules["frappe"].DoesNotExistError):
            self.finance.get_invoice(
                self.SITE_ID, self.COMPANY, self.ACTOR_ID, "ACC-SINV-OUTRA-001"
            )
        with self.assertRaises(self.modules["frappe"].DoesNotExistError):
            self.finance.record_payment(
                siteId=self.SITE_ID,
                companyRef=self.COMPANY,
                actorId=self.ACTOR_ID,
                invoiceRef="ACC-SINV-OUTRA-001",
                idempotencyKey="key-foreign",
                amountMinor=10000,
                paymentDate="2026-12-16",
                paymentMode="PIX",
            )

        # Valor maior que o saldo -> 409 AMOUNT_EXCEEDS_OUTSTANDING
        with self.assertRaises(self.modules["werkzeug.exceptions"].Conflict) as excess_ctx:
            self.finance.record_payment(
                siteId=self.SITE_ID,
                companyRef=self.COMPANY,
                actorId=self.ACTOR_ID,
                invoiceRef="ACC-SINV-2026-00001",
                idempotencyKey="key-excess",
                amountMinor=100001,
                paymentDate="2026-12-16",
                paymentMode="PIX",
            )
        self.assertEqual(
            excess_ctx.exception.get_response().get_json(),
            {"message": {"code": "AMOUNT_EXCEEDS_OUTSTANDING"}},
        )

        # Data anterior à emissão -> 400 BadRequest
        with self.assertRaises(self.finance.BadRequest):
            self.finance.record_payment(
                siteId=self.SITE_ID,
                companyRef=self.COMPANY,
                actorId=self.ACTOR_ID,
                invoiceRef="ACC-SINV-2026-00001",
                idempotencyKey="key-old-date",
                amountMinor=10000,
                paymentDate="2026-11-30",
                paymentMode="PIX",
            )

        # Meio de pagamento não permitido -> 400 BadRequest
        with self.assertRaises(self.finance.BadRequest):
            self.finance.record_payment(
                siteId=self.SITE_ID,
                companyRef=self.COMPANY,
                actorId=self.ACTOR_ID,
                invoiceRef="ACC-SINV-2026-00001",
                idempotencyKey="key-bad-mode",
                amountMinor=10000,
                paymentDate="2026-12-16",
                paymentMode="Boleto Nao Configurado",
            )

        # Usuário Guest / Administrator ou companyRef divergente -> PermissionError
        self.modules["frappe"].session.user = "Administrator"
        with self.assertRaises(self.modules["frappe"].PermissionError):
            self.finance.list_invoices(self.SITE_ID, self.COMPANY, self.ACTOR_ID)

        self.modules["frappe"].session.user = self.erp.user
        with self.assertRaises(self.modules["frappe"].PermissionError):
            self.finance.list_invoices(self.SITE_ID, "Loja B Outra Ltda", self.ACTOR_ID)

    def test_totals_cover_all_201_invoices_including_old_open_with_pagination(self):
        self.erp.invoices.clear()
        self.erp.invoice_items.clear()
        # 200 faturas recentes + 1 fatura antiga de 2024 ainda em aberto = 201 títulos (R$ 201.000,00)
        for i in range(1, 201):
            self.erp.add_invoice(
                f"ACC-SINV-2026-{i:05d}",
                posting_date="2026-12-10",
                due_date="2026-12-25",
                total=1000.0,
            )
        self.erp.add_invoice(
            "ACC-SINV-2024-00001",
            posting_date="2024-03-10",
            due_date="2024-04-10",
            total=1000.0,
        )

        page1 = self.finance.list_invoices(
            self.SITE_ID, self.COMPANY, self.ACTOR_ID, page=1, pageSize=20
        )
        self.assertEqual(len(page1["items"]), 20)
        self.assertEqual(page1["pagination"]["totalItems"], 201)
        self.assertEqual(page1["pagination"]["totalPages"], 11)
        self.assertTrue(page1["pagination"]["hasNextPage"])
        self.assertFalse(page1["pagination"]["hasPreviousPage"])
        self.assertEqual(page1["summary"]["totalBilledMinor"], 20_100_000)
        self.assertEqual(page1["summary"]["totalOutstandingMinor"], 20_100_000)
        self.assertEqual(page1["summary"]["openInvoices"], 201)
        self.assertEqual(page1["summary"]["overdueInvoices"], 1)
        self.assertEqual(page1["summary"]["totalOverdueMinor"], 100_000)

        page11 = self.finance.list_invoices(
            self.SITE_ID, self.COMPANY, self.ACTOR_ID, page=11, pageSize=20
        )
        self.assertEqual(len(page11["items"]), 1)
        self.assertEqual(page11["items"][0]["id"], "ACC-SINV-2024-00001")
        self.assertEqual(page11["summary"]["totalOutstandingMinor"], 20_100_000)

        # Filtro por período de emissão não descarta título antigo ainda em aberto na carteira
        summary = self.finance.receivables_summary(
            self.SITE_ID,
            self.COMPANY,
            self.ACTOR_ID,
            fromDate="2026-12-01",
            toDate="2026-12-16",
        )
        self.assertEqual(summary["kpis"]["billedMinor"], 20_000_000)
        self.assertEqual(summary["kpis"]["outstandingMinor"], 20_100_000)
        self.assertEqual(summary["kpis"]["openInvoices"], 201)
        self.assertEqual(summary["kpis"]["overdueMinor"], 100_000)

    def test_large_monetary_values_and_transaction_vs_aggregate_limits(self):
        self.erp.invoices.clear()
        self.erp.invoice_items.clear()
        self.erp.add_invoice("ACC-SINV-BIG-1", total=5_000_000.00)
        self.erp.add_invoice("ACC-SINV-BIG-2", total=5_000_000.00)

        listed = self.finance.list_invoices(self.SITE_ID, self.COMPANY, self.ACTOR_ID)
        self.assertEqual(listed["summary"]["totalBilledMinor"], 1_000_000_000)
        self.assertEqual(listed["summary"]["totalOutstandingMinor"], 1_000_000_000)

        summary = self.finance.receivables_summary(self.SITE_ID, self.COMPANY, self.ACTOR_ID)
        self.assertEqual(summary["kpis"]["billedMinor"], 1_000_000_000)
        self.assertEqual(summary["kpis"]["outstandingMinor"], 1_000_000_000)

        # Limite de transação: R$ 999.999.999,99 válido; acima rejeitado explicitamente
        self.erp.add_invoice("ACC-SINV-MAX-1", total=Decimal("999999999.99"))
        summary_max = self.finance.receivables_summary(self.SITE_ID, self.COMPANY, self.ACTOR_ID)
        self.assertEqual(summary_max["kpis"]["billedMinor"], 100_999_999_999)

        with self.assertRaises(self.finance.BadRequest):
            self.finance.record_payment(
                siteId=self.SITE_ID,
                companyRef=self.COMPANY,
                actorId=self.ACTOR_ID,
                invoiceRef="ACC-SINV-MAX-1",
                idempotencyKey="key-over-tx-limit",
                amountMinor=100_000_000_000,
                paymentDate="2026-12-16",
                paymentMode="PIX",
            )

        self.erp.add_invoice("ACC-SINV-OVER-TX", total=Decimal("1000000000.00"))
        with self.assertRaises(self.finance.Unavailable):
            self.finance.list_invoices(self.SITE_ID, self.COMPANY, self.ACTOR_ID)

    def test_fractional_quantity_and_partially_paid_overdue_invoice(self):
        self.erp.invoices.clear()
        self.erp.invoice_items.clear()
        self.erp.add_invoice(
            "ACC-SINV-FRAC-001",
            posting_date="2026-12-01",
            due_date="2026-12-05",
            total=173.45,
            items=[
                {
                    "item_code": "HORA-CONS",
                    "item_name": "Consultoria por hora",
                    "description": "Consultoria por hora",
                    "uom": "Hora",
                    "qty": 1.5,
                    "rate": 100.0,
                    "amount": 150.0,
                },
                {
                    "item_code": "KM-ROD",
                    "item_name": "Deslocamento",
                    "description": "Deslocamento",
                    "uom": "Km",
                    "qty": 2.345,
                    "rate": 10.0,
                    "amount": 23.45,
                },
            ],
        )
        self.finance.record_payment(
            siteId=self.SITE_ID,
            companyRef=self.COMPANY,
            actorId=self.ACTOR_ID,
            actorName="Marina Gestora",
            invoiceRef="ACC-SINV-FRAC-001",
            idempotencyKey="key-frac-50",
            amountMinor=5000,
            paymentDate="2026-12-16",
            paymentMode="PIX",
        )

        detail = self.finance.get_invoice(
            self.SITE_ID, self.COMPANY, self.ACTOR_ID, "ACC-SINV-FRAC-001"
        )
        inv = detail["invoice"]
        self.assertEqual(inv["lines"][0]["quantity"], 1.5)
        self.assertEqual(inv["lines"][0]["quantityDecimal"], "1.5")
        self.assertEqual(inv["lines"][0]["subtotalMinor"], 15000)
        self.assertEqual(inv["lines"][1]["quantityDecimal"], "2.345")
        self.assertEqual(inv["lines"][1]["subtotalMinor"], 2345)
        self.assertEqual(inv["paymentStatus"], "partially_paid")
        self.assertEqual(inv["dueStatus"], "overdue")
        self.assertTrue(inv["isOverdue"])
        self.assertEqual(inv["daysOverdue"], 11)
        self.assertEqual(inv["outstandingMinor"], 12345)

        for kwargs in (
            {"status": "overdue"},
            {"overdueOnly": True},
            {"paymentStatus": "partially_paid", "overdueOnly": True},
        ):
            filtered = self.finance.list_invoices(
                self.SITE_ID, self.COMPANY, self.ACTOR_ID, **kwargs
            )
            self.assertEqual(len(filtered["items"]), 1)
            self.assertEqual(filtered["summary"]["overdueInvoices"], 1)
            self.assertEqual(filtered["summary"]["partiallyPaidInvoices"], 1)
            self.assertEqual(filtered["summary"]["partiallyPaidOverdueInvoices"], 1)
            self.assertEqual(filtered["summary"]["totalOverdueMinor"], 12345)

    def test_indicator_consistency_unavailable_expenses_and_customer_verification(self):
        self.erp.submit_desk_payment(invoice_name="ACC-SINV-2026-00001", amount=400.0)
        summary = self.finance.receivables_summary(
            self.SITE_ID,
            self.COMPANY,
            self.ACTOR_ID,
            customerRefs=["CUST-01", "CUST-INEXISTENTE"],
        )
        self.assertEqual(summary["kpis"]["billedMinor"], 100000)
        self.assertEqual(summary["kpis"]["revenueMinor"], 100000)
        self.assertEqual(summary["kpis"]["receivedMinor"], 40000)
        self.assertEqual(summary["kpis"]["outstandingMinor"], 60000)
        self.assertEqual(summary["kpis"]["receivablesMinor"], 60000)
        self.assertIsNone(summary["kpis"]["expensesMinor"])
        self.assertEqual(summary["kpis"]["expensesStatus"], "unavailable")
        self.assertIsNone(summary["kpis"]["netResultMinor"])
        self.assertEqual(summary["kpis"]["netResultStatus"], "unavailable")
        self.assertTrue(all(pt["expensesMinor"] is None for pt in summary["monthlySeries"]))
        self.assertEqual(summary["verifiedCustomerRefs"], ["CUST-01"])

        customers = self.finance.list_customers(self.SITE_ID, self.COMPANY, self.ACTOR_ID)
        self.assertEqual(customers["items"][0]["customerId"], "CUST-01")

    def test_site_scope_idempotency_cross_doc_and_tampered_config_fail_closed(self):
        self.erp.add_invoice("ACC-SINV-2026-00002", total=500.0)
        res = self.finance.record_payment(
            siteId=self.SITE_ID,
            companyRef=self.COMPANY,
            actorId=self.ACTOR_ID,
            actorName="Marina Gestora",
            invoiceRef="ACC-SINV-2026-00001",
            idempotencyKey="key-single-scope",
            amountMinor=10000,
            paymentDate="2026-12-16",
            paymentMode="PIX",
        )
        self.assertEqual(res["meta"]["integrationUser"], self.erp.user)
        self.assertNotIn("api_key", json.dumps(res))
        self.assertNotIn("api_secret", json.dumps(res))

        # Reusar a mesma idempotencyKey em outra fatura no mesmo site/empresa -> 409 IDEMPOTENCY_CONFLICT
        with self.assertRaises(self.modules["werkzeug.exceptions"].Conflict) as ctx:
            self.finance.record_payment(
                siteId=self.SITE_ID,
                companyRef=self.COMPANY,
                actorId=self.ACTOR_ID,
                invoiceRef="ACC-SINV-2026-00002",
                idempotencyKey="key-single-scope",
                amountMinor=10000,
                paymentDate="2026-12-16",
                paymentMode="PIX",
            )
        self.assertEqual(ctx.exception.get_response().get_json(), {"message": {"code": "IDEMPOTENCY_CONFLICT"}})
        self.assertEqual(len(self.erp.payment_entries), 1)

        # Customer do escritório informado como companyRef -> PermissionError
        with self.assertRaises(self.modules["frappe"].PermissionError):
            self.finance.list_invoices(self.SITE_ID, "CUST-01", self.ACTOR_ID)

        # Payment Entry divergente retornado por get_payment_entry não é inserido nem submetido
        orig_gpe = self.modules["erpnext.accounts.doctype.payment_entry.payment_entry"].get_payment_entry
        def bad_gpe(dt, dn, party_amount=None, bank_account=None):
            pe = orig_gpe(dt, dn, party_amount=party_amount, bank_account=bank_account)
            pe.company = "Loja B Outra Ltda"
            return pe
        self.modules["erpnext.accounts.doctype.payment_entry.payment_entry"].get_payment_entry = bad_gpe
        try:
            with self.assertRaises(self.finance.Unavailable):
                self.finance.record_payment(
                    siteId=self.SITE_ID,
                    companyRef=self.COMPANY,
                    actorId=self.ACTOR_ID,
                    invoiceRef="ACC-SINV-2026-00002",
                    idempotencyKey="key-bad-pe-company",
                    amountMinor=10000,
                    paymentDate="2026-12-16",
                    paymentMode="PIX",
                )
            self.assertEqual(len(self.erp.payment_entries), 1)
        finally:
            self.modules["erpnext.accounts.doctype.payment_entry.payment_entry"].get_payment_entry = orig_gpe

        # Site desabilitado ou configurado como escritório falha fechado
        self.erp.conf["kalkulisto_finance"]["enabled"] = False
        with self.assertRaises(self.finance.Unavailable):
            self.finance.list_invoices(self.SITE_ID, self.COMPANY, self.ACTOR_ID)
        self.erp.conf["kalkulisto_finance"]["enabled"] = True

        self.erp.conf["kalkulisto_finance"]["site_role"] = "office"
        with self.assertRaises(self.modules["frappe"].PermissionError):
            self.finance.list_invoices(self.SITE_ID, self.COMPANY, self.ACTOR_ID)
