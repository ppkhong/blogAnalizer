#!/usr/bin/env bash
# 매일 지정된 시간(09:00)에 사용자 클릭 대기 없이 자동으로 트렌드 및 채널 성과를 수집하는 무인 스크립트
# - 환경 독립적 경로 자동 탐지 (다른 컴퓨터에 클론해도 동일하게 동작)
# - 스케줄 실행 시 15~120초 랜덤 시작 지터(Jitter) 적용 후 Human Pacing으로 사람처럼 천천히 수집

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BASE_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
COLLECT_SH="$BASE_DIR/scripts/collect_trends.sh"
LOG_FILE="$BASE_DIR/data/trends_alarm.log"

mkdir -p "$BASE_DIR/data"
echo "[$(date '+%Y-%m-%d %H:%M:%S')] 자동 수집 스케줄러 트리거됨" >> "$LOG_FILE"

# 수동 즉시 실행(--now)이 아니면 15~120초 랜덤 시작 지터 대기 (기계적 정각 호출 방지)
if [ "$1" != "--now" ]; then
    JITTER=$(( (RANDOM % 106) + 15 ))
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] Human Pacing 시작 지터: ${JITTER}초 대기 후 수집 시작" >> "$LOG_FILE"
    sleep "$JITTER"
fi

if command -v osascript >/dev/null 2>&1; then
    osascript -e 'display notification "크리에이터 어드바이저 트렌드 및 채널 성과 자동 수집을 시작합니다. (Human Pacing)" with title "📈 블로그 데이터 자동 수집 시작" sound name "Glass"' >/dev/null 2>&1 || true
fi

OUTPUT=$("$COLLECT_SH" 2>&1)
STATUS=$?
echo "$OUTPUT" >> "$LOG_FILE"

if [ $STATUS -eq 0 ]; then
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] 자동 수집 정상 완료" >> "$LOG_FILE"
    if command -v osascript >/dev/null 2>&1; then
        osascript -e 'display notification "오늘의 트렌드 및 내 채널 성과 데이터 자동 수집이 완료되었습니다." with title "✅ 블로그 데이터 자동 수집 완료" sound name "Glass"' >/dev/null 2>&1 || true
    fi
else
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] 자동 수집 중 오류 발생 (status=$STATUS)" >> "$LOG_FILE"
    if command -v osascript >/dev/null 2>&1; then
        osascript -e 'display notification "자동 수집 중 일부 오류가 발생했습니다. data/trends_alarm.log를 확인해 주세요." with title "⚠️ 블로그 데이터 수집 확인 필요" sound name "Basso"' >/dev/null 2>&1 || true
    fi
fi
