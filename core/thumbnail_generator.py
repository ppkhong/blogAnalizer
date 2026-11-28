"""
네이버 블로그 썸네일 자동 생성 (Pillow 기반)

MR.Pink 블로그 디자인 룰:
  - 800×800 px (1:1 정사각형)
  - 검은 배경 (#000000)
  - 상단 33% : 글 제목 텍스트
      · 핵심 키워드         → 형광 연두 (#39FF14)
      · 일반 단어           → 흰색 (#FFFFFF)
      · 마지막 "."          → 굵은 빨간색 (#FF1E1E, 1pt 더 크게)
  - 하단 67% : 주제 대표 이미지 (center-crop)
  - 상단/하단 경계에 그라데이션 오버레이로 텍스트 가독성 확보
"""
from __future__ import annotations

import logging
import sys
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

# ── 디자인 상수 ────────────────────────────────────────────────────────────────
CANVAS_SIZE   = 800
TOP_RATIO     = 0.33          # 텍스트 영역 높이 비율

BG_COLOR      = (0,   0,   0)        # 검은 배경
NEON_COLOR    = (57, 255,  20)       # 형광 연두
RED_COLOR     = (255,  30,  30)      # 빨간색
WHITE_COLOR   = (255, 255, 255)      # 흰색
OVERLAY_COLOR = (0,   0,   0, 180)   # 텍스트 영역 반투명 오버레이 (RGBA)

PADDING       = 44              # 좌우 여백 (px)
LINE_HEIGHT   = 72              # 줄 간격 (px)
FONT_SIZE     = 52              # 기본 폰트 크기
DOT_FONT_SIZE = 58              # "." 전용 (조금 더 크게)


# ── 폰트 탐색 ──────────────────────────────────────────────────────────────────

