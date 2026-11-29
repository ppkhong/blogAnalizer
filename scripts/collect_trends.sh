#!/usr/bin/env bash
# 네이버 블로그 공식 통계 + 크리에이터 어드바이저 내 채널 성과 & 전체 트렌드 통합 수집 래퍼
# - 각 수집 단계를 완전히 격리하여, 앞선 통계 수집이 실패하더라도 다음 수집(채널 성과 / 전체 트렌드)이 중단 없이 독립 실행됩니다.
# - AI/봇처럼 보이지 않도록 모든 단계에 사람 속도(Human Pacing) 비균일 시간차 기본 적용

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
  "$PYTHON_BIN" -c 'import random, time, sys; w = random.uniform(6.0, 12.0); print(f"[PACE] 다음 서비스 화면 전환 전 {w:.1f}초 자연 대기...", file=sys.stderr); time.sleep(w)' || true
}

STATUS_BLOG=0
STATUS_CHANNEL=0
STATUS_TRENDS=0

if [ -n "$1" ]; then
  echo "▶ [1/3] 네이버 블로그 공식 통계 수집 시작 (기준일: $1)..."
  "$PYTHON_BIN" "$BLOG_STATS_SCRIPT" --blog-id all --date "$1" || STATUS_BLOG=$?
  human_transition_pause

  echo "▶ [2/3] 크리에이터 어드바이저 내 채널 유입·조회 성과 수집 시작 (기준일: $1)..."
  "$PYTHON_BIN" "$CHANNEL_SCRIPT" --channel-id all --date "$1" || STATUS_CHANNEL=$?
  human_transition_pause

  echo "▶ [3/3] 크리에이터 어드바이저 네이버 전체 유입 트렌드 수집 시작 (기준일: $1)..."
  "$PYTHON_BIN" "$TRENDS_SCRIPT" --date "$1" --notify || STATUS_TRENDS=$?
else
  echo "▶ [1/3] 네이버 블로그 공식 통계 누락일 백필 수집 시작..."
  "$PYTHON_BIN" "$BLOG_STATS_SCRIPT" --blog-id all --backfill || STATUS_BLOG=$?
  human_transition_pause

  echo "▶ [2/3] 크리에이터 어드바이저 내 채널 유입·조회 성과 누락일 백필 수집 시작..."
  "$PYTHON_BIN" "$CHANNEL_SCRIPT" --channel-id all --backfill || STATUS_CHANNEL=$?
  human_transition_pause

  echo "▶ [3/3] 크리에이터 어드바이저 네이버 전체 유입 트렌드 누락일 백필 수집 시작..."
  "$PYTHON_BIN" "$TRENDS_SCRIPT" --backfill --notify || STATUS_TRENDS=$?
fi

echo "============================================================"
echo " 📊 수집 결과 요약 (개별 실패 격리 완료)"
echo " - ① 블로그 공식 통계 : $([ $STATUS_BLOG -eq 0 ] && echo '성공' || echo "실패(코드 $STATUS_BLOG)")"
echo " - ② 내 채널 성과     : $([ $STATUS_CHANNEL -eq 0 ] && echo '성공' || echo "실패(코드 $STATUS_CHANNEL)")"
echo " - ③ 전체 유입 트렌드 : $([ $STATUS_TRENDS -eq 0 ] && echo '성공' || echo "실패(코드 $STATUS_TRENDS)")"
echo "============================================================"
exit 0
