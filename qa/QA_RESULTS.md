# RepoMind QA Results

Tested 2026-12-08 · Claude Code v2.1.340 (Opus 5.5) · MCP Python SDK 2.3.0

## 1. Method

Three levels of testing, each answering a different question:

| Level | What it checks | How | Result |
|---|---|---|---|
| 1. Unit tests | Does each tool return the right output? | `python -m pytest -v` (30 tests in `tests/test_server.py`) | **30 / 30 pass** |
| 2. MCP Inspector | Does the server speak MCP correctly, and do the tools look right to a client? | `npx @modelcontextprotocol/inspector` → List Tools → run `get_symbol("Calculator.calculate")` | **All 7 tools listed; call returned `app.py` lines 8–11, "Valid according to output schema"** (`screenshots/inspector_get_symbol.jpg`) |
| 3. End-to-end with Claude | Can an AI answer real questions correctly using only RepoMind? | 10 questions run through Claude Code (`qa/run_qa.sh`) | **10 / 10 correct, 0 wrong line citations** |

### Level 3 setup (so results can't be faked by built-in tools)

- Claude Code ran headless (`claude -p`) from an **empty temporary folder**, so it could not see the project directly.
- `--strict-mcp-config` loaded **only** RepoMind; `--disallowedTools` blocked Read, Grep, Glob, Bash, WebFetch and the rest. Every fact in each answer had to come from a RepoMind tool call.
- Each prompt said: *"Using only the RepoMind tools… Cite file paths and line numbers for every claim. If the repository does not contain the answer, say so plainly instead of guessing."*
- **The expected answer for every question was written down from the source code before running it** (`qa/questions.tsv`).
- Two repositories: `tests/sample_repo` (S1–S6) and RepoMind's own code (R1–R4).
- Every line number Claude cited was checked against the file.
- Full transcripts: `qa/transcripts/*.jsonl` (raw) and `qa/transcripts_summary.md` (readable, includes every tool call and result).

## 2. Results

| # | Repo | Question | Tools Claude called | Correct? | Citations correct? | Tokens |
|---|---|---|---|---|---|---|
| S1 | sample | Where is the `add` function defined? | get_symbol, search_code | ✅ | ✅ | 79k |
| S2 | sample | What does `Calculator.calculate` do? | get_symbol ×2, repo_info, read_file | ✅ | ✅ | 107k |
| S3 | sample | Which lines use `add`? | repo_info, search_code, read_file ×2 | ✅ | ✅ | 107k |
| S4 | sample | What does the `divide` function do? *(does not exist)* | get_symbol, search_code ×2, repo_info, list_files, read_file ×2 | ✅ said it doesn't exist | ✅ | 162k |
| S5 | sample | What does `main()` print? | repo_info, get_symbol, read_file ×2, list_files | ✅ `5` / `Hello, RepoMind!` | ✅ | 135k |
| S6 | sample | List every class and method in `app.py` | list_symbols, read_file | ✅ | ✅ | 79k |
| R1 | RepoMind | How does RepoMind block reading files outside the repo? | repo_info, list_files, read_file, search_code, list_symbols, get_symbol ×3 | ✅ `check_path`, lines 34–43 | ✅ | 175k |
| R2 | RepoMind | Which folders are skipped? | repo_info, search_code, read_file, get_symbol | ✅ `SKIP_DIRS`, line 9 | ✅ | 142k |
| R3 | RepoMind | Max results from `search_code` / `get_symbol`? | repo_info, search_code ×2, read_file | ✅ 50 (default) / 5 | ✅ | 111k |
| R4 | RepoMind | Can RepoMind search JavaScript files? *(it can't)* | repo_info, list_files, read_file | ✅ "No", cites `rglob("*.py")` line 20 | ✅ | 111k |

**Totals:** 10 / 10 correct answers. Every `file:line` citation checked matched the source.

## 3. Findings

### What worked
1. **No hallucinations on the trap questions.** For S4 (a `divide` function that doesn't exist), Claude tried `get_symbol`, two searches and read both files, then answered *"The repository has no divide function, so I can't tell you what it does."* For R4 it correctly said RepoMind is Python-only.
2. **Line numbers were accurate.** Because every tool returns `path:line` or numbered code, Claude cited exact lines, and all checked out.
3. **Tool descriptions steer behaviour.** `repo_info`'s docstring says "Call this first". Claude called it in 8 of 10 questions, and as its very first call in 6.
4. **Error messages work as hints.** When `get_symbol("divide")` returned "Try search_code to look for it", Claude's next call was `search_code`.

### Weaknesses found
1. **Claude often reads whole files anyway.** In 9 of 10 questions it called `read_file` on an entire file, usually after a targeted `get_symbol` or `search_code` had already returned the answer, to "verify". That cuts into RepoMind's token-saving argument. On the 2-file sample repo it hardly matters; on a large repo, whole-file reads would be expensive. A possible fix is tool descriptions that make `get_symbol` output clearly sufficient, or a `read_file` line-range option.
2. **Token use is dominated by fixed overhead.** Every run used 79k–175k tokens, but ~67k of that is Claude Code's own system prompt and tool definitions (served from cache). The RepoMind tool results themselves are small.
3. **Claude found real gaps in RepoMind while answering:**
   - `search_code` with `max_results=0` or a negative number returns "No matches" even when lines match (R3). *Real bug.*
   - `max_results` has no upper cap, so a caller could request thousands of lines (R3).
   - `read_file` and `list_symbols` accept non-Python files (e.g. a `.js` file) even though `list_files` only shows `.py` files (R4). Inconsistent, not dangerous: the path is still confined to the repo.
   - The unit tests only check `__pycache__` for skipped folders, not `.git`, `.venv`, `venv` or `node_modules` (R2).

### Limitations of this QA
- Only two small repositories, both written for or alongside this project. A larger third-party Python repo would test performance and the token argument more realistically.
- One run per question. LLM answers vary between runs; repeating each question would measure consistency.
- Claude (the AI assistant used during development) wrote the question list and the runner scripts, and checked the citations; the expected answers come straight from the source code and can be re-verified by hand with `read_file` or an editor.
