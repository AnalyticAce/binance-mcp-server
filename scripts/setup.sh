#!/usr/bin/env bash
# One-time local setup. Safe to re-run.
set -euo pipefail
cd "$(dirname "$0")/.."

missing=()
for tool in git just uv; do
  command -v "$tool" >/dev/null 2>&1 || missing+=("$tool")
done
if ((${#missing[@]})); then
  echo "Missing tools: ${missing[*]}" >&2
  echo "Install guides:" >&2
  echo "  uv      https://docs.astral.sh/uv/getting-started/installation/" >&2
  echo "  just    https://just.systems/man/en/packages.html" >&2
  exit 1
fi

if ! command -v pre-commit >/dev/null 2>&1; then
  uv tool install pre-commit
  echo "✓ pre-commit installed with uv ($(uv tool dir --bin))"
fi
if ! command -v pre-commit >/dev/null 2>&1; then
  echo "pre-commit is installed but not on PATH. Run 'uv tool update-shell' and open a new shell." >&2
  exit 1
fi

uv sync
echo "✓ project dependencies installed (.venv)"

git config core.hooksPath .githooks
echo "✓ git hooks -> .githooks"

if [[ ! -f .env ]]; then
  cp .env.example .env
  echo "✓ created .env from .env.example"
fi

pre-commit install-hooks
echo "✓ pre-commit hook environments ready"
