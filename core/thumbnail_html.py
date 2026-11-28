"""HTML/CSS 템플릿 → 헤드리스 Chrome 캡처로 블로그 썸네일 PNG 생성.

캔바 대안(무료·무인·결정적). MR.Pink 썸네일 미감:
  - 순수 검정 배경
  - 상단 굵은 제목(가운데 정렬, G마켓 산스), 핵심어만 강조 컬러 글자 / 나머지 흰색
  - 중앙에 비주얼(제공 이미지를 둥근 카드로 배치; 없으면 제목 중심)

기존 thumbnail_generator.generate()와 동일 시그니처라 드롭인 교체 가능.
"""
from __future__ import annotations

import base64
import html as _html
import logging
import tempfile
from functools import lru_cache
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

THUMB_SIZE = 1000          # 1:1 정사각
BG_COLOR = "#000000"       # 순수 검정 (레퍼런스)
# 핵심어 강조 팔레트 — 레퍼런스(260705 사용자 첨부): 초록 → 주황 순으로 구간 강조.
# (예: "인스타 스레드 틱톡"=초록, "Apify"=주황 / "AI 플러그인"=초록, "Claude API"=주황)
ACCENT_PALETTE = ["#2BFF62", "#FF8A00", "#FF2D78", "#7C5CFF"]
ACCENT_COLOR = ACCENT_PALETTE[0]   # 단일 강조 시 기본색 (하위 호환)
MAX_HIGHLIGHTS = 2         # 한 제목에서 강조할 키워드 최대 개수 (과강조 방지)
BRAND_TAG = ""             # 빈 문자열이면 숨김
FONT_DIR = Path(__file__).resolve().parent.parent / "assets" / "fonts"


@lru_cache(maxsize=1)
def _font_face_css() -> str:
    """assets/fonts 의 G마켓 산스 woff를 base64로 @font-face 임베드 (없으면 빈 문자열)."""
    faces = []
    weights = {"GmarketSansBold.woff": 700, "GmarketSansMedium.woff": 500, "GmarketSansLight.woff": 300}
    for fname, weight in weights.items():
        fp = FONT_DIR / fname
        if fp.exists():
            b64 = base64.b64encode(fp.read_bytes()).decode()
            faces.append(
                f"@font-face{{font-family:'GmarketSans';font-weight:{weight};font-style:normal;"
                f"src:url('data:font/woff;base64,{b64}') format('woff');}}"
            )
    if not faces:
        logger.warning("G마켓 산스 폰트 없음 — 시스템 폰트로 대체")
    return "".join(faces)


def _title_font_size(title: str) -> int:
    """제목 폰트 크기 자동 조절 — '가장 긴 줄'이 캔버스 폭(약 900px)에 꼭 맞게.

    한글은 전각(폭≈1em), 영문/숫자/공백은 반각(≈0.55em)으로 실제 폭을 추정해
    긴 줄이 의도치 않게 줄바꿈되는 것을 막는다. 레퍼런스 스타일: 꽉 차는 굵은 글씨.
    """
    def eff_width(line: str) -> float:
        w = 0.0
        for ch in line:
            w += 1.0 if ord(ch) > 0x1100 else 0.55   # 한글/CJK=전각, 영문·숫자·공백=반각
        return w

    lines = (title or "").split("\n")
    max_w = max((eff_width(ln) for ln in lines), default=1.0) or 1.0
    size = int(880 / max_w)   # 좌우 여백 제외 실사용 폭 ≈ 880px
    return max(52, min(112, size))


def _highlight_title(title: str, keywords: list[str] | None) -> str:
    """제목에서 핵심 키워드만 굵게+포인트컬러(<em>)로 감싼다.

    - 긴 키워드 우선(부분일치 중복 방지), 제목에 실제로 들어있는 것만.
    - 최대 MAX_HIGHLIGHTS개까지, 각 키워드에 ACCENT_PALETTE 색을 순서대로 부여.
    - 나머지 글자는 가는 흰색(.title 기본 스타일)으로 남는다.
    """
    raw = title or ""
    cands = sorted({k.strip() for k in (keywords or []) if k.strip()}, key=len, reverse=True)

    chosen: list[str] = []
    for kw in cands:
        if kw in raw and not any((kw in c or c in kw) for c in chosen):
            chosen.append(kw)
        if len(chosen) >= MAX_HIGHLIGHTS:
            break

    if not chosen:
        return _html.escape(raw)

    # 키워드를 충돌 없는 토큰으로 치환 → 이스케이프 → 토큰을 <em>으로 복원
    tmp = raw
    for i, kw in enumerate(chosen):
        tmp = tmp.replace(kw, f"@@{i}@@", 1)
    safe = _html.escape(tmp)
    for i, kw in enumerate(chosen):
        color = ACCENT_PALETTE[i % len(ACCENT_PALETTE)]
        em = f'<em style="color:{color}">{_html.escape(kw)}</em>'
        safe = safe.replace(f"@@{i}@@", em, 1)
    return safe


