# teef examples

Runnable examples for [teef](https://pypi.org/project/teef/), the Python library for
[TEEF](https://github.com/stalpers/TEEF), the TPRM Evidence Exchange Format. TEEF packages
carry a supplier's questionnaire answers and evidence to the organisations assessing it.

These examples are for developers at suppliers learning to build TEEF packages. Each one is
a short script you can read top to bottom, run, and adapt to your own data. They use teef as
published on PyPI.

## Examples

| Example | Shows |
|---|---|
| [01-csv-questionnaire](examples/01-csv-questionnaire/) | Questionnaire answers from a CSV file, with inline and file evidence, written as a ZIP and read back with `teef.read()` |

## Install

With [uv](https://docs.astral.sh/uv/), from a clone of this repository:

```text
uv sync
uv run python examples/01-csv-questionnaire/build_package.py
```

Or with pip, in a virtual environment with Python 3.11 or later:

```text
pip install teef
python examples/01-csv-questionnaire/build_package.py
```

## Development

```text
uv run pytest
uv run ruff check .
uv run mypy
```

The tests run every example and check that the packages it writes are valid.

## See also

- [TEEF specification](https://github.com/stalpers/TEEF)
- [teef library](https://github.com/stalpers/pyTEEF)

## License

Apache License, Version 2.0. See [LICENSE](LICENSE).
