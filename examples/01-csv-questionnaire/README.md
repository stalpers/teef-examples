# 01: Build a package from a questionnaire CSV

Your answers to a customer's security questionnaire often live in a spreadsheet. This example
turns such a spreadsheet, saved as CSV, into a TEEF package, and then reads the package back
the way your customer will.

## Run it

From the repository root:

```text
uv run python examples/01-csv-questionnaire/build_package.py
```

```text
VALID  out/package.zip
0 errors, 0 warnings
```

Use your own files with `--csv answers.csv --out my-package.zip`.

## What is in this folder

| File | Purpose |
|---|---|
| `questionnaire.csv` | Eight sample answers, one or more for every response status |
| `files/subprocessors.json` | A subprocessor list attached to the package as a file |
| `build_package.py` | The script, meant to be read top to bottom |

## The CSV columns

The first row names the columns. Their order does not matter, but all seven must be there.
Empty cells mean "not given", and empty rows are skipped. Columns may be separated by `,` or,
as Excel does with German, French or Swiss settings, by `;`. Save the file as UTF-8 (in
Excel: "CSV UTF-8").

| Column | Content |
|---|---|
| `question_id` | The question's ID in your customer's questionnaire, such as `RES-03` |
| `question_text` | The question as asked. Optional, helps the reader |
| `status` | `answered`, `reference`, `unknown`, `notApplicable` or `withheld` |
| `answer` | The answer, for `answered` rows only |
| `answer_type` | How to read `answer`: `text`, `bool`, `number` or `list`. Empty means `text` |
| `note` | A remark for the reader, for example why a question does not apply |
| `evidence_ids` | IDs of evidence items supporting the response, separated by `;` |

CSV cells are always text, but a TEEF answer can be a string, a boolean, a number, or a list
of choice codes. `answer_type` says which, so nothing is guessed:

- `bool` accepts `true` or `false`, in any case (spreadsheets write `TRUE`). A text answer
  `yes` stays text.
- `number` gives a whole number such as `24`, or a decimal such as `99.9`. Use a dot as the
  decimal point.
- `list` splits the cell on `;`, so `CH;DE` becomes `["CH", "DE"]`.

## How the statuses work

TEEF checks that each row's fields fit its status:

| Status | Must have | Must not have |
|---|---|---|
| `answered` | an answer | |
| `reference` | `evidence_ids`, the evidence is the answer | an answer |
| `unknown`, `notApplicable`, `withheld` | | an answer or `evidence_ids` |

A `note` is allowed with every status, and is the place to explain an `unknown`,
`notApplicable` or `withheld` response.

## Where the evidence comes from

The evidence that `evidence_ids` refers to is declared in `build_package()`, in Python, so you
can see how each kind is built:

- `policy` is written straight into the manifest with `InlineContent`.
- `subprocessors` is a file. `attach_file` copies it into the package and records its path,
  media type and SHA-256 digest.

Each item names its issuer and its scope. To add your own, call `add_evidence` or
`attach_file` with a new `id` and use that ID in the CSV.

## When something is wrong

The script stops before writing anything and tells you what to fix:

- A problem in a CSV row names the line, for example
  `questionnaire.csv: line 3: a bool answer must be true or false, not 'yes'`.
- A broken TEEF rule shows its rule ID. For example, `reference` without `evidence_ids` is
  TEEF-ANS-04, and an `evidence_ids` entry that matches no evidence item is TEEF-REF-06.

The exit code is 0 for a valid package, 1 when teef finds the package invalid, and 2 for a
problem in the CSV. The rules are explained in the
[TEEF specification](https://github.com/stalpers/TEEF/blob/main/docs/architecture.md).

## Next steps

- Check a package with the teef command line: `uv run teef verify out/package.zip`, or add
  `--html report.html` for the review report your customer sees.
- Sign and encrypt it, see the
  [teef README](https://github.com/stalpers/pyTEEF#sign-and-encrypt).
