# teef-examples: repo and CSV questionnaire example — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A new repo `teef-examples` whose first example turns a questionnaire CSV into a valid TEEF package with `teef` from PyPI.

**Architecture:** One uv project (not a package) at the repo root, depending on `teef>=0.1.3`. Each example is a folder under `examples/` holding a single tutorial-style script plus its sample data. Tests load the script by file path with `importlib` (the folder name has a hyphen) and call its functions.

**Tech Stack:** Python 3.11+, uv, teef (PyPI), pytest, ruff (line length 100), mypy --strict, GitHub Actions.

**Spec:** `docs/superpowers/specs/2026-12-02-teef-examples-design.md`

## Global Constraints

- `teef>=0.1.3` from PyPI; `uv.lock` must resolve teef from `https://pypi.org/simple`, never a path.
- Python `>=3.11`; `.python-version` is `3.12` (as pyTEEF).
- ruff: `line-length = 100`, `target-version = "py311"`, lint select `["E", "F", "I", "UP", "B", "SIM"]`.
- mypy `strict = true` over `examples` and `tests`.
- Licence Apache-2.0 (copy `LICENSE` from `C:\develop\TEEF Python\LICENSE`).
- No crypto code, no key material, no passwords in this version.
- CSV columns exactly: `question_id, question_text, status, answer, answer_type, note, evidence_ids`.
- `answer_type` values exactly: `text`, `bool`, `number`, `list`; lists and `evidence_ids` split on `;`.
- Fictional supplier: `Example Supplier AG`.
- Commit messages end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. No push without the user's OK.

## Review Focus

1. CSV saved by Excel carries a UTF-8 BOM → the first header must still read as `question_id` (open with `utf-8-sig`). Test in Task 2.
2. Excel writes booleans as `TRUE`/`FALSE` and pads cells with spaces → `bool` is case-insensitive and all cells are stripped. Test in Task 2.
3. A CSV missing a required column → one error naming the missing column, not a `KeyError`. Test in Task 2.
4. Script run from another working directory → default CSV and evidence paths resolve relative to the script file. Test in Task 3.
5. `--out` into a folder that does not exist → parent folders are created. Test in Task 3.

---

### Task 1: Repository scaffold

**Files:**
- Create: `pyproject.toml`, `.python-version`, `.gitignore`, `LICENSE`, `README.md` (stub: title, one paragraph, install), `tests/conftest.py`, `tests/test_scaffold.py`
- Already present: `docs/superpowers/specs/…-design.md`, this plan

**Interfaces:**
- Produces: fixture `load_example(name: str) -> types.ModuleType` in `tests/conftest.py`: `load_example("01-csv-questionnaire")` imports `examples/01-csv-questionnaire/build_package.py` via `importlib.util.spec_from_file_location` under module name `example_01_csv_questionnaire`, registering it in `sys.modules`. Exposed as a pytest fixture returning the loader function.

- [ ] **Step 1:** Write `pyproject.toml`: `[project] name = "teef-examples"`, `version = "0.0.0"`, `requires-python = ">=3.11"`, `dependencies = ["teef>=0.1.3"]`; `[dependency-groups] dev = ["pytest>=8", "ruff>=0.6", "mypy>=1.11"]`; `[tool.uv] package = false`; ruff and mypy as in Global Constraints (mypy `files = ["examples", "tests"]`, `plugins = ["pydantic.mypy"]`); pytest `testpaths = ["tests"]`. `.gitignore` = pyTEEF's Python and secrets sections plus `out/`.
- [ ] **Step 2:** Write `tests/test_scaffold.py::test_teef_comes_from_pypi`: parse `uv.lock` with `tomllib`, find the package named `teef`, assert `source == {"registry": "https://pypi.org/simple"}`; also assert `import teef` works and `teef.__version__ >= "0.1.3"` (compare as tuples of ints).
- [ ] **Step 3:** Run `uv sync`, then `uv run pytest -v`. Expected: PASS (1 test).
- [ ] **Step 4:** Run `uv run ruff check .` and `uv run mypy`. Expected: clean.
- [ ] **Step 5:** Commit everything: `Set up teef-examples repository`.

