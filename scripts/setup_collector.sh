#!/usr/bin/env bash
# ==============================================================================
# blogHarness 데이터 수집기 멀티 환경(다른 컴퓨터) 원클릭 설치 및 스케줄 등록 스크립트
# ==============================================================================
# 사용법:
#   ./scripts/setup_collector.sh                  # 현재 컴퓨터 경로에 맞게 스케줄러(매일 09:00 자동 수집) 등록
#   ./scripts/setup_collector.sh --sync-profiles  # 스케줄러 등록 + Chrome 멀티 프로필 쿠키 동기화
# ==============================================================================

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BASE_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
DATA_DIR="$BASE_DIR/data"
PLIST_LABEL="com.blogharness.creator-advisor-trends-alarm"
REPO_PLIST="$BASE_DIR/scripts/${PLIST_LABEL}.plist"

mkdir -p "$DATA_DIR"
chmod +x "$BASE_DIR/scripts/collect_trends.sh" \
         "$BASE_DIR/scripts/remind_trends_alarm.sh" \
         "$BASE_DIR/scripts/collect_creator_advisor_trends.py" \
         "$BASE_DIR/scripts/collect_creator_advisor_channel_stats.py" \
         "$BASE_DIR/scripts/analyze_naver_serp.py" \
         "$BASE_DIR/scripts/collect_naver_mate_and_challenge.py" \
         "$BASE_DIR/트렌드_수집_실행.command" 2>/dev/null || true

PYTHON_BIN="$BASE_DIR/.venv/bin/python"
if [ ! -x "$PYTHON_BIN" ]; then
    PYTHON_BIN="$(command -v python3)"
fi

echo "============================================================"
echo " 🔧 blogHarness 데이터 수집기 환경 설정"
echo " - 리포지토리 경로 : $BASE_DIR"
echo " - Python 실행기   : $PYTHON_BIN"
echo " - 운영체제        : $(uname -s)"
echo "============================================================"

OS_NAME="$(uname -s)"
if [ "$OS_NAME" = "Darwin" ]; then
    LAUNCH_AGENTS_DIR="$HOME/Library/LaunchAgents"
    TARGET_PLIST="$LAUNCH_AGENTS_DIR/${PLIST_LABEL}.plist"
    mkdir -p "$LAUNCH_AGENTS_DIR"

    cat > "$REPO_PLIST" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>${PLIST_LABEL}</string>

    <key>ProgramArguments</key>
    <array>
        <string>/bin/bash</string>
        <string>${BASE_DIR}/scripts/remind_trends_alarm.sh</string>
    </array>

    <key>WorkingDirectory</key>
    <string>${BASE_DIR}</string>

    <key>StartCalendarInterval</key>
    <dict>
        <key>Hour</key>
        <integer>9</integer>
        <key>Minute</key>
        <integer>0</integer>
    </dict>

    <key>StandardOutPath</key>
    <string>${BASE_DIR}/data/trends_alarm_stdout.log</string>

    <key>StandardErrorPath</key>
    <string>${BASE_DIR}/data/trends_alarm_stderr.log</string>
</dict>
</plist>
EOF

    cp "$REPO_PLIST" "$TARGET_PLIST"
    launchctl unload "$TARGET_PLIST" >/dev/null 2>&1 || true
    launchctl load "$TARGET_PLIST" >/dev/null 2>&1 || true
    echo "[OK] macOS LaunchAgent 등록 완료: $TARGET_PLIST (매일 09:00 자동 수집)"
elif [ "$OS_NAME" = "Linux" ]; then
    CRON_CMD="0 9 * * * \"$BASE_DIR/scripts/remind_trends_alarm.sh\" >> \"$BASE_DIR/data/trends_alarm_stdout.log\" 2>&1"
    (crontab -l 2>/dev/null | grep -v "remind_trends_alarm.sh" || true; echo "$CRON_CMD") | crontab -
    echo "[OK] Linux crontab 등록 완료 (매일 09:00 자동 수집)"
else
    echo "[INFO] Windows 등 기타 OS에서는 작업 스케줄러에 '$BASE_DIR/scripts/collect_trends.sh'를 매일 09:00으로 등록해 주세요."
fi

if [ "$1" = "--sync-profiles" ]; then
    echo ""
    echo "[INFO] Chrome 멀티 프로필 쿠키 동기화를 시도합니다..."
    "$PYTHON_BIN" "$BASE_DIR/scripts/collect_creator_advisor_channel_stats.py" --sync-profiles --channel-id all
fi

echo ""
echo "✅ 설정이 완료되었습니다!"
echo " - 즉시 수동 실행 테스트 : ./scripts/collect_trends.sh"
echo " - Chrome 멀티 프로필 동기화: ./scripts/setup_collector.sh --sync-profiles"
