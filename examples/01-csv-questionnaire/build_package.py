"""Build a TEEF package from questionnaire answers kept in a CSV file.

This example shows the path most suppliers start from: the answers to a customer's
questionnaire live in a spreadsheet, exported as CSV. The script

1. reads each CSV row into a ``teef.Response``,
2. declares the evidence the answers point to (in code, so you can see how),
3. writes the package as a ZIP file, and
4. reads the ZIP back with ``teef.read()`` to show that it is valid.

Run it from the repository root:

    uv run python examples/01-csv-questionnaire/build_package.py
"""

from __future__ import annotations

import csv
import math
from pathlib import Path

import pydantic
import teef

# --- reading the CSV ----------------------------------------------------------------

REQUIRED_COLUMNS: tuple[str, ...] = (
    "question_id",
    "question_text",
    "status",
    "answer",
    "answer_type",
    "note",
    "evidence_ids",
)

Answer = bool | int | float | str | list[str]


class CsvError(Exception):
    """A problem in the CSV file, with the line it was found on (the header is line 1)."""

    def __init__(self, line: int, message: str) -> None:
        super().__init__(f"line {line}: {message}")
        self.line = line


def split_list(value: str) -> list[str]:
    """Split a ``;``-separated cell into its non-empty, stripped parts."""
    return [part.strip() for part in value.split(";") if part.strip()]


def parse_answer(value: str, answer_type: str) -> Answer | None:
    """Turn a CSV cell into a typed TEEF answer.

    CSV cells are always text, but a TEEF answer can be a string, a boolean, a number,
    or a list of choice codes. The ``answer_type`` column says which one is meant, so
    the script never has to guess (a guess would turn the text answer "yes" into true).
    """
    value = value.strip()
    if answer_type not in ("text", "bool", "number", "list"):
        raise ValueError(f"unknown answer_type {answer_type!r}, use text, bool, number or list")
    if not value:
        return None
    if answer_type == "text":
        return value
    if answer_type == "bool":
        # Spreadsheet programs write TRUE and FALSE, so the case is ignored.
        if value.lower() not in ("true", "false"):
            raise ValueError(f"a bool answer must be true or false, not {value!r}")
        return value.lower() == "true"
    if answer_type == "number":
        try:
            number = int(value) if value.lstrip("+-").isdigit() else float(value)
        except ValueError:
            raise ValueError(f"not a number: {value!r} (use a dot as decimal point)") from None
        if not math.isfinite(number):
            raise ValueError(f"not a finite number: {value!r}")
        return number
    return split_list(value)


def validation_message(err: pydantic.ValidationError) -> str:
    """A one-line message from teef's validation error, keeping the TEEF rule ID."""
    return "; ".join(e["msg"].removeprefix("Value error, ") for e in err.errors())


def load_responses(csv_path: Path) -> list[teef.Response]:
    """Read every row of the CSV file into a ``teef.Response``.

    Raises ``CsvError`` naming the line of the first problem. teef itself checks the
    TEEF rules for each response, for example that a ``reference`` row points to
    evidence (rule TEEF-ANS-04); its message is passed on with the line number.
    """
    # utf-8-sig also reads files with the byte order mark that Excel writes.
    with csv_path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        columns = [name.strip() for name in reader.fieldnames or []]
        missing = [name for name in REQUIRED_COLUMNS if name not in columns]
        if missing:
            raise CsvError(1, f"missing column(s): {', '.join(missing)}")
        reader.fieldnames = columns

        responses = []
        for row in reader:
            cells = {name: (row.get(name) or "").strip() for name in REQUIRED_COLUMNS}
            try:
                evidence_ids = split_list(cells["evidence_ids"])
                responses.append(
                    teef.Response(
                        question_id=cells["question_id"],
                        question_text=cells["question_text"] or None,
                        status=cells["status"],  # teef checks it is a TEEF status
                        answer=parse_answer(cells["answer"], cells["answer_type"] or "text"),
                        note=cells["note"] or None,
                        evidence_refs=[teef.EvidenceRef(evidence_id=i) for i in evidence_ids]
                        or None,
                    )
                )
            except pydantic.ValidationError as err:
                raise CsvError(reader.line_num, validation_message(err)) from None
            except ValueError as err:
                raise CsvError(reader.line_num, str(err)) from None
        return responses
