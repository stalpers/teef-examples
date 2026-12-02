# teef-examples: design

Date: 2026-12-02. Status: approved 2026-12-02.

## Intent

A public repository of runnable examples for `teef`, the Python library for TEEF
(TPRM Evidence Exchange Format), installed from PyPI. The first readers are
**developers at suppliers learning to build TEEF packages**. After reading and
running an example they should be able to adapt it to their own data and produce
a valid package. A recipient-side example (a standalone script verifying a
generated package) comes later.

## Goals (first version)

- One example, `01-csv-questionnaire`: questionnaire answers kept in a CSV file
  are turned into a TEEF package (`package.zip`), which is then read back with
  `teef.read()` to show it is valid.
- Runs with `teef` from PyPI (`teef>=0.1.3`), never a local checkout.
- Every example is covered by tests that run it and check the result.

## Non-goals (first version)

- Signing and encryption, certificates and assurance reports, GRC import,
  a spreadsheet (.xlsx) import, the standalone verify script. All later.
- A reusable library or a generic CSV converter. The examples teach; they
  are not a product.

## Anti-goals

- Hiding the teef API behind helper layers, so a reader cannot see how a
  package is built.
- Any crypto code of our own, key material in the repo, or passwords on the
  command line (applies once signing examples arrive).

## Approaches considered

- **A. One CSV for answers, evidence declared in Python (chosen).** Answers stay
  as data; the TEEF concepts (evidence, issuer, attached file) are visible in
  code. An explicit `answer_type` column avoids guessing types.
- B. Two CSVs (answers and evidence). Reusable as a converter, but most code is
  parsing and the API disappears behind it.
- C. Minimal CSV with text answers only, no evidence. Shortest, but skips
  `reference`, `notApplicable` and evidence links, where first packages fail.

## Repository

- Folder `C:\develop\teef-examples`, GitHub `stalpers/teef-examples`, public,
  Apache-2.0 (same as the spec and the library). Pushed only with the user's OK.
- Tooling as in pyTEEF: Python 3.11+, uv (not a package: `tool.uv.package =
  false`), ruff with line length 100, mypy --strict, pytest.
- GitHub Actions workflow running ruff, mypy and pytest (my call; cheap and
  shows the examples keep working against new teef releases).

```text
teef-examples/
  README.md               what this is, install, list of examples
  LICENSE
  pyproject.toml          dependency teef>=0.1.3; dev: pytest, ruff, mypy
  uv.lock
  .github/workflows/ci.yml
  docs/superpowers/specs/ this design
  examples/
    01-csv-questionnaire/
      README.md           walkthrough of the CSV columns and the script
      build_package.py
      questionnaire.csv
      files/subprocessors.json
  tests/
    test_01_csv_questionnaire.py
```

## Example 01: CSV questionnaire

**CSV columns:** `question_id, question_text, status, answer, answer_type, note,
evidence_ids`. Empty cells mean "not given".

- `answer_type` is one of `text`, `bool`, `number`, `list`. `bool` accepts only
  `true`/`false`; `number` becomes an int when it has no decimal point, else a
  float; `list` and `evidence_ids` are split on `;`.
- An unknown `answer_type` or a value that does not parse stops the script with
  a message naming the CSV line. Status rules (e.g. a `reference` row needs
  evidence and no answer) are left to teef, whose error is shown with the line.

**Sample rows (about six):** one per status (`answered`, `reference`,
`unknown`, `notApplicable`, `withheld`), with answered rows covering text,
bool, number and list, and evidence linked from at least one answered and one
reference row. Questionnaire ID and version are constants in the script.

**Evidence, in code:** an inline policy summary (`InlineContent`) and an
attached subprocessor list (`attach_file` from `files/subprocessors.json`).
The supplier is a fictional "Example Supplier AG".

**Script:** `uv run python examples/01-csv-questionnaire/build_package.py
[--csv PATH] [--out PATH]`, defaults to the sample CSV and
`out/package.zip`. It builds the package, writes it, reads it back with
`teef.read()`, prints the verdict and any warnings, and exits 1 if invalid.
Written top to bottom with short comments, readable as a tutorial.

## Tests

- Running the example writes a package that `teef.read()` reports valid, with
  the expected number of responses and correctly typed answers.
- A bad `answer_type` or unparseable value fails with the CSV line number.
- teef is resolved from PyPI (the lock file points to the registry).

## Left to the builder

Exact sample questions and wording, README prose, CI matrix (3.11 to 3.13).
