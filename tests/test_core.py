from pathlib import Path

from mutate4python.core import collect_mutations, enumerate_mutations, run_mutations


def test_enumerates_tokens_not_comments(tmp_path: Path) -> None:
    source = tmp_path / "sample.py"
    source.write_text("def f(x):\n    # True == False\n    return x == 1 and True\n", encoding="utf-8")
    mutations = enumerate_mutations(source)
    pairs = {(m.original, m.replacement) for m in mutations}
    assert ("==", "!=") in pairs
    assert ("and", "or") in pairs
    assert ("True", "False") in pairs
    assert len(mutations) == 3


def test_mutant_is_restored(tmp_path: Path) -> None:
    source = tmp_path / "sample.py"
    original = "value = True\n"
    source.write_text(original, encoding="utf-8")
    mutation = enumerate_mutations(source)[0]
    results = run_mutations(tmp_path, [mutation], "python -c 'raise SystemExit(1)'", 5)
    assert results[0].status == "killed"
    assert source.read_text(encoding="utf-8") == original


def test_discovers_non_test_files(tmp_path: Path) -> None:
    (tmp_path / "app.py").write_text("value = True\n", encoding="utf-8")
    (tmp_path / "test_app.py").write_text("value = False\n", encoding="utf-8")
    assert len(collect_mutations(tmp_path)) == 1
