from __future__ import annotations

import io
import json
import os
import subprocess
import tokenize
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable, Sequence

EXCLUDED_DIRS = {".git", ".hg", ".mypy_cache", ".pytest_cache", ".ruff_cache", ".tox", ".venv", "build", "dist", "node_modules", "target", "venv"}
WORD_REPLACEMENTS = {
    "True": "False",
    "False": "True",
    "and": "or",
    "or": "and",
}
OP_REPLACEMENTS = {
    "==": "!=",
    "!=": "==",
    "<": "<=",
    "<=": "<",
    ">": ">=",
    ">=": ">",
    "+": "-",
    "-": "+",
    "*": "//",
    "//": "*",
    "%": "*",
}


@dataclass(frozen=True)
class Mutation:
    id: int
    file: str
    line: int
    column: int
    original: str
    replacement: str
    start: int
    end: int

    def public_dict(self) -> dict[str, object]:
        value = asdict(self)
        value.pop("start")
        value.pop("end")
        return value


@dataclass(frozen=True)
class MutationResult:
    mutation: Mutation
    status: str
    exit_code: int | None

    def to_dict(self) -> dict[str, object]:
        return {**self.mutation.public_dict(), "status": self.status, "exit_code": self.exit_code}


def discover_files(root: Path, filters: Sequence[str] = ()) -> list[Path]:
    files: list[Path] = []
    for directory, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in EXCLUDED_DIRS)
        for filename in sorted(filenames):
            if not filename.endswith(".py") or filename.startswith("test_") or filename.endswith("_test.py"):
                continue
            path = Path(directory, filename)
            relative = path.relative_to(root).as_posix()
            if filters and not any(fragment in relative for fragment in filters):
                continue
            files.append(path)
    return files


def _line_offsets(text: str) -> list[int]:
    offsets = [0]
    for index, character in enumerate(text):
        if character == "\n":
            offsets.append(index + 1)
    return offsets


def enumerate_mutations(path: Path, start_id: int = 1) -> list[Mutation]:
    text = path.read_text(encoding="utf-8")
    offsets = _line_offsets(text)
    mutations: list[Mutation] = []
    stream = io.StringIO(text).readline
    for token in tokenize.generate_tokens(stream):
        replacement: str | None = None
        if token.type == tokenize.NAME:
            replacement = WORD_REPLACEMENTS.get(token.string)
        elif token.type == tokenize.OP:
            replacement = OP_REPLACEMENTS.get(token.string)
        if replacement is None:
            continue
        line, column = token.start
        end_line, end_column = token.end
        if line != end_line:
            continue
        absolute_start = offsets[line - 1] + column
        absolute_end = offsets[end_line - 1] + end_column
        mutations.append(
            Mutation(
                id=start_id + len(mutations),
                file=path.as_posix(),
                line=line,
                column=column + 1,
                original=token.string,
                replacement=replacement,
                start=absolute_start,
                end=absolute_end,
            )
        )
    return mutations


def collect_mutations(root: Path, filters: Sequence[str] = ()) -> list[Mutation]:
    mutations: list[Mutation] = []
    for path in discover_files(root, filters):
        mutations.extend(enumerate_mutations(path, len(mutations) + 1))
    return mutations


def run_mutations(
    root: Path,
    mutations: Iterable[Mutation],
    test_command: str,
    timeout_seconds: float,
    max_mutants: int | None = None,
) -> list[MutationResult]:
    results: list[MutationResult] = []
    for mutation in mutations:
        if max_mutants is not None and len(results) >= max_mutants:
            break
        path = Path(mutation.file)
        if not path.is_absolute():
            path = root / path
        original_text = path.read_text(encoding="utf-8")
        mutated = original_text[: mutation.start] + mutation.replacement + original_text[mutation.end :]
        path.write_text(mutated, encoding="utf-8")
        try:
            try:
                completed = subprocess.run(
                    test_command,
                    cwd=root,
                    shell=True,
                    check=False,
                    timeout=timeout_seconds,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                status = "survived" if completed.returncode == 0 else "killed"
                exit_code: int | None = completed.returncode
            except subprocess.TimeoutExpired:
                status = "killed"
                exit_code = None
        finally:
            path.write_text(original_text, encoding="utf-8")
        results.append(MutationResult(mutation, status, exit_code))
    return results


def write_manifest(path: Path, results: Iterable[MutationResult]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps([result.to_dict() for result in results], indent=2, sort_keys=True) + "\n", encoding="utf-8")
