import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent


def line(**kwargs):
    return dict(line_id="fixture", expected_unit="m", source_unit="cm", quantity="240") | kwargs


def run(path):
    return subprocess.run([sys.executable, str(HERE / "unit_check.py"), str(path)],
                          cwd=HERE, capture_output=True, text=True, timeout=4)


class TestPublicEntryPoint(unittest.TestCase):
    def cli(self, value, raw=False):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "fixture.json"
            p.write_text(value if raw else json.dumps(value), encoding="utf-8")
            return run(p)

    def result(self, value, status):
        r = self.cli(value)
        self.assertEqual(r.returncode, status, r.stderr)
        self.assertFalse(r.stderr)
        return json.loads(r.stdout)

    def error(self, value, raw=False):
        r = self.cli(value, raw)
        self.assertEqual(r.returncode, 2)
        self.assertFalse(r.stdout)
        self.assertIn("Input error:", r.stderr)
        self.assertNotIn("Traceback", r.stderr)

    def test_demo_matches_committed_bytes(self):
        r = run(HERE / "demo.json")
        self.assertEqual(r.returncode, 1)
        self.assertEqual(r.stdout, (HERE / "demo-output.json").read_text())

    def test_ready_only(self):
        r = self.result([line()], 0)
        self.assertEqual((r["ready"], r["review"], r["handoff"]), (1, 0, "READY"))
        self.assertEqual(r["lines"][0]["normalized_quantity"], "2.4")

    def test_square_not_linear(self):
        r = self.result([line(source_unit="ft²")], 1)["lines"][0]
        self.assertEqual(r["reason"], "dimension_mismatch")
        self.assertNotIn("normalized_quantity", r)

    def test_missing_and_unknown_unit_are_distinct(self):
        r = self.result([line(source_unit=None), line(line_id="other", source_unit="CM")], 1)
        self.assertEqual([q["reason"] for q in r["lines"]],
                         ["missing_source_unit", "unsupported_source_unit"])

    def test_square_conversion_exact(self):
        r = self.result([line(expected_unit="m²", source_unit="ft²", quantity="100")], 0)["lines"][0]
        self.assertEqual(r["normalized_quantity"], "9.290304")

    def test_volume_conversion_exact(self):
        r = self.result([line(expected_unit="m³", source_unit="ft³", quantity="2")], 0)["lines"][0]
        self.assertEqual(r["normalized_quantity"], "0.056633693184")

    def test_tiny_round_trip_is_not_rounded_to_zero(self):
        r = self.result([line(expected_unit="m3", source_unit="cm3", quantity="0.00000001")],
                        0)["lines"][0]
        self.assertEqual(r["normalized_quantity"], "0.00000000000001")

    def test_quantity_zero_and_integer_suffix(self):
        r = self.result([line(source_unit="m", quantity="0.000"),
                         line(line_id="b", source_unit="m", quantity="100.000")], 0)
        self.assertEqual([x["normalized_quantity"] for x in r["lines"]], ["0", "100"])

    def test_fractional_counts_review(self):
        r = self.result([line(expected_unit="ea", source_unit="ea", quantity="3.5")], 1)
        self.assertEqual(r["lines"][0]["reason"], "fractional_count")

    def test_bad_numeric_values_fail_closed(self):
        for q in ["-3", "1e4", "NaN", "1000000000000", "0.000000001", True, 12, "1,20", "1."]:
            with self.subTest(q=q):
                self.error([line(quantity=q)])

    def test_invalid_expected_source_and_id(self):
        for kwargs in [dict(expected_unit="cm"), dict(source_unit=42), dict(line_id="bad id"),
                       dict(source_unit="\ud800"), dict(source_unit="\x00")]:
            with self.subTest(kwargs=kwargs):
                self.error([line(**kwargs)])

    def test_duplicate_line_id_fails_without_partial_handoff(self):
        self.error([line(), line()])

    def test_duplicate_json_key_and_invalid_json(self):
        self.error('[{"line_id":"a","line_id":"b"}]', True)
        self.error('[NaN]', True)
        self.error('[', True)

    def test_empty_or_bad_shape_never_green(self):
        for fixture in [[], {}, [1], [dict(line(), extra=True)]]:
            self.error(fixture)


if __name__ == "__main__":
    unittest.main()