def _find_system_font() -> str:
    """시스템 한국어 폰트 경로 자동 탐색."""
    if sys.platform == "darwin":
        candidates = [
            "/System/Library/Fonts/AppleSDGothicNeo.ttc",
            "/Library/Fonts/NanumGothicBold.ttf",
            "/Library/Fonts/NanumGothic.ttf",
        ]
    elif sys.platform == "win32":
        candidates = [
            "C:/Windows/Fonts/malgunbd.ttf",
            "C:/Windows/Fonts/malgun.ttf",
        ]
    else:
        candidates = [
            "/usr/share/fonts/truetype/nanum/NanumGothicBold.ttf",
            "/usr/share/fonts/truetype/nanum/NanumGothic.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        ]
    for p in candidates:
        if Path(p).exists():
            return p
    return ""


# ── 이미지 유틸 ────────────────────────────────────────────────────────────────

def _crop_center(img, target_w: int, target_h: int):
    """이미지를 target 크기로 비율 유지하며 중앙 크롭."""
    from PIL import Image

    scale = max(target_w / img.width, target_h / img.height)
    new_w, new_h = int(img.width * scale), int(img.height * scale)
    img = img.resize((new_w, new_h), Image.LANCZOS)

    left = (new_w - target_w) // 2
    top  = (new_h - target_h) // 2
    return img.crop((left, top, left + target_w, top + target_h))


def _add_gradient_overlay(canvas, top_h: int) -> None:
    """상단 텍스트 영역에 반투명 검은 오버레이 추가 (가독성)."""
    from PIL import Image, ImageDraw

    overlay = Image.new("RGBA", (CANVAS_SIZE, top_h + 40), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    # 상단은 불투명, 하단으로 갈수록 투명
    for y in range(top_h + 40):
        alpha = int(200 * max(0, 1 - y / (top_h + 40) * 0.6))
        draw.rectangle([(0, y), (CANVAS_SIZE, y + 1)], fill=(0, 0, 0, alpha))

    canvas_rgba = canvas.convert("RGBA")
    canvas_rgba.paste(overlay, (0, 0), overlay)
    result = canvas_rgba.convert("RGB")
    canvas.paste(result)


# ── 텍스트 렌더링 ──────────────────────────────────────────────────────────────

def _measure(draw, text: str, font) -> float:
    """텍스트 너비 측정 (Pillow 버전 호환)."""
    try:
        return draw.textlength(text, font=font)
    except AttributeError:
        return draw.textsize(text, font=font)[0]


def _is_keyword(word: str, kws: set[str]) -> bool:
    """단어가 키워드 목록에 포함되는지 확인 (부분 일치)."""
    w = word.lower()
    return any(k in w or w in k for k in kws)


def _tokenize(title: str) -> list[str]:
    """
    제목을 토큰으로 분할.
    한국어는 공백 + '|' 구분자 기준 분할.
    """
    import re
    # '|' 구분자는 별도 토큰으로
    parts = re.split(r"(\s+|\|)", title.strip())
    return [p for p in parts if p and not p.isspace()]


def _draw_title_multicolor(
    draw,
    title: str,
    keywords: list[str],
    top_h: int,
    canvas_w: int,
    font_main,
    font_dot,
) -> None:
    """
    제목을 단어별 색상 구분하여 렌더링.

    레이아웃:
      - 단어가 키워드에 해당하면 형광 연두
      - 마지막 '.' → 굵은 빨간색
      - 나머지 → 흰색
    """
    kws_lower = {k.lower().strip() for k in keywords if k.strip()}

    # "."이 없으면 끝에 추가
    clean = title.strip()
    if not clean.endswith("."):
        clean += "."

    tokens = _tokenize(clean)
    if not tokens:
        return

    max_w = canvas_w - PADDING * 2

    # ── 줄 나누기 ────────────────────────────────────────────
    lines: list[list[str]] = []
    cur_line: list[str] = []
    cur_w = 0.0

    for tok in tokens:
        tok_w = _measure(draw, tok + " ", font_main)
        if cur_line and cur_w + tok_w > max_w:
            lines.append(cur_line)
            cur_line = [tok]
            cur_w = tok_w
        else:
            cur_line.append(tok)
            cur_w += tok_w
    if cur_line:
        lines.append(cur_line)

    # ── 수직 중앙 정렬 ───────────────────────────────────────
    total_h = len(lines) * LINE_HEIGHT
    start_y = max(PADDING, (top_h - total_h) // 2)

    # ── 줄별 렌더링 ──────────────────────────────────────────
    for li, line_tokens in enumerate(lines):
        y = start_y + li * LINE_HEIGHT

        # 이 줄의 총 너비 (가운데 정렬)
        line_w = sum(_measure(draw, t + " ", font_main) for t in line_tokens)
        x = int((canvas_w - line_w) / 2)

        for ti, tok in enumerate(line_tokens):
            is_last = (li == len(lines) - 1 and ti == len(line_tokens) - 1)

            if is_last and tok.endswith("."):
                # 마침표 앞 글자
                base = tok[:-1]
                if base:
                    color = NEON_COLOR if _is_keyword(base, kws_lower) else WHITE_COLOR
                    draw.text((x, y), base, font=font_main, fill=color)
                    x += int(_measure(draw, base, font_main))
                # 마침표 → 굵은 빨간색, 살짝 위로 (시각 균형)
                draw.text((x, y - 4), ".", font=font_dot, fill=RED_COLOR)
                x += int(_measure(draw, ".", font_dot))
            elif tok == "|":
                # 구분자는 회색
                draw.text((x, y), " | ", font=font_main, fill=(160, 160, 160))
                x += int(_measure(draw, " | ", font_main))
            else:
                bare = tok.rstrip(".,!?")
                color = NEON_COLOR if _is_keyword(bare, kws_lower) else WHITE_COLOR
                draw.text((x, y), tok + " ", font=font_main, fill=color)
                x += int(_measure(draw, tok + " ", font_main))


# ── 공개 API ───────────────────────────────────────────────────────────────────

def generate(
    title: str,
    image_path: Optional[str],
    output_path: str,
    keywords: list[str] | None = None,
    font_path: str = "",
) -> str:
    """
    블로그 썸네일 PNG 생성.

    Args:
        title:       포스팅 제목
        image_path:  하단 대표 이미지 경로 (Unsplash 다운로드)
        output_path: 출력 PNG 경로
        keywords:    형광색으로 강조할 키워드 (tags 또는 주제어)
        font_path:   폰트 경로 (빈 문자열 → 자동 탐색)

    Returns:
        저장된 PNG 경로 (output_path)
    """
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        raise ImportError(
            "Pillow가 필요합니다. 터미널에서 실행: pip install Pillow"
        )

    size  = CANVAS_SIZE
    top_h = int(size * TOP_RATIO)  # ~264px
    img_h = size - top_h           # ~536px

    # ── 캔버스 (검은 배경) ───────────────────────────────────
    canvas = Image.new("RGB", (size, size), BG_COLOR)

    # ── 하단 이미지 ─────────────────────────────────────────
    if image_path and Path(image_path).exists():
        try:
            bg = Image.open(image_path).convert("RGB")
            bg = _crop_center(bg, size, img_h)
            canvas.paste(bg, (0, top_h))
            logger.info(f"Thumbnail BG image: {image_path}")
        except Exception as exc:
            logger.warning(f"BG image load failed: {exc}")

    # ── 그라데이션 오버레이 (텍스트 가독성) ─────────────────
    _add_gradient_overlay(canvas, top_h)

    # ── 폰트 ────────────────────────────────────────────────
    fp = font_path or _find_system_font()
    try:
        font_main = ImageFont.truetype(fp, FONT_SIZE)
        font_dot  = ImageFont.truetype(fp, DOT_FONT_SIZE)
        logger.info(f"Font loaded: {fp}")
    except Exception:
        logger.warning("폰트 로드 실패 — 기본 폰트 사용 (한글 미지원 가능)")
        font_main = ImageFont.load_default()
        font_dot  = font_main

    # ── 제목 렌더링 ─────────────────────────────────────────
    draw = ImageDraw.Draw(canvas)
    _draw_title_multicolor(
        draw, title, keywords or [], top_h, size, font_main, font_dot
    )

    # ── 하단 경계선 (구분감) ─────────────────────────────────
    draw.rectangle([(0, top_h), (size, top_h + 2)], fill=(80, 80, 80))

    # ── 저장 ────────────────────────────────────────────────
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(str(out), "PNG")
    logger.info(f"Thumbnail saved → {out} ({size}×{size}px)")
    return str(out)
