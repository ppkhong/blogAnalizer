#!/usr/bin/env zsh
set -e

ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"

echo "🚀 [BLAI Studio] FastAPI 백엔드 서버 시작 (http://127.0.0.1:8000)..."
(cd "$ROOT_DIR/backend" && .venv/bin/uvicorn main:app --host 127.0.0.1 --port 8000 --reload) &
BACKEND_PID=$!

trap "kill $BACKEND_PID 2>/dev/null || true" EXIT

echo "🎨 [BLAI Studio] React (Vite) 프론트엔드 서버 시작 (http://localhost:5173)..."
cd "$ROOT_DIR/frontend" && npm run dev
