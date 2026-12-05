"""Check units in a synthetic quantity handoff, with exact decimal arithmetic."""
import argparse
from decimal import Decimal, localcontext
import json
from pathlib import Path
import re
import sys

# Exact SI factors; do not infer units from line text or quantity magnitude.
UNITS = {
    "ea": ("count", Decimal("1")),
    "mm": ("length", Decimal("0.001")), "cm": ("length", Decimal("0.01")),
    "m": ("length", Decimal("1")), "ft": ("length", Decimal("0.3048")),
    "cm2": ("area", Decimal("0.0001")), "m2": ("area", Decimal("1")),
    "ft2": ("area", Decimal("0.09290304")),
    "cm3": ("volume", Decimal("0.000001")), "m3": ("volume", Decimal("1")),
    "ft3": ("volume", Decimal("0.028316846592")),
}
# Canonical destination units avoid nonterminating divisions and hidden rounding.
TARGETS = {"ea", "m", "m2", "m3"}
ALIASES = {"m²": "m2", "m³": "m3", "ft²": "ft2", "ft³": "ft3", "cm²": "cm2", "cm³": "cm3"}
ROW_KEYS = {"line_id", "expected_unit", "source_unit", "quantity"}
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,39}")
Q = re.compile(r"(?:0|[1-9][0-9]{0,11})(?:\.[0-9]{1,8})?")


def unique(pairs):
    obj = {}
    for key, val in pairs:
        if key in obj:
            raise ValueError(f"duplicate JSON key: {key}")
        obj[key] = val
    return obj


def reject_constant(value):
    raise ValueError(f"unsupported JSON constant: {value}")


def unit(value):
    if not isinstance(value, str) or len(value) > 12 or any(
            c < " " or "\ud800" <= c <= "\udfff" for c in value):
        raise ValueError("unit must be a short string without control codes or surrogate characters")
    return ALIASES.get(value, value)


def evaluate(rows):
    if not isinstance(rows, list) or not rows or len(rows) > 1000:
        raise ValueError("input must be a nonempty list with at most 1000 lines")
    results, seen = [], set()
    for row in rows:
        if not isinstance(row, dict) or set(row) != ROW_KEYS:
            raise ValueError("each line must contain exactly line_id, expected_unit, source_unit, quantity")
        ident = row["line_id"]
        if not isinstance(ident, str) or not ID.fullmatch(ident) or ident in seen:
            raise ValueError("line_id must be unique and match the documented format")
        seen.add(ident)
        target = unit(row["expected_unit"])
        if target not in TARGETS:
            raise ValueError(f"{ident}: expected_unit must be one of ea, m, m2, m3")
        raw = row["quantity"]
        if not isinstance(raw, str) or not Q.fullmatch(raw):
            raise ValueError(f"{ident}: quantity must be a nonnegative plain decimal string")
        amount = Decimal(raw)
        source = None if row["source_unit"] is None else unit(row["source_unit"])
        result = {"line_id": ident, "expected_unit": target, "source_unit": source,
                  "source_quantity": raw}
        if source is None:
            result.update(status="REVIEW", reason="missing_source_unit")
        elif source not in UNITS:
            result.update(status="REVIEW", reason="unsupported_source_unit")
        elif UNITS[source][0] != UNITS[target][0]:
            result.update(status="REVIEW", reason="dimension_mismatch")
        elif source == "ea" and amount != amount.to_integral_value():
            result.update(status="REVIEW", reason="fractional_count")
        else:
            with localcontext() as ctx:
                ctx.prec = 50
                decimal = format(amount * UNITS[source][1], "f")
            exact = decimal.rstrip("0").rstrip(".") if "." in decimal else decimal
            result.update(status="READY", reason="direct_match" if source == target else "exact_conversion",
                          normalized_quantity=exact)
        results.append(result)
    ready = sum(r["status"] == "READY" for r in results)
    return {"handoff": "READY" if ready == len(results) else "REVIEW",
            "ready": ready, "review": len(results) - ready, "lines": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture", type=Path)
    args = parser.parse_args()
    try:
        with args.fixture.open("rb") as fh:
            raw = fh.read(512001)
        if len(raw) > 512000:
            raise ValueError("fixture exceeds 512000 bytes")
        report = evaluate(json.loads(raw.decode("utf-8"), object_pairs_hook=unique,
                                     parse_constant=reject_constant))
    except (OSError, ValueError, RecursionError) as exc:
        print(f"Input error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["handoff"] == "READY" else 1


if __name__ == "__main__":
    sys.exit(main())
