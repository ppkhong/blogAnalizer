#!/usr/bin/env bash
set -e

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "🚀 [1/3] blogAnalizer FastAPI 백엔드 서버 시작 (http://127.0.0.1:8010)..."
(cd "$ROOT_DIR/backend" && .venv/bin/python3 -m uvicorn main:app --host 127.0.0.1 --port 8010 --reload) &
BACKEND_PID=$!

echo "📊 [2/3] blogAnalizer 콘텐츠 & 수집 데이터 포털 시작 (http://127.0.0.1:8001)..."
(python3 "$ROOT_DIR/web-dashboard/auth_server.py" --host 127.0.0.1 --port 8001) &
DASHBOARD_PID=$!

trap "kill $BACKEND_PID $DASHBOARD_PID 2>/dev/null || true" EXIT

echo "🎨 [3/3] blogAnalizer React (Vite) 프론트엔드 서버 시작 (http://127.0.0.1:5173)..."
cd "$ROOT_DIR/frontend" && npm run dev -- --host 127.0.0.1 --port 5173
