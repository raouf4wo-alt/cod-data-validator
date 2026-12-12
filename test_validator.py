import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from cod_data_validator import Schema, validate_csv, validate_orders
from cod_data_validator.cli import main


class ValidatorTests(unittest.TestCase):
    def row(self, **kwargs):
        return dict(order_id="001", expected_amount="1.20", **kwargs)

    def test_valid_empty_and_optional_fields(self):
        self.assertEqual(validate_orders([]).to_dict()["total_count"], 0)
        report = validate_orders(
            [
                self.row(
                    phone="+213 (555) 000-001",
                    email="demo@example.invalid",
                    order_date="2024-02-29",
                    status="delivered",
                )
            ]
        )
        self.assertEqual(report.valid_count, 1)
        self.assertEqual(report.issues, ())

    def test_duplicate_whitespace_preserves_zeros(self):
        report = validate_orders(
            [
                self.row(),
                {"order_id": " 001 ", "expected_amount": "3"},
                {"order_id": "1", "expected_amount": "0"},
            ]
        )
        self.assertEqual(report.invalid_count, 1)
        self.assertEqual(report.issues[0].code, "duplicate")
        self.assertEqual(report.issues[0].row, 3)

    def test_all_rules_and_value_free_report(self):
        private = "private_customer_654321"
        report = validate_orders(
            [
                {
                    "order_id": "",
                    "expected_amount": "-2",
                    "phone": private,
                    "email": private,
                    "order_date": "2026-02-30",
                    "status": private,
                }
            ]
        )
        self.assertEqual(report.invalid_count, 1)
        self.assertEqual(len(report.issues), 6)
        self.assertNotIn(private, json.dumps(report.to_dict()))

    def test_invalid_amount_forms(self):
        for value in ["NaN", "Inf", "1e3", "1_000", "0.0000001", "-1", "", "１", 12.5]:
            with self.subTest(value=value):
                report = validate_orders([{"order_id": "a", "expected_amount": value}])
                self.assertEqual(report.invalid_count, 1)

    def test_phone_structure(self):
        for value in [
            "123",
            "++213555000001",
            "213+555000001",
            "1234567890123456",
            "５５５０００００１",
        ]:
            with self.subTest(value=value):
                self.assertEqual(validate_orders([self.row(phone=value)]).invalid_count, 1)

    def test_invalid_calendar_and_format_dates(self):
        for value in ["2023-02-29", "20260101", "2026-1-1", "0000-01-01"]:
            with self.subTest(value=value):
                self.assertEqual(validate_orders([self.row(order_date=value)]).invalid_count, 1)

    def test_custom_schema(self):
        schema = Schema(
            id_column="Ref",
            amount_column="Total",
            decimal_separator=",",
            statuses={"done"},
            require_phone=True,
        )
        report = validate_orders(
            [{"Ref": "x", "Total": "2,50", "status": "done", "phone": "0555000001"}], schema=schema
        )
        self.assertEqual(report.valid_count, 1)
        self.assertEqual(
            validate_orders([{"Ref": "x", "Total": "2,50"}], schema=schema).issues[0].code,
            "required",
        )

    def test_invalid_configuration(self):
        for kwargs in [
            {"id_column": "expected_amount"},
            {"amount_column": ""},
            {"statuses": set()},
            {"statuses": "done"},
            {"decimal_separator": ":"},
            {"statuses": {""}},
        ]:
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                Schema(**kwargs)

    def test_csv_physical_line_and_bom(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "input.csv"
            path.write_text(
                '\ufefforder_id,expected_amount,note\n001,2,"hello\nworld"\n001,3,x\n',
                encoding="utf-8",
            )
            report = validate_csv(path)
            self.assertEqual(report.issues[0].row, 4)
            self.assertEqual(report.total_count, 2)

    def test_structural_error_and_required_phone_header(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "input.csv"
            for text in [
                "order_id,expected_amount\na,1,extra\n",
                "order_id,order_id,expected_amount\na,a,1\n",
                "order_id\na\n",
                'order_id,expected_amount\n"a,1\n',
            ]:
                path.write_text(text)
                with self.subTest(text=text), self.assertRaises(ValueError):
                    validate_csv(path)
            path.write_text("order_id,expected_amount\na,1\n")
            with self.assertRaises(ValueError):
                validate_csv(path, schema=Schema(require_phone=True))

    def test_cli_codes_and_atomic_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            path, out = Path(tmp) / "in.csv", Path(tmp) / "out.json"
            path.write_text("order_id,expected_amount\na,1\na,2\n")
            self.assertEqual(main([str(path), "-o", str(out)]), 1)
            report = out.read_text()
            self.assertEqual(json.loads(report)["invalid_count"], 1)
            path.write_text("order_id,expected_amount\na,1,extra\n")
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(main([str(path), "-o", str(out)]), 2)
                self.assertEqual(main([str(path), "-o", str(path)]), 2)
                self.assertEqual(main([str(path), "--statuses", ""]), 2)
            self.assertEqual(out.read_text(), report)
            path.write_text("order_id,expected_amount\na,1\n")
            with contextlib.redirect_stdout(io.StringIO()) as stream:
                self.assertEqual(main([str(path)]), 0)
            self.assertEqual(json.loads(stream.getvalue())["valid_count"], 1)


if __name__ == "__main__":
    unittest.main()
