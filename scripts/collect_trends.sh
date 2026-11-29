#!/usr/bin/env bash
# 네이버 블로그 공식 통계 + 크리에이터 어드바이저 트렌드 & 내 채널 성과 통합 수집 래퍼
# - AI/봇처럼 보이지 않도록 모든 단계에 사람 속도(Human Pacing) 비균일 시간차 기본 적용
# 사용법:
#   ./scripts/collect_trends.sh              # 최근 누락된 날짜 자동 보충(--backfill) + 최신 일간 수집
#   ./scripts/collect_trends.sh 2026-11-28   # 특정 기준일 수집

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BASE_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
PYTHON_BIN="$BASE_DIR/.venv/bin/python"
BLOG_STATS_SCRIPT="$BASE_DIR/scripts/collect_naver_blog_stats.py"
TRENDS_SCRIPT="$BASE_DIR/scripts/collect_creator_advisor_trends.py"
CHANNEL_SCRIPT="$BASE_DIR/scripts/collect_creator_advisor_channel_stats.py"

if [ ! -x "$PYTHON_BIN" ]; then
  PYTHON_BIN="$(command -v python3)"
fi

human_transition_pause() {
  "$PYTHON_BIN" -c 'import random, time, sys; w = random.uniform(6.0, 12.0); print(f"[PACE] 다음 서비스 화면 전환 전 {w:.1f}초 자연 대기...", file=sys.stderr); time.sleep(w)'
}

if [ -n "$1" ]; then
  "$PYTHON_BIN" "$BLOG_STATS_SCRIPT" --blog-id all --date "$1" || true
  human_transition_pause
  "$PYTHON_BIN" "$TRENDS_SCRIPT" --date "$1" --notify
  human_transition_pause
  "$PYTHON_BIN" "$CHANNEL_SCRIPT" --channel-id all --date "$1" || true
else
  "$PYTHON_BIN" "$BLOG_STATS_SCRIPT" --blog-id all --backfill || true
  human_transition_pause
  "$PYTHON_BIN" "$TRENDS_SCRIPT" --backfill --notify
  human_transition_pause
  "$PYTHON_BIN" "$CHANNEL_SCRIPT" --channel-id all --backfill || true
fi
