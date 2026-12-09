"""Automated tests for the RepoMind MCP server.

Run from the Repomind folder with:
    python -m pytest -v

Most tests use tests/sample_repo, a small fake project whose contents we know exactly.
Edge-case tests build a throwaway repo in a temporary folder (pytest's `tmp_path`).
"""

from pathlib import Path

import pytest

import server
from server import get_symbol, list_files, list_symbols, read_file, repo_info, search_code

SAMPLE_REPO = Path(__file__).parent / "sample_repo"


@pytest.fixture(autouse=True)
def use_sample_repo(monkeypatch):
    """Point RepoMind at sample_repo for every test, even if REPOMIND_ROOT is set in the shell."""
    monkeypatch.setattr(server, "REPO_ROOT", SAMPLE_REPO.resolve())


@pytest.fixture
def temp_repo(tmp_path, monkeypatch):
    """Point RepoMind at an empty temporary folder. Tests add their own files to it."""
    monkeypatch.setattr(server, "REPO_ROOT", tmp_path.resolve())
    return tmp_path


# ---------- list_files ----------

def test_list_files_finds_python_files_in_subfolders():
    assert list_files() == "app.py\nutils/helpers.py"


def test_list_files_skips_junk_folders_and_non_python_files():
    result = list_files()
    assert "__pycache__" not in result
    assert "README.md" not in result


def test_list_files_reports_missing_repo_folder(monkeypatch):
    monkeypatch.setattr(server, "REPO_ROOT", Path("/does/not/exist"))
    assert "Repository folder not found" in list_files()


def test_list_files_empty_repo(temp_repo):
    assert list_files() == "No Python files found."


# ---------- read_file ----------

def test_read_file_adds_line_numbers():
    result = read_file("utils/helpers.py")
    assert result.splitlines()[0] == "1 | def add(a, b):"
    assert result.splitlines()[7] == '8 |     return f"Hello, {name}!"'


def test_read_file_missing_file():
    assert "File not found" in read_file("nope.py")


def test_read_file_blocks_path_traversal():
    assert "Access denied" in read_file("../../server.py")


def test_read_file_blocks_absolute_path_outside_repo():
    assert "Access denied" in read_file("/etc/passwd")


def test_read_file_rejects_folder():
    assert "File not found" in read_file("utils")


def test_read_file_empty_file(temp_repo):
    (temp_repo / "empty.py").write_text("")
    assert read_file("empty.py") == "'empty.py' is empty."


def test_read_file_survives_non_utf8_bytes(temp_repo):
    (temp_repo / "weird.py").write_bytes(b"x = '\xff\xfe'\n")
    assert read_file("weird.py").startswith("1 | x = ")


# ---------- search_code ----------

def test_search_code_returns_path_and_line_number():
    result = search_code("add")
    assert "app.py:9 | result = add(a, b)" in result
    assert "utils/helpers.py:1 | def add(a, b):" in result


def test_search_code_is_case_insensitive():
    assert 'utils/helpers.py:2 | """Add two numbers."""' in search_code("ADD")


def test_search_code_no_match():
    assert search_code("banana") == "No matches for 'banana'."


def test_search_code_empty_query():
    assert "provide some text" in search_code("   ")


def test_search_code_respects_max_results():
    result = search_code("a", max_results=3)
    lines = result.splitlines()
    assert len(lines) == 4  # 3 matches + the "showing 3 of N" note
    assert lines[-1].startswith("... showing 3 of")


def test_search_code_skips_junk_folders(temp_repo):
    (temp_repo / "__pycache__").mkdir()
    (temp_repo / "__pycache__" / "junk.py").write_text("secret_word = 1\n")
    assert search_code("secret_word") == "No matches for 'secret_word'."


# ---------- list_symbols ----------

def test_list_symbols_outline_with_line_ranges():
    assert list_symbols("app.py").splitlines() == [
        "class Calculator (lines 4-11)",
        "method Calculator.__init__ (lines 5-6)",
        "method Calculator.calculate (lines 8-11)",
        "function main (lines 14-17)",
    ]


def test_list_symbols_syntax_error(temp_repo):
    (temp_repo / "broken.py").write_text("def oops(:\n")
    assert "syntax error on line 1" in list_symbols("broken.py")


def test_list_symbols_file_without_functions(temp_repo):
    (temp_repo / "constants.py").write_text("PI = 3.14\n")
    assert "No classes or functions found" in list_symbols("constants.py")


def test_list_symbols_includes_decorator_and_async(temp_repo):
    (temp_repo / "deco.py").write_text(
        "import functools\n"          # 1
        "\n"                          # 2
        "@functools.cache\n"          # 3
        "def cached():\n"             # 4
        "    return 1\n"              # 5
        "\n"                          # 6
        "async def fetch():\n"        # 7
        "    return 2\n"              # 8
    )
    result = list_symbols("deco.py")
    assert "function cached (lines 3-5)" in result  # starts at the decorator, not the def
    assert "function fetch (lines 7-8)" in result


def test_list_symbols_blocks_path_traversal():
    assert "Access denied" in list_symbols("../../server.py")


# ---------- get_symbol ----------

def test_get_symbol_method_by_short_name():
    result = get_symbol("calculate")
    assert result.splitlines()[0] == "# method Calculator.calculate in app.py (lines 8-11)"
    assert "11 |         return result" in result


def test_get_symbol_method_by_full_name():
    assert "# method Calculator.calculate in app.py (lines 8-11)" in get_symbol("Calculator.calculate")


def test_get_symbol_function_in_subfolder():
    assert "# function add in utils/helpers.py (lines 1-3)" in get_symbol("add")


def test_get_symbol_not_found():
    assert "No class or function named 'banana' found" in get_symbol("banana")


def test_get_symbol_skips_broken_files(temp_repo):
    (temp_repo / "broken.py").write_text("def oops(:\n")
    (temp_repo / "good.py").write_text("def fine():\n    return 1\n")
    assert "# function fine in good.py (lines 1-2)" in get_symbol("fine")


def test_get_symbol_caps_results_at_five(temp_repo):
    for i in range(7):
        (temp_repo / f"mod{i}.py").write_text("def run():\n    pass\n")
    result = get_symbol("run")
    assert result.count("# function run") == 5
    assert "showing 5 of 7 matches" in result


# ---------- repo_info ----------

def test_repo_info_reports_root_and_file_count():
    result = repo_info()
    assert str(SAMPLE_REPO.resolve()) in result
    assert "Python files: 2" in result


def test_repo_info_missing_folder(monkeypatch):
    monkeypatch.setattr(server, "REPO_ROOT", Path("/does/not/exist"))
    assert "Repository folder not found" in repo_info()
