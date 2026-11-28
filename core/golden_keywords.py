"""골든 키워드 선정 — 네이버 실데이터(월간 검색량 · 블로그 문서수) 기반.

'월간 검색량은 있는데 콘텐츠(블로그 문서)는 적은' 중소형 키워드를 데이터로 골라
글 제목·본문의 핵심 키워드 축으로 쓴다. (감으로 고르는 게 아니라 숫자로 고른다)

흐름:
  1. extract_seed_keywords  — 원본 자료(글/스크린샷)에서 리서치용 시드 검색어 1~2개 추출 (가벼운 LLM 호출)
  2. research_golden_candidates — 시드별 연관 키워드의 검색량·블로그 문서수 조회 →
     골든점수(검색량 ÷ 문서수) 상위 후보 반환 → 확장 프롬프트에서 Claude가 관련성으로 3개 확정
"""
from __future__ import annotations

import logging
import math
from typing import Optional

logger = logging.getLogger(__name__)

MIN_MONTHLY_VOLUME = 100   # 월간 검색량이 이보다 적으면 후보 제외 (아무도 안 찾는 키워드)
MAX_CANDIDATES = 10        # 프롬프트에 넘길 후보 수 (이 중 관련성 좋은 3개를 Claude가 확정)
DOCS_PROBE_COUNT = 15      # 블로그 문서수를 실제 조회할 후보 수 — API 호출량 제한


SEED_PROMPT = """다음 원본 자료의 주제를 네이버에서 검색한다면 쓸 법한 '시드 검색어'를 2개만 뽑아주세요.

규칙:
- 각각 **정확히 2어절(단어 2개)** (예: '블로그 글쓰기', '인스타 팔로워', '피부 미백')
  ※ 길고 구체적인 문장형 검색어는 연관 키워드 확장이 안 되므로 금지 (예: '네이버 블로그 방문자 늘리기' ❌ → '블로그 방문자' ⭕)
- 두 개는 서로 다른 각도로 (예: 하나는 주제, 하나는 목적/효과)
- 너무 광범위한 한 단어(예: '블로그', 'AI')는 금지
- 다른 설명·번호·따옴표 없이, 검색어 2개만 쉼표로 구분해 한 줄로 출력

[원본 자료]
{thread_text}"""


def extract_seed_keywords(
    client,
    model: str,
    thread_text: str = "",
    images: Optional[list] = None,
) -> list[str]:
    """원본 자료에서 리서치용 시드 검색어 1~2개를 뽑는다.

    이미지는 앞쪽 3장까지만 사용 (시드 추출엔 충분하고, 수십 장 비전 비용을 아낌).
    """
    content: list = []
    for img in (images or [])[:3]:
        if img.get("data"):
            content.append({
                "type": "image",
                "source": {"type": "base64",
                           "media_type": img.get("media_type", "image/jpeg"),
                           "data": img["data"]},
            })
    source_text = (thread_text or "").strip()[:3000] or "(첨부 스크린샷의 내용을 보고 판단하세요)"
    content.append({"type": "text", "text": SEED_PROMPT.format(thread_text=source_text)})

    resp = client.messages.create(
        model=model, max_tokens=100,
        messages=[{"role": "user", "content": content}],
    )
    text = "".join(getattr(b, "text", "") for b in resp.content)
    seeds = [s.strip().strip("\"'“”") for s in text.replace("\n", ",").split(",")]
    seeds = [s for s in seeds if 1 < len(s) <= 30][:2]
    logger.info(f"시드 키워드 추출: {seeds}")
    return seeds


MIDSIZE_TARGET_VOLUME = 3000   # 문서수 조회 불가 시 '중소형' 기준점 (월간 검색량)


def _docs_available(env_config) -> bool:
    """블로그 검색 API(문서수 조회) 자격이 살아있는지 1회 프로브."""
    import requests
    try:
        r = requests.get(
            "https://openapi.naver.com/v1/search/blog",
            headers={"X-Naver-Client-Id": env_config.naver_client_id or "",
                     "X-Naver-Client-Secret": env_config.naver_client_secret or ""},
            params={"query": "테스트", "display": 1},
            timeout=5,
        )
        return r.status_code == 200
    except Exception:
        return False