def _build_html(title: str, image_path: Optional[str], keywords: list[str] | None,
                image_opacity: float = 1.0) -> str:
    # 카피의 줄바꿈(\n)을 살려 2줄 레이아웃 지원 (이스케이프 후 <br> 복원)
    title_html = _highlight_title(title, keywords).replace("\n", "<br>")
    fsize = _title_font_size(title)

    visual = ""
    if image_path and Path(image_path).exists():
        data = base64.b64encode(Path(image_path).read_bytes()).decode()
        ext = (Path(image_path).suffix.lstrip(".").lower() or "jpeg").replace("jpg", "jpeg")
        # 레퍼런스 스타일: 흰 카드 위에 이미지 '원본 비율 그대로'(contain) — 스크린샷이
        # 잘리거나 어둡게 깔리지 않는다. (기존 cover+투명도 방식이 '구린' 원인)
        visual = (
            f'<div class="visual"><div class="frame">'
            f'<img src="data:image/{ext};base64,{data}" alt="" />'
            f'</div></div>'
        )

    brand_html = f'<div class="brand">{_html.escape(BRAND_TAG)}</div>' if BRAND_TAG else ""

    return f"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><style>
  {_font_face_css()}
  * {{ margin:0; padding:0; box-sizing:border-box; }}
  html,body {{ width:{THUMB_SIZE}px; height:{THUMB_SIZE}px; }}
  .card {{
    position:relative; width:{THUMB_SIZE}px; height:{THUMB_SIZE}px; overflow:hidden;
    display:flex; flex-direction:column; align-items:center;
    background:{BG_COLOR}; text-align:center;
    font-family:'GmarketSans','Apple SD Gothic Neo',sans-serif;
  }}
  /* 레퍼런스(260705): 글자 전부 '굵게+큼직하게', 키워드 구간만 컬러(초록→주황) */
  .title {{
    margin:64px 44px 0; color:#ffffff; font-weight:700; font-size:{fsize}px;
    line-height:1.18; letter-spacing:-3px; word-break:keep-all;
  }}
  .title em {{ font-style:normal; font-weight:700; }}
  /* 하단 비주얼: 흰 카드 + 이미지 원본 비율(contain) — 스크린샷 안 잘림 */
  .visual {{ flex:1 1 auto; width:100%; display:flex; align-items:center; justify-content:center;
    padding:48px 70px 70px; min-height:0; }}
  .visual .frame {{ width:100%; height:100%; border-radius:24px; background:#ffffff;
    display:flex; align-items:center; justify-content:center; overflow:hidden;
    padding:22px; box-shadow:0 12px 50px rgba(255,255,255,.08); }}
  .visual .frame img {{ max-width:100%; max-height:100%; object-fit:contain; }}
  .brand {{ position:absolute; right:28px; bottom:24px; padding:8px 18px; border-radius:999px;
    background:rgba(255,255,255,.10); color:{ACCENT_COLOR}; font-weight:700; font-size:24px; }}
</style></head><body>
  <div class="card">
    <div class="title">{title_html}</div>
    {visual}
    {brand_html}
  </div>
</body></html>"""


def generate(
    title: str,
    image_path: Optional[str],
    output_path: str,
    keywords: list[str] | None = None,
    font_path: str = "",  # 호환용 (HTML 버전은 G마켓 산스/시스템 폰트 사용)
    image_opacity: float = 1.0,  # 하단 이미지가 주제 집중을 방해하면 낮춘다(예: 0.55)
) -> str:
    """블로그 썸네일 PNG 생성 (HTML→헤드리스 Chrome 캡처). 저장 경로 반환."""
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.common.by import By

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    html_str = _build_html(title, image_path, keywords, image_opacity=image_opacity)
    tmp = Path(tempfile.gettempdir()) / "naver_thumb.html"
    tmp.write_text(html_str, encoding="utf-8")

    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--hide-scrollbars")
    options.add_argument("--force-device-scale-factor=1")
    options.add_argument("--disable-gpu")
    options.add_argument(f"--window-size={THUMB_SIZE},{THUMB_SIZE + 400}")
    try:
        from automation.browser import _find_chrome_binary
        chrome_bin = _find_chrome_binary()
        if chrome_bin:
            options.binary_location = chrome_bin
    except Exception:
        pass

    driver = webdriver.Chrome(options=options)  # Selenium Manager가 올바른 드라이버 자동 설치
    try:
        driver.set_window_size(THUMB_SIZE, THUMB_SIZE + 400)
        driver.get(tmp.as_uri())
        import time as _t
        _t.sleep(0.4)  # 폰트 렌더 안정화
        card = driver.find_element(By.CSS_SELECTOR, ".card")
        png = card.screenshot_as_png
    finally:
        try:
            driver.quit()
        except Exception:
            pass

    out.write_bytes(png)
    logger.info(f"HTML 썸네일 생성 → {out} ({THUMB_SIZE}×{THUMB_SIZE})")
    return str(out)
