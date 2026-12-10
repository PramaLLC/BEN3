#!/bin/zsh
set -eu
BEN3_ROOT="${0:A:h}"
cd "$BEN3_ROOT"
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
exec "$BEN3_ROOT/.venv/bin/python" "$BEN3_ROOT/web_app.py" --open
