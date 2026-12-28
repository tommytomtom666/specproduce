#!/bin/sh
# Sets everything up on first run and starts the server.
set -e
cd "$(dirname "$0")"
if [ ! -f .venv/done ]; then
  if command -v uv >/dev/null; then uv venv --clear -p 3.12 .venv && uv pip install -p .venv -r requirements.txt
  else python3 -m venv --clear .venv && .venv/bin/python -m pip install -r requirements.txt; fi
  touch .venv/done
fi
exec .venv/bin/python manage.py start "$@"