def research_golden_candidates(env_config, seeds: list[str], notify=None) -> dict:
    """시드들의 연관 키워드를 실데이터로 평가해 골든 후보를 만든다.

    반환: {"candidates": [{keyword, volume, docs(조회불가면 None), golden_score}], "docs_ok": bool}
    - docs_ok=True  → 골든점수 = 검색량 ÷ (문서수+1) 정규화. '찾는 사람은 있는데 글은 적은' 순.
    - docs_ok=False → 블로그 검색 API 죽음(자격 만료 등). 검색량 큰 순으로 뽑으면 대형 키워드만
      나오므로, '중소형 검색량(월 ~3천 부근) 선호'로 대체 랭킹하고 UI에 경고를 띄운다.
    - 검색광고 API의 연관 키워드는 광고시장 기준이라 주제와 무관한 게 섞인다 →
      시드 토큰을 포함하는 키워드를 우선 필터링해 드리프트를 줄인다.
    실패해도 예외를 올리지 않는다 → 호출부가 기존 동작(AI 직접 선정)으로 폴백.
    """
    from core.keyword_researcher import NaverKeywordResearcher

    researcher = NaverKeywordResearcher(
        client_id=env_config.naver_client_id or "",
        client_secret=env_config.naver_client_secret or "",
        searchad_api_key=env_config.naver_searchad_api_key or "",
        searchad_secret_key=env_config.naver_searchad_secret_key or "",
        searchad_customer_id=env_config.naver_searchad_customer_id or "",
    )

    docs_ok = _docs_available(env_config)
    if not docs_ok:
        logger.warning("블로그 검색 API 인증 실패 — 문서수 없이 '중소형 검색량 우선'으로 대체합니다. "
                       "(developers.naver.com에서 Client ID/Secret 재발급 필요)")

    # 1) 검색량 수집 (연관 키워드 전체 — 여기서 검색량 상위로 자르면 대형 키워드만 남으므로 자르지 않는다)
    merged: dict[str, object] = {}
    for seed in seeds:
        if notify:
            notify(f"🔎 '{seed}' 연관 키워드 검색량 조회 중...")
        try:
            for kw in researcher._get_search_volume(seed):
                kw.calculate_golden_score()
                key = kw.keyword.replace(" ", "")
                if key and key not in merged:
                    merged[key] = kw
        except Exception as exc:
            logger.warning(f"키워드 리서치 실패(시드 '{seed}', 계속 진행): {exc}")

    if not merged:
        return {"candidates": [], "docs_ok": docs_ok}

    # 2) 검색량 미달(아무도 안 찾는) 키워드 제외 — 후보가 0개면 호출부가
    # 'AI 직접 선정'으로 깨끗하게 폴백하는 게 죽은 키워드를 축으로 쓰는 것보다 낫다.
    cands = [k for k in merged.values() if k.total_search_volume >= MIN_MONTHLY_VOLUME]
    if not cands:
        logger.warning("검색량 기준을 넘는 후보가 없음 — AI 직접 선정으로 폴백")
        return {"candidates": [], "docs_ok": docs_ok}

    # 3) 주제 드리프트 필터: 시드 토큰(2글자+)을 포함하는 키워드 우선. 충분하면 그것만 쓴다.
    #    (검색광고 연관 키워드는 광고시장 기준이라 꿈해몽·채용사이트 같은 무관 키워드가 섞임)
    seed_tokens = {t.lower() for s in seeds for t in s.split() if len(t) >= 2}
    if seed_tokens:
        related = [k for k in cands
                   if any(t in k.keyword.replace(" ", "").lower() for t in seed_tokens)]
        if len(related) >= 3:
            cands = related

    # 4) 중소형 선호로 예비 정렬 — 문서수 조회 대상을 압축하고 대형 일반 키워드를 뒤로 보낸다
    def midsize_dist(k):
        return abs(math.log10(max(k.total_search_volume, 1) / MIDSIZE_TARGET_VOLUME))
    cands.sort(key=midsize_dist)

    if docs_ok:
        # 5) 관련성·중소형으로 추려진 상위만 블로그 문서수 조회 → 골든점수(검색량÷문서수) 확정
        import time as _time
        probe = cands[:DOCS_PROBE_COUNT]
        for i, k in enumerate(probe):
            if notify and i % 5 == 0:
                notify(f"📊 블로그 문서수 조회 중... ({i + 1}/{len(probe)})")
            k.competition = researcher._get_blog_competition(k.keyword)
            k.calculate_golden_score()
            _time.sleep(0.1)
        max_ratio = max((k._raw_ratio for k in probe), default=1) or 1
        for k in probe:
            k.golden_score = round(k._raw_ratio / max_ratio * 100, 1)
        probe.sort(key=lambda k: k.golden_score, reverse=True)
        cands = probe
    else:
        # 문서수 조회 불가 → 중소형 선호 점수로 대체 (검색량이 월 3천 부근일수록 높음)
        for k in cands:
            k.golden_score = round(max(0.0, 100 - 40 * midsize_dist(k)), 1)

    out = [
        {"keyword": k.keyword, "volume": k.total_search_volume,
         "docs": (k.competition if docs_ok else None), "golden_score": k.golden_score}
        for k in cands[:MAX_CANDIDATES]
    ]
    logger.info(f"골든 후보(docs_ok={docs_ok}): "
                + ", ".join(f"{c['keyword']}({c['golden_score']})" for c in out))
    return {"candidates": out, "docs_ok": docs_ok}
