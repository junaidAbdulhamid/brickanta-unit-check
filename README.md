# Quantity Unit Check

A standalone preflight for a fictional construction quantity handoff. An extracted number with the wrong unit should reach review, not silently enter a downstream worksheet. Inspired by [Brickanta's work with construction documents, tender analysis, and source-linked decisions](https://www.brickanta.com/). No affiliation, product integration, or product defects are claimed.

## Try it

Use Python 3.9+; there are no third-party dependencies or API calls.

```sh
python3 unit_check.py demo.json
python3 -m unittest -v
```

The demo intentionally exits **1**. Three lines are ready and two are flagged. One area converts from 100 ft² to exactly 9.290304 m². It will not convert ft² to m, or guess that an unlabelled six means six items. The exact output is in [demo-output.json](demo-output.json).

## Input and output

Provide a UTF-8 JSON array of line objects in handoff order (1–1,000 lines, up to 512,000 bytes):

| Key | Contract |
| --- | --- |
| `line_id` | Unique, case-sensitive, 1–40 ASCII letters, digits, dots, dashes or underscores; first character alphanumeric. |
| `expected_unit` | Canonical destination: `ea`, `m`, `m2`, or `m3`. |
| `source_unit` | An explicitly recorded unit string, or JSON `null` for missing. |
| `quantity` | Nonnegative plain decimal string; up to 12 whole digits and 8 decimals. No signs, grouping, leading zeros, or exponent. |

A ready line receives `normalized_quantity`, an exact decimal string expressed in the destination unit. A review line keeps its input quantity and gets a reason but no normalized quantity. The handoff is ready only if every line is ready. The allowlist is `ea`; `mm`, `cm`, `m`, `ft`; `cm2`, `m2`, `ft2`; `cm3`, `m3`, `ft3`. The superscript forms of square/cubic centimetres, metres, and feet are accepted. No case folding or fuzzy unit guesses. Feet use the exact international foot (0.3048 m); squared and cubed factors follow from that definition. Counts must be whole.

- **0:** valid input, all ready.
- **1:** valid input, one or more lines need review.
- **2:** invalid input or unreadable file; no partial report.

This is a unit-only check over synthetic, already extracted inputs. It does not parse actual drawings, measure anything, validate estimates, make engineering decisions, or give prices or construction advice. Matching units do not prove a quantity, document, or extraction is correct.