### Task 2: CSV → responses (example 01, parsing half)

**Files:**
- Create: `examples/01-csv-questionnaire/build_package.py` (parsing functions only in this task)
- Test: `tests/test_01_csv_questionnaire.py`

**Interfaces:**
- Consumes: `load_example` fixture (Task 1).
- Produces, in `build_package.py`:
  - `class CsvError(Exception)` with `__init__(self, line: int, message: str)`; `str(err)` is `"line {line}: {message}"`. Line numbers are physical CSV lines (header is line 1).
  - `REQUIRED_COLUMNS: tuple[str, ...]` = the seven columns in order.
  - `parse_answer(value: str, answer_type: str) -> bool | int | float | str | list[str] | None` — empty value → `None`; raises `ValueError` with a readable message on bad input.
  - `load_responses(csv_path: Path) -> list[teef.Response]` — raises `CsvError`.

- [ ] **Step 1: Write failing tests** (each loads the module via the fixture; CSVs written to `tmp_path`):
  - `test_parse_answer_types`: `("24","number")→24` (int), `("99.9","number")→99.9`, `("true","bool")→True`, `(" FALSE ","bool")→False`, `("a; b ;c","list")→["a","b","c"]`, `("Yes, daily","text")→"Yes, daily"`, `("","text")→None`.
  - `test_parse_answer_rejects`: `("yes","bool")`, `("1,5","number")`, `("x","date")` each raise `ValueError`.
  - `test_load_responses_all_statuses`: a 5-row CSV with one row per status (`answered` with number, `reference` with `evidence_ids="policy;subprocessors"`, `unknown`, `notApplicable` with a note, `withheld`) → 5 `teef.Response`s; reference row has `[r.evidence_id for r in evidence_refs] == ["policy","subprocessors"]`; empty cells become `None`.
  - `test_load_responses_bom_and_padding`: same CSV written with `encoding="utf-8-sig"` and a padded `" true "` bool cell → loads, answer is `True`.
  - `test_load_responses_bad_type_names_line`: row 3 has `answer_type=date` → `CsvError` whose message starts `"line 3:"`.
  - `test_load_responses_status_rule_names_line`: row 2 is `reference` with no `evidence_ids` → `CsvError` starting `"line 2:"` and containing `TEEF-ANS-04`.
  - `test_load_responses_missing_column`: header without `answer_type` → `CsvError` starting `"line 1:"` naming `answer_type`.
- [ ] **Step 2:** Run `uv run pytest tests/test_01_csv_questionnaire.py -v`. Expected: FAIL (file/functions missing).
- [ ] **Step 3:** Implement the three functions and `CsvError`. Use `csv.DictReader` on a file opened with `encoding="utf-8-sig", newline=""`; `reader.line_num` gives the line. Strip every cell. Pass `question_text`/`note` through as `None` when empty. Wrap `pydantic.ValidationError` (and `ValueError` from `parse_answer`) into `CsvError(line, str(err))`. Module docstring and short comments written as a tutorial.
- [ ] **Step 4:** Run the tests. Expected: PASS. Run `uv run ruff check .` and `uv run mypy`: clean.
- [ ] **Step 5:** Commit: `Add CSV parsing for the questionnaire example`.

### Task 3: Build, write and verify the package (example 01, second half)

**Files:**
- Modify: `examples/01-csv-questionnaire/build_package.py`
- Create: `examples/01-csv-questionnaire/questionnaire.csv`, `examples/01-csv-questionnaire/files/subprocessors.json`
- Test: `tests/test_01_csv_questionnaire.py`

