#!/usr/bin/env bash
cd "$(dirname "$0")"
if [[ -f ".venv/bin/activate" ]]; then
  source .venv/bin/activate
elif [[ -f "../bot/.venv/bin/activate" ]]; then
  source ../bot/.venv/bin/activate
fi
exec uvicorn server:app --host 127.0.0.1 --port 8765 --reload
