#!/bin/bash
# Ask Claude Code each question in questions.tsv, allowing ONLY the RepoMind MCP tools.
# Built-in file tools (Read, Grep, Glob, Bash...) are blocked, so every answer must come from RepoMind.
# Each full transcript (tool calls, tool results, final answer, token usage) is saved to transcripts/<id>.jsonl.
#
# Usage (from the Repomind folder):   bash qa/run_qa.sh            # all questions
#                                      bash qa/run_qa.sh S1 R2      # only some

cd "$(dirname "$0")" || exit 1
QA_DIR="$(pwd)"
mkdir -p transcripts
WORKDIR="$(mktemp -d)"   # run Claude from an empty folder so it can't see the project files directly

tail -n +2 questions.tsv | while IFS=$'\t' read -r id repo question expected; do
  if [ $# -gt 0 ] && [[ ! " $* " =~ " $id " ]]; then continue; fi
  echo ">>> $id: $question"
  prompt="Using only the RepoMind tools, answer this question about the repository: $question
Cite file paths and line numbers for every claim. If the repository does not contain the answer, say so plainly instead of guessing."
  (cd "$WORKDIR" && claude -p "$prompt" \
      --mcp-config "$QA_DIR/mcp_$repo.json" --strict-mcp-config \
      --allowedTools "mcp__repomind__*" \
      --disallowedTools "Read" "Write" "Edit" "Grep" "Glob" "Bash" "WebFetch" "WebSearch" "Task" "Agent" "NotebookEdit" \
      --output-format stream-json --verbose \
      < /dev/null > "$QA_DIR/transcripts/$id.jsonl")
done
rm -rf "$WORKDIR"
echo "Done. Summarize with: python qa/summarize_qa.py"
