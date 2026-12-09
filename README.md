# RepoMind

RepoMind is an MCP server that lets an AI assistant, such as Claude Code, explore a local Python repository. It gives the AI tools to list files, search code, outline a file, and pull out the exact source of a function or class.

Every result includes **file paths and line numbers**. The AI can cite where each answer came from, and you can check it, which cuts down on made-up function names and line numbers.

Built for the IAT AI final project at SFU.

## How it works

```
Claude Code  ⇄  (MCP over stdio)  ⇄  RepoMind (server.py)  ⇄  your Python repo
```

Claude Code starts `server.py` in the background and calls its tools when it needs to look at code. RepoMind is **read-only**: it never changes, runs or deletes files, and it refuses any path outside the repository.

## Tools

| Tool | What it does | Example output |
|---|---|---|
| `repo_info()` | Shows which repository is loaded and how many Python files it has | `Python files: 2` |
| `list_files()` | Lists every `.py` file. It skips `.git`, `.venv`, `venv`, `__pycache__` and `node_modules`. | `app.py`<br>`utils/helpers.py` |
| `read_file(path)` | Returns a file with line numbers | `8 \| def calculate(self, a, b):` |
| `search_code(query, max_results=50)` | Case-insensitive text search across all Python files. `max_results` must be 1–200. | `app.py:9 \| result = add(a, b)` |
| `list_symbols(path)` | Outline of the classes, functions and methods in one file, with line ranges | `method Calculator.calculate (lines 8-11)` |
| `get_symbol(name)` | Full source of a function, class or method, with file and lines. Accepts `Calculator.calculate` or just `calculate`. Shows at most 5 matches. | `# method Calculator.calculate in app.py (lines 8-11)` |
| `say_hello(name)` | Connection check | `Hello Jap, Repomind is running` |

## Requirements

- Python 3.10 or newer (developed on Python 3.14)
- MCP Python SDK 2.3.0
- Claude Code, to use RepoMind with an AI
- Node.js, only for the optional MCP Inspector

## Setup

```bash
git clone https://github.com/Jap-Sidhu/Repomind.git
cd Repomind
python3 -m venv .venv
source .venv/bin/activate
pip install "mcp==2.3.0" pytest
```

## Connect it to Claude Code

Register RepoMind once. Set `REPOMIND_ROOT` to the repository you want to explore, and use full paths:

```bash
claude mcp add repomind --scope user \
  -e REPOMIND_ROOT=/path/to/your/python/project \
  -- /path/to/Repomind/.venv/bin/python /path/to/Repomind/server.py
```

Then start `claude` and type `/mcp`. **repomind** should show as connected.

If `REPOMIND_ROOT` is not set, RepoMind uses the small example repo in `tests/sample_repo`.

To point RepoMind at a different repository, remove it with `claude mcp remove repomind` and add it again with the new path.

## Example questions

Start the question with "Using only the RepoMind tools". Otherwise Claude may use its own built-in file tools instead.

- *Using only the RepoMind tools, where is the `add` function defined?*
- *Using only the RepoMind tools, list every class and method in app.py with line numbers.*
- *Using only the RepoMind tools, what does the divide function do?* (It doesn't exist, so Claude should say so.)

## Testing

**Unit tests** (30 tests, under 1 second):

```bash
python -m pytest tests/ -v
```

**MCP Inspector** (click through the tools in a browser):

```bash
npx -y @modelcontextprotocol/inspector .venv/bin/python server.py
```

In the page that opens, click **Connect**, then **Tools**, then **List Tools**, pick a tool and click **Run Tool**.

**End-to-end QA with Claude**: runs 10 questions through Claude Code with only RepoMind allowed and saves the full transcripts:

```bash
bash qa/run_qa.sh
```

```bash
python qa/summarize_qa.py
```

The config files in `qa/mcp_*.json` contain absolute paths from the original machine. Change them to your own paths before running.

Results: **10/10 questions answered correctly, with every file and line citation matching the source.** The full write-up is in [qa/QA_RESULTS.md](qa/QA_RESULTS.md).

## Project structure

```
Repomind/
├── server.py              # the MCP server (all tools)
├── tests/
│   ├── test_server.py     # pytest suite
│   └── sample_repo/       # small example repo used by the tests
│       ├── app.py
│       ├── utils/helpers.py
│       └── __pycache__/   # junk folder on purpose: checks that it is skipped
└── qa/
    ├── QA_RESULTS.md      # QA method, results and findings
    ├── questions.tsv      # 10 questions with expected answers
    ├── run_qa.sh          # runs the questions through Claude Code
    ├── summarize_qa.py    # turns transcripts into transcripts_summary.md
    ├── transcripts/       # raw transcripts of each QA run
    └── screenshots/       # MCP Inspector screenshot
```

## Limitations

- **Python only.** It doesn't index other languages.
- **Text search, not semantic search.** `search_code` matches exact text, not meaning.
- **Claude often reads whole files anyway.** In QA it called `read_file` on a full file in 9 of 10 questions, even when `get_symbol` had already returned the answer. That limits the token savings.
- `read_file` and `list_symbols` will open non-Python files inside the repository, even though `list_files` only lists `.py` files.
- **Tested only on two small repositories** (the sample repo and RepoMind itself).
