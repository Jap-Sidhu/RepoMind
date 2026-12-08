from mcp.server.mcpserver import MCPServer
from pathlib import Path                                   

mcp = MCPServer("RepoMind")

REPO_ROOT = Path(__file__).parent / "tests" / "sample_repo"     
SKIP_DIRS = {".git", ".venv", "venv", "__pycache__", "node_modules"}  


@mcp.tool()
def say_hello(name: str) -> str:
    """Say hello to someone. Use this to check that RepoMind is working."""
    return f"Hello {name}, Repomind is running"

@mcp.tool()                                 
def list_files() -> str:
    """List all Python files in the repository, as paths relative to the repo root."""
    files = []
    for path in REPO_ROOT.rglob("*.py"):
        relative = path.relative_to(REPO_ROOT)

        skip = False
        for part in relative.parts:
            if part in SKIP_DIRS:
                skip = True
        if skip:
            continue                           

        files.append(str(relative))            

    files.sort()                              

    if not files:                              
        return "No Python files found."
    return "\n".join(files)


@mcp.tool()
def read_file(path: str) -> str:
    """Read a file from the repository and return its contents with line numbers.
    `path` is relative to the repo root, e.g. 'utils/helpers.py'. Use list_files to see available paths."""
    root = REPO_ROOT.resolve()
    file_path = (root / path).resolve()

    # TODO 1: safety check
    if not file_path.is_relative_to(root):
        return f"Access denied: '{path}' is outside the repository."

    
    if not file_path.is_file():
        return f"File not found: '{path}'. Use list_files to see available files."

    text = file_path.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()

    numbered = []
    for number, line in enumerate(lines, start=1):
        numbered.append(f"{number} | {line}")

  
    if not numbered:
        return f"'{path}' is empty."
    return "\n".join(numbered)


if __name__ == "__main__":
    mcp.run()