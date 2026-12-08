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


if __name__ == "__main__":
    mcp.run()