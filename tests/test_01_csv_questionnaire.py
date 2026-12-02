"""Tests for examples/01-csv-questionnaire/build_package.py."""

from collections.abc import Callable
from pathlib import Path
from types import ModuleType

import pytest
import teef

HEADER = "question_id,question_text,status,answer,answer_type,note,evidence_ids\n"

ALL_STATUSES = (
    "RES-03,Recovery point objective in hours?,answered,24,number,,\n"
    "PRIV-02,Which subprocessors do you use?,reference,,,,policy;subprocessors\n"
    "SEC-09,Do you run a bug bounty?,unknown,,,Under review,\n"
    "OPS-04,On-premises deployment?,notApplicable,,,Cloud only,\n"
    "SEC-11,Penetration test results?,withheld,,,Shared under NDA,\n"
)

Loader = Callable[[str], ModuleType]


@pytest.fixture
def example(load_example: Loader) -> ModuleType:
    return load_example("01-csv-questionnaire")


def write_csv(tmp_path: Path, rows: str, *, header: str = HEADER, bom: bool = False) -> Path:
    path = tmp_path / "questionnaire.csv"
    path.write_text(header + rows, encoding="utf-8-sig" if bom else "utf-8", newline="")
    return path


@pytest.mark.parametrize(
    ("value", "answer_type", "expected"),
    [
        ("24", "number", 24),
        ("99.9", "number", 99.9),
        ("true", "bool", True),
        (" FALSE ", "bool", False),
        ("a; b ;c", "list", ["a", "b", "c"]),
        ("Yes, daily", "text", "Yes, daily"),
        ("", "text", None),
    ],
)
def test_parse_answer_types(
    example: ModuleType, value: str, answer_type: str, expected: object
) -> None:
    result = example.parse_answer(value, answer_type)
    assert result == expected
    assert type(result) is type(expected)


@pytest.mark.parametrize(
    ("value", "answer_type"), [("yes", "bool"), ("1,5", "number"), ("x", "date")]
)
def test_parse_answer_rejects(example: ModuleType, value: str, answer_type: str) -> None:
    with pytest.raises(ValueError):
        example.parse_answer(value, answer_type)


def test_load_responses_all_statuses(example: ModuleType, tmp_path: Path) -> None:
    responses = example.load_responses(write_csv(tmp_path, ALL_STATUSES))
    assert [r.status for r in responses] == [
        "answered",
        "reference",
        "unknown",
        "notApplicable",
        "withheld",
    ]
    assert responses[0].answer == 24
    assert responses[0].note is None
    assert [ref.evidence_id for ref in responses[1].evidence_refs] == ["policy", "subprocessors"]
    assert responses[1].answer is None
    assert responses[3].note == "Cloud only"


def test_load_responses_bom_and_padding(example: ModuleType, tmp_path: Path) -> None:
    rows = "SEC-01,Encryption at rest?,answered, true ,bool,,\n"
    (response,) = example.load_responses(write_csv(tmp_path, rows, bom=True))
    assert response.question_id == "SEC-01"
    assert response.answer is True


def test_load_responses_bad_type_names_line(example: ModuleType, tmp_path: Path) -> None:
    rows = "SEC-01,Encrypted?,answered,true,bool,,\nSEC-02,Since when?,answered,2020,date,,\n"
    with pytest.raises(example.CsvError) as err:
        example.load_responses(write_csv(tmp_path, rows))
    assert str(err.value).startswith("line 3:")


def test_load_responses_status_rule_names_line(example: ModuleType, tmp_path: Path) -> None:
    rows = "PRIV-02,Subprocessors?,reference,,,,\n"
    with pytest.raises(example.CsvError) as err:
        example.load_responses(write_csv(tmp_path, rows))
    assert str(err.value).startswith("line 2:")
    assert "TEEF-ANS-04" in str(err.value)


def test_load_responses_missing_column(example: ModuleType, tmp_path: Path) -> None:
    header = "question_id,question_text,status,answer,note,evidence_ids\n"
    rows = "RES-03,RPO?,answered,24,,\n"
    with pytest.raises(example.CsvError) as err:
        example.load_responses(write_csv(tmp_path, rows, header=header))
    assert str(err.value).startswith("line 1:")
    assert "answer_type" in str(err.value)


def test_main_builds_valid_package(
    example: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Run from another folder, into an output folder that does not exist yet.
    monkeypatch.chdir(tmp_path)
    out = tmp_path / "a" / "b" / "package.zip"
    assert example.main(["--out", str(out)]) == 0
    assert out.is_file()


def test_sample_package_contents(example: ModuleType, tmp_path: Path) -> None:
    out = tmp_path / "package.zip"
    assert example.main(["--out", str(out)]) == 0
    result = teef.read(out)
    assert result.valid
    assert result.manifest is not None
    assert result.manifest.questionnaires is not None
    (questionnaire,) = result.manifest.questionnaires
    assert questionnaire.id == example.QUESTIONNAIRE_ID
    assert len(questionnaire.responses) == 8
    statuses = {r.status for r in questionnaire.responses}
    assert statuses == {"answered", "reference", "unknown", "notApplicable", "withheld"}
    answer_types = {type(r.answer) for r in questionnaire.responses if r.answer is not None}
    assert {bool, int, str, list} <= answer_types
    assert "evidence/subprocessors.json" in result.files


def test_main_reports_csv_error(
    example: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    csv_path = write_csv(tmp_path, "SEC-02,Since when?,answered,2020,date,,\n")
    out = tmp_path / "package.zip"
    assert example.main(["--csv", str(csv_path), "--out", str(out)]) == 2
    assert "line 2:" in capsys.readouterr().err
    assert not out.exists()


def test_main_reports_unknown_evidence_id(
    example: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    csv_path = write_csv(tmp_path, "PRIV-02,Subprocessors?,reference,,,,no-such-evidence\n")
    out = tmp_path / "package.zip"
    assert example.main(["--csv", str(csv_path), "--out", str(out)]) == 1
    err = capsys.readouterr().err
    assert "TEEF-REF-06" in err
    assert "no-such-evidence" in err
    assert not out.exists()


def test_load_responses_semicolon_delimited(example: ModuleType, tmp_path: Path) -> None:
    # Excel with German or Swiss settings separates columns with ";" and quotes lists.
    header = HEADER.replace(",", ";")
    rows = 'OPS-02;Hosting countries?;answered;"CH;DE";list;;\n'
    (response,) = example.load_responses(write_csv(tmp_path, rows, header=header))
    assert response.answer == ["CH", "DE"]


def test_load_responses_skips_empty_rows(example: ModuleType, tmp_path: Path) -> None:
    rows = "RES-03,RPO?,answered,24,number,,\n,,,,,,\n , ,,,,,\n"
    responses = example.load_responses(write_csv(tmp_path, rows))
    assert [r.question_id for r in responses] == ["RES-03"]


def test_main_reports_missing_csv(
    example: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "package.zip"
    assert example.main(["--csv", str(tmp_path / "nope.csv"), "--out", str(out)]) == 2
    assert "nope.csv" in capsys.readouterr().err


def test_main_reports_non_utf8_csv(
    example: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    csv_path = tmp_path / "answers.csv"
    csv_path.write_bytes((HEADER + "SEC-01,Verschlüsselt?,answered,ja,text,,\n").encode("cp1252"))
    out = tmp_path / "package.zip"
    assert example.main(["--csv", str(csv_path), "--out", str(out)]) == 2
    assert "UTF-8" in capsys.readouterr().err
