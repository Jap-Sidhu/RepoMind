from mcp.server.mcpserver import MCPServer
from pathlib import Path
import ast 
import os                                  

mcp = MCPServer("RepoMind")
DEFAULT_ROOT = Path(__file__).parent / "tests" / "sample_repo"
REPO_ROOT = Path(os.environ.get("REPOMIND_ROOT", DEFAULT_ROOT)).expanduser().resolve()
SKIP_DIRS = {".git", ".venv", "venv", "__pycache__", "node_modules"}  


@mcp.tool()
def say_hello(name: str) -> str:
    """Say hello to someone. Use this to check that RepoMind is working."""
    return f"Hello {name}, Repomind is running"

def python_files():
    """Return all Python file paths (relative to REPO_ROOT), skipping junk folders."""
    files = []
    for path in REPO_ROOT.rglob("*.py"):
        relative = path.relative_to(REPO_ROOT)

        skip = False
        for part in relative.parts:
            if part in SKIP_DIRS:
                skip = True
        if skip:
            continue

        files.append(relative)
    files.sort()
    return files

def check_path(path):
    """Return (file_path, None) if path is a safe, existing file in the repo.
    Otherwise return (None, error_message)."""
    root = REPO_ROOT.resolve()
    file_path = (root / path).resolve()
    if not file_path.is_relative_to(root):
        return None, f"Access denied: '{path}' is outside the repository."
    if not file_path.is_file():
        return None, f"File not found: '{path}'. Use list_files to see available files."
    return file_path, None


def find_symbols(tree):
    """Return a list of (name, kind, start_line, end_line) for every class, function and method."""
    symbols = []

    def visit(nodes, prefix):
        for node in nodes:
            if isinstance(node, ast.ClassDef):
                name = prefix + node.name
                start = min([node.lineno] + [d.lineno for d in node.decorator_list])
                symbols.append((name, "class", start, node.end_lineno))
                visit(node.body, name + ".")
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                name = prefix + node.name
                kind = "method" if prefix else "function"
                start = min([node.lineno] + [d.lineno for d in node.decorator_list])
                symbols.append((name, kind, start, node.end_lineno))

    visit(tree.body, "")
    return symbols




@mcp.tool()
def list_files() -> str:
    """List all Python files in the repository, as paths relative to the repo root."""
    if not REPO_ROOT.is_dir():
        return f"Repository folder not found: {REPO_ROOT}. Check the REPOMIND_ROOT setting."

    files = python_files()
    if not files:
        return "No Python files found."
    return "\n".join(str(f) for f in files)


@mcp.tool()
def read_file(path: str) -> str:
    """Read a file from the repository and return its contents with line numbers.
    `path` is relative to the repo root, e.g. 'utils/helpers.py'. Use list_files to see available paths."""
    file_path, error = check_path(path)
    if error:
        return error

    text = file_path.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()

    numbered = []
    for number, line in enumerate(lines, start=1):
        numbered.append(f"{number} | {line}")

    if not numbered:
        return f"'{path}' is empty."
    return "\n".join(numbered)

@mcp.tool()
def search_code(query: str, max_results: int = 50) -> str:
    """Search all Python files in the repository for text (case-insensitive).
    Returns each match as 'path:line | code'. Use read_file to see the surrounding code."""
    if not query.strip():
        return "Please provide some text to search for."

    if max_results < 1:
        return "max_results must be at least 1."
    max_results = min(max_results, 200)

    matches = []
    total = 0
    for relative in python_files():
        text = (REPO_ROOT / relative).read_text(encoding="utf-8", errors="replace")
        for number, line in enumerate(text.splitlines(), start=1):
            if query.lower() in line.lower():
                total += 1
                if len(matches) < max_results:
                    matches.append(f"{relative}:{number} | {line.strip()}")

    if not matches:
        return f"No matches for '{query}'."

    result = "\n".join(matches)
    if total > max_results:
        result += f"\n... showing {max_results} of {total} matches. Try a more specific search."
    return result

@mcp.tool()
def list_symbols(path: str) -> str:
    """List the classes, functions and methods in one Python file, with their line ranges.
    Use this to get an outline of a file without reading all of it."""
    file_path, error = check_path(path)
    if error:
        return error

    text = file_path.read_text(encoding="utf-8", errors="replace")
    try:
        tree = ast.parse(text)
    except SyntaxError as e:
        return f"Could not parse '{path}': syntax error on line {e.lineno}. Use read_file instead."

    symbols = find_symbols(tree)
    if not symbols:
        return f"No classes or functions found in '{path}'."

    lines = []
    for name, kind, start, end in symbols:
        lines.append(f"{kind} {name} (lines {start}-{end})")
    return "\n".join(lines)


@mcp.tool()
def get_symbol(name: str) -> str:
    """Get the full source code of a function, class or method, with its file path and line numbers.
    Use 'ClassName.method' for a method (e.g. 'Calculator.calculate'); a plain name like 'calculate' also works."""
    results = []
    for relative in python_files():
        text = (REPO_ROOT / relative).read_text(encoding="utf-8", errors="replace")
        try:
            tree = ast.parse(text)
        except SyntaxError:
            continue  # skip files Python can't read

        lines = text.splitlines()
        for full_name, kind, start, end in find_symbols(tree):
            short_name = full_name.split(".")[-1]
            if name == full_name or name == short_name:
                code = []
                for number in range(start, end + 1):
                    code.append(f"{number} | {lines[number - 1]}")
                header = f"# {kind} {full_name} in {relative} (lines {start}-{end})"
                results.append(header + "\n" + "\n".join(code))

    if not results:
        return f"No class or function named '{name}' found. Try search_code to look for it."
    if len(results) > 5:
        return "\n\n".join(results[:5]) + f"\n\n... showing 5 of {len(results)} matches. Use 'ClassName.method' to be more specific."
    return "\n\n".join(results)


@mcp.tool()
def repo_info() -> str:
    """Show which repository RepoMind is exploring and how many Python files it has.
    Call this first to understand what project you are working with."""
    if not REPO_ROOT.is_dir():
        return f"Repository folder not found: {REPO_ROOT}"
    files = python_files()
    return f"Repository: {REPO_ROOT}\nPython files: {len(files)}"


if __name__ == "__main__":
    mcp.run()