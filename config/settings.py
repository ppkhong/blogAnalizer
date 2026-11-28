from __future__ import annotations
import os
from pathlib import Path

# Paths
PROJECT_ROOT = Path(__file__).parent.parent
LOG_DIR = PROJECT_ROOT / "logs"
ASSETS_DIR = PROJECT_ROOT / "assets"

# URLs
NAVER_LOGIN_URL = "https://nid.naver.com/nidlogin.login"
NAVER_BLOG_WRITE_URL = "https://blog.naver.com/{blog_id}?Redirect=Write"

# Timeouts (seconds)
PAGE_LOAD_TIMEOUT = 30
ELEMENT_WAIT_TIMEOUT = 15
LOGIN_WAIT_TIMEOUT = 10
EDITOR_LOAD_TIMEOUT = 20
CLIPBOARD_PASTE_DELAY = 0.5
TYPING_DELAY = 0.03

# Retry
MAX_RETRIES = 3
RETRY_BACKOFF_BASE = 2

# LLM
DEFAULT_LLM_PROVIDER = "claude"
CLAUDE_MODEL = "claude-sonnet-4-6"
OPENAI_MODEL = "gpt-4o"
MAX_TOKENS = 8192

# 콘텐츠 프리셋 (토큰 + 길이 최적화)
PRESETS = {
    "default": {
        "max_tokens": 8192,
        "length": 1000,
        "prompt_variant": "default",
    },
    "medical_clinic": {
        "max_tokens": 4096,   # 의료 콘텐츠는 구조화되어 있어 절반이면 충분
        "length": 1500,       # 신뢰도 위해 충분한 정보량 유지
        "prompt_variant": "medical",
    },
}

# Tone presets
TONE_PRESETS = {
    "친근하고 정보성 있는": "친구에게 이야기하듯 편안하고 따뜻하지만, 핵심 정보는 정확하게 전달합니다.",
    "전문적이고 신뢰감 있는": "전문가의 시각으로 데이터와 근거를 바탕으로 신뢰감 있게 작성합니다.",
    "유머러스한": "재치 있는 비유와 유머를 활용하여 독자가 웃으며 읽을 수 있게 작성합니다.",
    "감성적인": "감정을 자극하는 표현과 스토리텔링으로 공감을 이끌어냅니다.",
    "실용적인": "바로 적용할 수 있는 구체적인 팁과 방법을 단계별로 제시합니다.",
}

# Image
SUPPORTED_IMAGE_FORMATS = [".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp"]
MAX_IMAGES = 10

# Unsplash
UNSPLASH_IMAGES_PER_SECTION = 1
UNSPLASH_ORIENTATION = "landscape"
UNSPLASH_DOWNLOAD_DIR = ASSETS_DIR / "unsplash"

# Thumbnail
THUMBNAIL_ENABLED = True           # False로 설정하면 썸네일 생성 스킵
THUMBNAIL_FONT_PATH = ""           # 빈 문자열이면 자동 탐색 (macOS: AppleSDGothicNeo)
THUMBNAIL_OUTPUT_DIR = ASSETS_DIR / "thumbnails"

# Human pacing (네이버 저품질 회피 — 사람처럼 작성하는 체류시간 시뮬레이션)
HUMAN_PACING_ENABLED = True        # False면 최소 체류시간 보강 없이 가능한 빨리 작성
MIN_SESSION_SECONDS = 210          # 글 작성 시작~임시저장까지 최소 체류시간(초). 사람 수준
THINK_PAUSE_RANGE = (2.0, 6.0)     # 문단·단계 사이 '생각하는 시간'(초) 범위
REREAD_PROBABILITY = 0.3           # 문단 사이 가끔 위로 스크롤해 다시 읽을 확률

# ── (선택) 글 맨 끝 CTA — 카카오 채널 등 자기 채널 유입용 ─────────────
# 기본 비활성. 쓰려면 .env에서 CTA_ENABLED=true 로 켜고 아래 값을 채우세요.
# 순서: [안내 이미지(옵션)] → [CTA 문구] → [채널 링크(자동 링크카드)]
KAKAO_CTA_ENABLED = os.getenv("CTA_ENABLED", "false").lower() == "true"
KAKAO_CTA_IMAGE = ASSETS_DIR / "cta_banner.png"   # 이 경로에 배너 이미지를 두면 사용 (없으면 문구만)
KAKAO_CTA_LINK = os.getenv("CTA_LINK", "")        # 예: https://pf.kakao.com/_xxxxx (문구 아래 링크카드로 삽입)
# 이미지 '자체'에 하이퍼링크 걸기 시도 여부 — SmartEditor ONE 링크 레이어 자동화가 불안정해
# 이후 타이핑(CTA 문구·해시태그)까지 깨질 수 있어 기본 꺼둠. 링크카드가 클릭 경로를 보장한다.
KAKAO_CTA_IMAGE_LINK_ATTEMPT = False
# CTA 문구 — .env의 CTA_TEXT로 덮어쓸 수 있음(줄바꿈은 \n). 기본값은 예시.
KAKAO_CTA_TEXT = os.getenv("CTA_TEXT", "").replace("\\n", "\n") or (
    "궁금한 점이나 도움이 필요하시면\n"
    "\n"
    "언제든지 편하게\n"
    "위 채널로 연락 주세요.\n"
    "\n"
    "감사합니다."
)
