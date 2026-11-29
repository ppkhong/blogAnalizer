#!/usr/bin/env bash
set -e

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "🚀 [1/2] blogAnalizer 통합 FastAPI 백엔드 서버 시작 (http://127.0.0.1:8010)..."
(cd "$ROOT_DIR/backend" && .venv/bin/python3 -m uvicorn main:app --host 127.0.0.1 --port 8010 --reload) &
BACKEND_PID=$!

trap "kill $BACKEND_PID 2>/dev/null || true" EXIT

echo "🎨 [2/2] blogAnalizer 통합 React (Vite) 웹 서버 시작 (http://127.0.0.1:5173)..."
cd "$ROOT_DIR/frontend" && npm run dev -- --host 127.0.0.1 --port 5173