**Interfaces:**
- Consumes: `load_responses`, `CsvError` (Task 2).
- Produces:
  - `EXAMPLE_DIR = Path(__file__).resolve().parent`; defaults `EXAMPLE_DIR / "questionnaire.csv"` and `Path("out/package.zip")` (relative to cwd — the output belongs to the user).
  - `QUESTIONNAIRE_ID = "https://buyer.example/questionnaires/cloud-due-diligence"`, `QUESTIONNAIRE_VERSION = "2026-11"`.
  - `build_package(csv_path: Path) -> teef.Package` — supplier `Organization(name="Example Supplier AG", identifier="https://supplier.example/id/ag")`, subject service `"Example Cloud Backup"`; evidence `policy` (kind `policy`, `InlineContent`, with `issuer` and `scope`) and `subprocessors` (kind `subprocessor-list`, `attach_file` from `EXAMPLE_DIR / "files/subprocessors.json"`, with `issuer`, `scope`, `valid_from=date(2026, 11, 1)`).
  - `main(argv: list[str] | None = None) -> int` — argparse `--csv`, `--out`; on `CsvError` prints `"{csv}: {err}"` to stderr, returns 2; creates `out.parent`; `write_zip`; `teef.read(out)`; prints `VALID`/`INVALID`, the path, then each warning as `rule_id  title  message`; returns 0 if valid else 1. `if __name__ == "__main__": raise SystemExit(main())`.

- [ ] **Step 1: Write failing tests:**
  - `test_main_builds_valid_package`: `monkeypatch.chdir(tmp_path)`; `main(["--out", str(tmp_path / "a" / "b" / "package.zip")])` returns 0; file exists (covers Review Focus 4 and 5).
  - `test_sample_package_contents`: after `main`, `teef.read(out)` is valid; `manifest.questionnaires[0].id == QUESTIONNAIRE_ID`; response count is 8; every status appears; at least one answer each of `bool`, `int`, `str`, `list`; `"evidence/subprocessors.json" in result.files`.
  - `test_main_reports_csv_error`: CSV with a bad `answer_type` → `main([...])` returns 2 and `capsys` stderr contains `"line "`.
- [ ] **Step 2:** Run the tests. Expected: FAIL.
- [ ] **Step 3:** Write `questionnaire.csv` with 8 rows: answered/number (RPO hours, 24, refs `policy`), answered/bool (encryption at rest, true), answered/list (hosting regions, `CH;DE`), answered/text (backup testing frequency), reference (subprocessors, `subprocessors`), notApplicable (on-premises, with note), unknown (with note), withheld (with note). Write a small `subprocessors.json` (2 fictional entries). Implement `build_package` and `main`.
- [ ] **Step 4:** Run `uv run pytest -v`, `uv run ruff check .`, `uv run mypy`. Expected: all pass/clean. Also run `uv run python examples/01-csv-questionnaire/build_package.py` from the repo root and check the output says `VALID`.
- [ ] **Step 5:** Commit: `Build and verify a TEEF package from the sample CSV`.

### Task 4: Documentation and CI

**Files:**
- Create: `examples/01-csv-questionnaire/README.md`, `.github/workflows/ci.yml`
- Modify: `README.md`

- [ ] **Step 1:** Example README: what it shows, how to run it, the CSV columns table (with the `answer_type` rules and `;` splitting), how each status maps to TEEF, where evidence is declared and how to change it, what the output means.
- [ ] **Step 2:** Top README: purpose (examples for teef from PyPI, first audience supplier developers), `uv sync` / `pip install teef`, list of examples, development commands, links to spec (stalpers/TEEF) and library (stalpers/pyTEEF), licence.
- [ ] **Step 3:** `ci.yml`: on push and pull_request; `actions/checkout@v4`, `astral-sh/setup-uv@v6`; matrix python `3.11`, `3.12`, `3.13` via `uv sync --locked --python ${{ matrix.python }}`; run ruff, mypy, pytest; `permissions: contents: read`.
- [ ] **Step 4:** Run `uv run pytest -v && uv run ruff check . && uv run mypy`. Expected: clean.
- [ ] **Step 5:** Commit: `Document the CSV example and add CI`.
