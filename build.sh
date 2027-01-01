#!/usr/bin/env bash
# Single entry point. Usage: ./build.sh [install|run|test]
set -euo pipefail
cd "$(dirname "$0")"

if [ -f .env ]; then set -a; . ./.env; set +a; fi

case "${1:-run}" in
  install)
    python3 -m pip install -r requirements.txt
    ;;
  run)
    python3 -m uvicorn app.main:app --reload --port 8000
    ;;
  test)
    python3 -m pytest -v
    ;;
  *)
    echo "Usage: ./build.sh [install|run|test]"; exit 1
    ;;
esac
