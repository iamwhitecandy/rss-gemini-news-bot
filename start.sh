#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

if command -v python3 >/dev/null 2>&1; then
  PYTHON_BIN="python3"
elif command -v python >/dev/null 2>&1; then
  PYTHON_BIN="python"
else
  echo "Python 3 not found. Install Python and try again." >&2
  exit 1
fi

VENV_PYTHON=".venv/bin/python"
if [ ! -x "$VENV_PYTHON" ]; then
  rm -rf .venv
  "$PYTHON_BIN" -m venv .venv
fi

if [ ! -x "$VENV_PYTHON" ]; then
  echo "Virtual environment was not created correctly. Install python3-venv and try again." >&2
  exit 1
fi

"$VENV_PYTHON" -m pip install -r requirements.txt
"$VENV_PYTHON" main.py "$@"
