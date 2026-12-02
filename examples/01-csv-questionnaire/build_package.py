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

import argparse
import csv
import math
import sys
from datetime import date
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
        # Excel with German, French or Swiss settings separates columns with ";".
        header = f.readline()
        delimiter = ";" if header.count(";") > header.count(",") else ","
        f.seek(0)
        reader = csv.DictReader(f, delimiter=delimiter)
        columns = [name.strip() for name in reader.fieldnames or []]
        missing = [name for name in REQUIRED_COLUMNS if name not in columns]
        if missing:
            raise CsvError(1, f"missing column(s): {', '.join(missing)}")
        reader.fieldnames = columns

        responses = []
        for row in reader:
            cells = {name: (row.get(name) or "").strip() for name in REQUIRED_COLUMNS}
            if not any(cells.values()):
                continue  # spreadsheets often export empty rows at the end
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


# --- building the package -----------------------------------------------------------

EXAMPLE_DIR = Path(__file__).resolve().parent
DEFAULT_CSV = EXAMPLE_DIR / "questionnaire.csv"
DEFAULT_OUT = Path("out/package.zip")

# The questionnaire you are answering: its URI and version come from your customer.
QUESTIONNAIRE_ID = "https://buyer.example/questionnaires/cloud-due-diligence"
QUESTIONNAIRE_VERSION = "2026-11"

SUPPLIER = teef.Organization(
    name="Example Supplier AG", identifier="https://supplier.example/id/ag"
)
SERVICE_SCOPE = "Example Cloud Backup, production environment"


def build_package(csv_path: Path) -> teef.Package:
    """Create the package: who publishes it, what it is about, the evidence and the answers."""
    package = teef.Package(
        publisher=SUPPLIER,
        subject=teef.Subject(organization=SUPPLIER, service="Example Cloud Backup"),
    )

    # Evidence written directly into the manifest, here a short policy summary.
    package.add_evidence(
        teef.Evidence(
            id="policy",
            kind="policy",
            title="Backup and recovery policy summary",
            issuer=SUPPLIER,
            scope=SERVICE_SCOPE,
            content=teef.InlineContent(
                text="Backups run every 24 hours and are kept for 90 days. Restores are "
                "tested every quarter, with a full restore test once a year."
            ),
        )
    )

    # Evidence carried as a file. teef copies it into the package and records its
    # path, media type and SHA-256 digest.
    package.attach_file(
        id="subprocessors",
        kind="subprocessor-list",
        title="Subprocessor list, November 2026",
        source=EXAMPLE_DIR / "files" / "subprocessors.json",
        issuer=SUPPLIER,
        scope=SERVICE_SCOPE,
        valid_from=date(2026, 11, 1),
    )

    # The answers from the CSV. Their evidence_ids must match the evidence IDs above.
    package.add_questionnaire(
        teef.Questionnaire(
            id=QUESTIONNAIRE_ID,
            version=QUESTIONNAIRE_VERSION,
            responses=load_responses(csv_path),
        )
    )
    return package


# --- writing and checking it --------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("--csv", type=Path, default=DEFAULT_CSV, help="questionnaire CSV file")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="package ZIP to write")
    args = parser.parse_args(argv)

    try:
        package = build_package(args.csv)
    except CsvError as err:
        print(f"{args.csv}: {err}", file=sys.stderr)
        return 2
    except UnicodeDecodeError:
        print(f"{args.csv}: not UTF-8 text, save it as 'CSV UTF-8'", file=sys.stderr)
        return 2
    except OSError as err:
        print(f"{args.csv}: cannot read the file: {err.strerror}", file=sys.stderr)
        return 2

    # write_zip checks the package first and writes nothing when a TEEF rule is broken.
    args.out.parent.mkdir(parents=True, exist_ok=True)
    try:
        package.write_zip(args.out)
    except teef.PackageValidationError as err:
        print(f"The package was not written: {err}", file=sys.stderr)
        return 1

    # Read the package back the way a recipient would, and show what they will see.
    result = teef.read(args.out)
    print(f"{'VALID' if result.valid else 'INVALID'}  {args.out}")
    print(f"{len(result.errors)} errors, {len(result.warnings)} warnings")
    for finding in result.findings:
        print(f"  {finding.rule_id}  {teef.rule_title(finding.rule_id)}: {finding.message}")
    return 0 if result.valid else 1


if __name__ == "__main__":
    raise SystemExit(main())
