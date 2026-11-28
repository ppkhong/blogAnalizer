#!/usr/bin/env bash
# 네이버 크리에이터 어드바이저 트렌드 & 내 채널 성과 실행 래퍼 스크립트 (환경 독립적 상대 경로)
# 사용법:
#   ./scripts/collect_trends.sh              # 최근 누락된 날짜 자동 보충(--backfill) + 최신 일간 수집
#   ./scripts/collect_trends.sh 2026-11-05   # 특정 기준일 수집

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BASE_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
PYTHON_BIN="$BASE_DIR/.venv/bin/python"
SCRIPT_PATH="$BASE_DIR/scripts/collect_creator_advisor_trends.py"
CHANNEL_SCRIPT_PATH="$BASE_DIR/scripts/collect_creator_advisor_channel_stats.py"

if [ ! -x "$PYTHON_BIN" ]; then
  PYTHON_BIN="$(command -v python3)"
fi

if [ -n "$1" ]; then
  "$PYTHON_BIN" "$SCRIPT_PATH" --date "$1" --notify
  "$PYTHON_BIN" "$CHANNEL_SCRIPT_PATH" --channel-id all --date "$1" || true
else
  "$PYTHON_BIN" "$SCRIPT_PATH" --backfill --notify
  "$PYTHON_BIN" "$CHANNEL_SCRIPT_PATH" --channel-id all --backfill || true
fi
