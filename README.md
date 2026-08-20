# mutate4python

`mutate4python` performs source-level mutation testing for Python projects. It changes one operator at a time, runs the test command, and restores the source file after every mutant.

Supported mutations include boolean constants, `and`/`or`, comparison operators, and arithmetic operators. Comments and string literals are not mutated because candidates come from Python's tokenizer.

## Install

```bash
pipx install git+https://github.com/lukasa1993/mutate4python.git
```

## Run

```bash
mutate4python --test-command "pytest -q"
```

Useful controls:

```bash
mutate4python --list
mutate4python --max-mutants 20 --timeout 15
mutate4python --json --manifest target/mutation/mutate4python.json
```

The command exits with status `2` when one or more mutants survive. It always restores the changed file, including when a test command times out.

## Development

```bash
python -m pip install -e . pytest
pytest -q
```
