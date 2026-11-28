#!/usr/bin/env python3
"""
네이버 통합검색 화면(SERP) & 자동완성·연관검색어·스마트블록·AI 브리핑 정밀 분석기
====================================================================================
공식 API가 없는 네이버 통합검색(SERP) 첫 화면의 노출 지형과 영역별 순위를 실측합니다.

[수집 및 분석 항목]
1. 검색화면 키워드 확장 (비공식 공개 엔드포인트 + SSR/비동기 블록)
   - 자동완성 검색어 (ac.search.naver.com/nx/ac)
   - 함께 많이 찾는 검색어 / 연관검색어 (QRA 비동기 API s.search.naver.com/p/qra + SSR lst_related_srch)
   - AI 생성 관련질문 (PAA: People Also Ask, fqL_iaX 블록)
   - 숏텐츠 추천 키워드 (stX_cpT 블록)
   - (선택) 검색광고 API 키가 .env에 설정된 경우 월간 검색량(PC/MO) 및 연관 키워드 병기

2. 통합검색 영역별 노출 순서 및 첫 화면 칸 수 집계
   - AI 브리핑 (kbL_vcX / aib)
   - 인플루언서 블록 (ink_kif) & AI 픽 네이버 메이트 (apB_ugC)
   - 스마트블록 / 인기글 / 통합랭킹 (urB_boR, urB_b1R, urB_b2R, urB_b3R, sbl_* 등)
   - 첫 화면 콘텐츠 유형별 칸 수: 블로그(*b), 카페(*c), 웹문서(*w), 인플루언서(*a)

3. AI 브리핑(AI Briefing) 요약 및 인용된 출처 글(블로그·클립·카페·웹) 상세 추출
   - AI 요약문, 인용 출처 제목, 채널명(블로거명), URL, 플랫폼, 작성일

4. 상위 노출 글 제목 및 특정 블로그(--blog-id, 기본값: lifenknow) 순위 추적
"""
from __future__ import annotations

import argparse
import datetime
import html as html_lib
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"

USER_AGENT_PC = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
USER_AGENT_MO = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
)

AREA_NAME_MAP = {
    "pwl_nop": "파워링크 광고",
    "pwl": "파워링크 광고",
    "kbL_vcX": "AI 브리핑 (비디오/복합형)",
    "kbL_acX": "AI 브리핑 (답변형)",
    "vdB_cpC": "네이버 클립(Clip)",
    "ink_kif": "인플루언서 블록",
    "apB_ugC": "네이버 메이트 (AI 픽 크리에이터)",
    "kwX_ndT": "함께 많이 찾는 검색어",
    "fqL_iaX": "관련질문 (AI 생성 FAQ)",
    "urB_boR": "통합웹 1순위 (대표 웹문서)",
    "urB_b1R": "인기글 / 스마트블록 (1차 블록)",
    "urB_b2R": "통합랭킹 / 스마트블록 (2차 블록)",
    "urB_b3R": "통합랭킹 / 스마트블록 (3차 블록)",
    "urB_b4R": "통합랭킹 / 스마트블록 (4차 블록)",
    "nws_all": "뉴스 영역",
    "nws_1st": "뉴스 영역",
    "shp_dui": "네이버 가격비교",
    "shs_lis": "네이버플러스 스토어",
    "urB_imM": "이미지 영역",
    "stX_cpT": "숏텐츠 추천 토픽",
}

SOURCE_TYPE_MAP = {
    "*b": "블로그",
    "*c": "카페",
    "*w": "웹문서",
    "*a": "인플루언서",
}


def strip_tags(text: str) -> str:
    if not text:
        return ""
    cleaned = re.sub(r"<[^>]+>", "", text)
    cleaned = html_lib.unescape(cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def classify_url_source(url: str, src_code: str = "", ssuid: str = "") -> str:
    if src_code in SOURCE_TYPE_MAP:
        return SOURCE_TYPE_MAP[src_code]
    u = (url or "").lower()
    if "in.naver.com" in u or ssuid == "influencer":
        return "인플루언서"
    if "blog.naver.com" in u:
        return "블로그"
    if "cafe.naver.com" in u:
        return "카페"
    if ssuid == "web" or u.startswith("http"):
        return "웹문서"
    return "기타"


def fetch_autocomplete(query: str) -> list[str]:
    """네이버 검색창 자동완성 API (ac.search.naver.com/nx/ac) 호출."""
    q_enc = urllib.parse.quote(query)
    url = (
        f"https://ac.search.naver.com/nx/ac?q={q_enc}&con=1&frm=nv&ans=2"
        f"&r_format=json&r_enc=UTF-8&r_unicode=0&t_koreng=1&run=2&rev=4&q_enc=UTF-8&st=100"
    )
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT_PC,
            "Referer": "https://www.naver.com/",
            "Accept": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="ignore"))
        out = []
        for group in data.get("items", []):
            for item in group:
                if isinstance(item, list) and item and item[0]:
                    kw = item[0].strip()
                    if kw and kw not in out:
                        out.append(kw)
        return out
    except Exception:
        return []


def fetch_serp_html(query: str, device: str = "pc") -> str:
    """네이버 통합검색 HTML 조회."""
    q_enc = urllib.parse.quote(query)
    if device == "mobile":
        url = f"https://m.search.naver.com/search.naver?where=m_nexearch&sm=mtb_jum&query={q_enc}"
        ua = USER_AGENT_MO
    else:
        url = f"https://search.naver.com/search.naver?where=nexearch&sm=top_hty&fbm=0&ie=utf8&query={q_enc}"
        ua = USER_AGENT_PC

    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": ua,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "ko-KR,ko;q=0.9,en-US;q=0.8,en;q=0.7",
        },
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        return resp.read().decode("utf-8", errors="ignore")


def fetch_qra_keywords(api_url: str) -> list[dict]:
    """함께 많이 찾는 검색어(QRA) 비동기 엔드포인트 호출."""
    if not api_url:
        return []
    req = urllib.request.Request(
        api_url,
        headers={
            "User-Agent": USER_AGENT_PC,
            "Referer": "https://search.naver.com/",
            "Accept": "application/json, text/plain, */*",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="ignore"))
        contents = data.get("result", {}).get("contents", [])
        out = []
        for idx, c in enumerate(contents, 1):
            q = c.get("query") or strip_tags(c.get("title", ""))
            badge = (c.get("badge") or {}).get("text", "")
            if q:
                out.append({"rank": idx, "query": q, "badge": badge})
        return out
    except Exception:
        return []


def _extract_header_from_props(obj: dict) -> str:
    """Fender 블록 JSON 내부에서 헤더 타이틀 탐색."""
    state = (obj.get("data") or {}).get("state") or {}
    if isinstance(state.get("title"), str) and state["title"].strip():
        return strip_tags(state["title"])

    raw = json.dumps(obj, ensure_ascii=False)
    for pat in [
        r'"headerTitle"\s*:\s*"([^"]+)"',
        r'"prefix"\s*:\s*"([^"]+)"\s*,\s*"showIcon"\s*:\s*(?:true|false)\s*,\s*"subType"\s*:\s*"[^"]*"\s*,\s*"suffix"\s*:\s*"([^"]*)"',
        r'"title"\s*:\s*"([^"]{2,25})"\s*,\s*"type"\s*:\s*"basic"',
    ]:
        m = re.search(pat, raw)
        if m:
            return " ".join(g for g in m.groups() if g).strip()
    return ""


def parse_serp_html(html: str, query: str, fetch_remote_qra: bool = True) -> dict:
    """통합검색 HTML에서 Fender 블록, AI 브리핑, 연관검색어, 영역별 문서를 추출."""
    decoder = json.JSONDecoder()
    fdr_pattern = re.compile(r'entry\.bootstrap\(document\.getElementById\("(fdr-[a-f0-9]+)"\),\s*')

    # 1. 페이지 내 모든 섹션 순서(파워링크/쇼핑 등 비-Fender 포함) 파악
    section_order: list[dict] = []
    for m in re.finditer(
        r'<(?:section|div)[^>]+(?:data-fender-root|data-slog-container="([^"]+)"|data-nlog-area="(pwl[^"]*)")[^>]*>',
        html,
    ):
        tag = m.group(0)
        fdr_m = re.search(r'id="(fdr-[a-f0-9]+)"', tag)
        slog_m = re.search(r'data-slog-container="([^"]+)"', tag)
        meta_m = re.search(r'data-meta-area="([^"]+)"', tag)
        nlog_m = re.search(r'data-nlog-area="([^"]+)"', tag)
        area = (
            (meta_m.group(1) if meta_m else "")
            or (slog_m.group(1) if slog_m else "")
            or (nlog_m.group(1) if nlog_m else "")
        )
        section_order.append({
            "pos": m.start(),
            "fdr_id": fdr_m.group(1) if fdr_m else None,
            "area": area,
        })

    # 2. Fender JSON 디코딩
    fdr_objects: dict[str, dict] = {}
    for m in fdr_pattern.finditer(html):
        fdr_id = m.group(1)
        try:
            obj, _ = decoder.raw_decode(html, m.end())
            fdr_objects[fdr_id] = obj
        except Exception:
            continue

    ai_briefings: list[dict] = []
    also_searched: list[dict] = []
    related_questions: list[dict] = []
    shortents_topics: list[str] = []
    ai_mates: list[dict] = []
    organic_items: list[dict] = []
    area_groups: list[dict] = []

    current_group: dict | None = None

    def flush_group():
        nonlocal current_group
        if current_group:
            area_groups.append(current_group)
            current_group = None

    for sec in section_order:
        fdr_id = sec["fdr_id"]
        area = sec["area"]

        if not fdr_id:
            # 비-Fender 영역 (파워링크, 가격비교, 플러스스토어 등)
            if area in ("pwl_nop", "pwl", "shp_dui", "shs_lis"):
                flush_group()
                area_groups.append({
                    "area": area,
                    "area_label": AREA_NAME_MAP.get(area, area),
                    "ssuid": "ad_or_shop",
                    "items": [],
                })
            continue

        obj = fdr_objects.get(fdr_id)
        if not obj:
            continue

        meta = obj.get("meta") or {}
        area = meta.get("area") or area
        ssuid = meta.get("ssuid") or ""
        ssuid_extra = meta.get("ssuidExtra") or ""
        block_id = (obj.get("refs") or {}).get("blockId") or ""
        body = obj.get("body") or {}
        props = body.get("props") if isinstance(body, dict) else {}
        if not isinstance(props, dict):
            props = {}
        state = (obj.get("data") or {}).get("state") or {}

        # (A) AI 브리핑 블록
        if "ai-briefing" in block_id or "ai_briefing" in ssuid_extra or area.startswith("kbL_"):
            flush_group()
            summary_parts = []
            for c in props.get("contents") or []:
                c_type = c.get("type")
                c_data = c.get("data") or {}
                if c_type == "markdown" and c_data.get("markdown"):
                    summary_parts.append(strip_tags(c_data["markdown"]))
                elif c_type == "html" and c_data.get("html"):
                    summary_parts.append(strip_tags(c_data["html"]))
            sources = []
            for idx, src in enumerate(props.get("sources") or [], 1):
                sources.append({
                    "rank": idx,
                    "title": strip_tags(src.get("title", "")),
                    "source_name": src.get("sourceName", ""),
                    "platform": src.get("platform", ""),
                    "url": src.get("url", ""),
                    "date": src.get("dateText", "") or src.get("dateTime", "")[:10],
                    "snippet": strip_tags(src.get("content", "")),
                })
            ai_briefings.append({
                "area": area,
                "block_id": block_id,
                "summary": " ".join(summary_parts).strip(),
                "sources": sources,
            })
            area_groups.append({
                "area": area,
                "area_label": f"AI 브리핑 (인용 {len(sources)}건)",
                "ssuid": ssuid,
                "items": [],
            })
            continue

        # (B) 함께 많이 찾는 검색어 (QRA)
        if ssuid == "qra" or "qra" in block_id or area == "kwX_ndT":
            flush_group()
            api_url = props.get("apiURL", "")
            if fetch_remote_qra and api_url:
                also_searched = fetch_qra_keywords(api_url)
            area_groups.append({
                "area": area,
                "area_label": f"함께 많이 찾는 검색어 ({len(also_searched)}개)",
                "ssuid": ssuid,
                "items": [],
            })
            continue

        # (C) 관련질문 (AI 생성 PAA)
        if ssuid == "fuq" or "related-questions" in block_id or area == "fqL_iaX":
            flush_group()
            for child in props.get("children") or []:
                c_props = child.get("props") or {}
                for q_item in c_props.get("questions") or []:
                    q_title = strip_tags(q_item.get("title", ""))
                    ans_md = strip_tags((q_item.get("answer") or {}).get("markdown", ""))
                    q_sources = []
                    for s in (q_item.get("answer") or {}).get("sources") or []:
                        q_sources.append({
                            "title": strip_tags(s.get("title", "")),
                            "source_name": s.get("sourceName", ""),
                            "url": s.get("url", ""),
                        })
                    if q_title:
                        related_questions.append({
                            "question": q_title,
                            "answer_summary": ans_md[:160] + ("..." if len(ans_md) > 160 else ""),
                            "sources": q_sources,
                        })
            area_groups.append({
                "area": area,
                "area_label": f"AI 관련질문 ({len(related_questions)}건)",
                "ssuid": ssuid,
                "items": [],
            })
            continue

        # (D) 네이버 메이트 (AI 픽 크리에이터)
        if "aipick" in block_id or area == "apB_ugC":
            flush_group()
            div_idx = html.find(f'id="{fdr_id}"')
            div_chunk = html[div_idx : div_idx + 70000] if div_idx >= 0 else ""
            topic_m = re.search(r"([가-힣A-Za-z·/\s]+주제\s*네이버\s*메이트)", div_chunk)
            topic_title = strip_tags(topic_m.group(1)) if topic_m else "네이버 메이트 (AI 픽 크리에이터)"
            for am in re.finditer(
                r'<a[^>]+href="(https?://(?:blog|cafe|in)\.naver\.com/[^"]+)"[^>]*>(.*?)</a>',
                div_chunk,
                re.S,
            ):
                href = am.group(1)
                spans = [
                    strip_tags(s)
                    for s in re.findall(r">([^<>]+)<", am.group(2))
                    if strip_tags(s) and strip_tags(s) != "새 창 열림"
                ]
                if len(spans) >= 2:
                    name = spans[0]
                    platform = (
                        spans[1]
                        if spans[1] in ("블로그", "카페", "인플루언서")
                        else ("카페" if "cafe.naver.com" in href else "블로그")
                    )
                    quote_str = next((s for s in spans if "인용" in s), "")
                    desc = spans[-1] if len(spans) >= 4 else ""
                    if not any(x["url"] == href for x in ai_mates):
                        ai_mates.append({
                            "rank": len(ai_mates) + 1,
                            "topic": topic_title,
                            "name": name,
                            "platform": platform,
                            "quote_count": quote_str,
                            "description": desc,
                            "url": href,
                        })
            area_groups.append({
                "area": area,
                "area_label": f"{topic_title} ({len(ai_mates)}명)",
                "ssuid": ssuid,
                "items": [],
            })
            continue

        # (E) 숏텐츠 추천 키워드
        if ssuid == "shortents" or "shortents" in block_id or area == "stX_cpT":
            flush_group()
            for child in props.get("children") or []:
                c_props = child.get("props") or {}
                for c_item in c_props.get("contents") or []:
                    t = strip_tags(c_item.get("title", ""))
                    if t:
                        shortents_topics.append(t)
            area_groups.append({
                "area": area,
                "area_label": f"숏텐츠 추천 토픽 ({len(shortents_topics)}건)",
                "ssuid": ssuid,
                "items": [],
            })
            continue

        # (F) 일반 콘텐츠 블록 (인플루언서, 웹문서, 인기글/스마트블록/통합랭킹)
        items = state.get("items") or []
        if items and isinstance(items, list):
            if not current_group or current_group["area"] != area:
                flush_group()
                header_title = _extract_header_from_props(obj)
                label = AREA_NAME_MAP.get(area, header_title or f"스마트블록/영역 ({area})")
                if header_title and header_title not in label:
                    label = f"{label} [{header_title}]"
                current_group = {
                    "area": area,
                    "area_label": label,
                    "ssuid": ssuid,
                    "items": [],
                }

            for it in items:
                title = strip_tags(it.get("title", ""))
                url = it.get("titleHref") or it.get("contentHref") or it.get("href") or it.get("url") or ""
                sp = it.get("sourceProfile") or it.get("profile") or {}
                author = strip_tags(sp.get("title", ""))
                author_url = sp.get("titleHref") or sp.get("imageHref") or sp.get("href") or ""
                sub_texts = [strip_tags(st.get("text", "")) for st in (sp.get("subTexts") or []) if st.get("text")]
                date_str = sp.get("createdDate") or (sub_texts[-1] if sub_texts else "")
                mate_cnt = sp.get("mateCitationCount")
                if isinstance(mate_cnt, int) and mate_cnt > 0:
                    if mate_cnt >= 10000:
                        quote_badge = f"{mate_cnt // 10000:,}만 인용"
                    else:
                        quote_badge = f"{mate_cnt:,}회 인용"
                else:
                    quote_badge = sub_texts[0] if len(sub_texts) >= 2 and "인용" in sub_texts[0] else ""

                click_title = (it.get("clickLog") or {}).get("title") or {}
                src_code = click_title.get("source", "")
                area_rank = click_title.get("r") or (len(current_group["items"]) + 1)
                doc_type = classify_url_source(url, src_code, ssuid)

                is_influencer = ("in.naver.com" in (author_url or "")) or ("in.naver.com" in (url or "")) or (doc_type == "인플루언서")
                m_cnt_val = mate_cnt if isinstance(mate_cnt, int) else 0
                if m_cnt_val >= 5_000_000 and is_influencer:
                    inf_level = 15
                    inf_tier = "Lv.15 (최상위 인플루언서·메이트)"
                elif m_cnt_val >= 1_000_000 or (is_influencer and m_cnt_val >= 300_000):
                    inf_level = 14
                    inf_tier = "Lv.14 (상위 인플루언서·메이트)"
                elif is_influencer or m_cnt_val >= 300_000:
                    inf_level = 13
                    inf_tier = "Lv.13 (인플루언서 / 우수 메이트)"
                elif m_cnt_val >= 50_000:
                    inf_level = 11
                    inf_tier = "Lv.11 (최적+ 메이트 블로거)"
                elif m_cnt_val > 0:
                    inf_level = 10
                    inf_tier = "Lv.10 (메이트 인용 블로거)"
                elif doc_type in ("블로그", "카페"):
                    inf_level = 8
                    inf_tier = "Lv.8~9 (일반 최적/준최 상위)"
                else:
                    inf_level = 0
                    inf_tier = "-"

                snippet = strip_tags(it.get("content") or it.get("bodyText") or "")
                entry = {
                    "overall_order": len(organic_items) + 1,
                    "area": area,
                    "area_label": current_group["area_label"],
                    "area_rank": area_rank,
                    "doc_type": doc_type,
                    "source_code": src_code,
                    "title": title,
                    "author": author,
                    "author_url": author_url,
                    "is_influencer": is_influencer,
                    "mate_citation_count": m_cnt_val,
                    "influence_level": inf_level,
                    "influence_tier": inf_tier,
                    "date": date_str,
                    "quote_badge": quote_badge,
                    "url": url,
                    "snippet": snippet[:120] + ("..." if len(snippet) > 120 else ""),
                }
                current_group["items"].append(entry)
                organic_items.append(entry)
        else:
            flush_group()
            area_groups.append({
                "area": area,
                "area_label": AREA_NAME_MAP.get(area, area),
                "ssuid": ssuid,
                "items": [],
            })

    flush_group()

    # 3. SSR 연관검색어 (하단 lst_related_srch 등)
    ssr_related = []
    for m in re.finditer(r'<div class="tit">([^<]+)</div>', html):
        kw = strip_tags(m.group(1))
        if kw and kw not in ssr_related:
            ssr_related.append(kw)

    # 4. 첫 화면 콘텐츠 유형별 칸 수 집계
    counts = {"블로그": 0, "카페": 0, "웹문서": 0, "인플루언서": 0, "기타": 0}
    for item in organic_items:
        dt = item["doc_type"]
        counts[dt] = counts.get(dt, 0) + 1

    return {
        "query": query,
        "collected_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S KST"),
        "counts": counts,
        "total_organic_slots": len(organic_items),
        "area_groups": area_groups,
        "organic_items": organic_items,
        "ai_briefings": ai_briefings,
        "ai_mates": ai_mates,
        "also_searched": also_searched,
        "ssr_related_keywords": ssr_related,
        "related_questions": related_questions,
        "shortents_topics": shortents_topics,
    }


def try_fetch_searchad_related(query: str, max_items: int = 15) -> list[dict]:
    """(.env에 SearchAd API 키가 있을 때만) 검색광고 연관 키워드 및 월간 검색량 조회."""
    try:
        from dotenv import load_dotenv
        load_dotenv(BASE_DIR / ".env")
        api_key = os.getenv("NAVER_SEARCHAD_API_KEY")
        secret_key = os.getenv("NAVER_SEARCHAD_SECRET_KEY")
        customer_id = os.getenv("NAVER_SEARCHAD_CUSTOMER_ID")
        if not (api_key and secret_key and customer_id):
            return []
        from core.keyword_researcher import NaverKeywordResearcher
        researcher = NaverKeywordResearcher(
            client_id=os.getenv("NAVER_CLIENT_ID", ""),
            client_secret=os.getenv("NAVER_CLIENT_SECRET", ""),
            searchad_api_key=api_key,
            searchad_secret_key=secret_key,
            searchad_customer_id=customer_id,
        )
        res = researcher._get_search_volume(query)
        out = []
        for r in res[:max_items]:
            out.append({
                "keyword": r.keyword,
                "pc": r.search_volume_pc,
                "mobile": r.search_volume_mobile,
                "total": r.total_search_volume,
                "comp_idx": r.competition_level,
            })
        return out
    except Exception:
        return []


def build_markdown_report(
    serp: dict,
    autocomplete: list[str],
    searchad_keywords: list[dict],
    target_blog_id: str = "lifenknow",
) -> str:
    query = serp["query"]
    counts = serp["counts"]
    total_slots = serp["total_organic_slots"]

    lines: list[str] = []
    lines.append(f"# 네이버 통합검색(SERP) 정밀 분석 리포트: `{query}`")
    lines.append("")
    lines.append(f"- **분석 검색어**: `{query}`")
    lines.append(f"- **수집 시각**: `{serp['collected_at']}`")
    lines.append(f"- **추적 대상 블로그 ID**: `{target_blog_id}`")
    lines.append("")
    lines.append("---")
    lines.append("")

    # 1. 첫 화면 영역 구성 & 콘텐츠 유형별 칸 수
    lines.append("## 1. 첫 화면 콘텐츠 칸 수 및 노출 영역 배치")
    lines.append("")
    lines.append("### ① 첫 화면 문서 유형별 칸 수 요약")
    lines.append("")
    lines.append("| 구분 | 블로그 (`*b`) | 카페 (`*c`) | 웹문서 (`*w`) | 인플루언서 (`*a`) | 합계 |")
    lines.append("|---|---:|---:|---:|---:|---:|")
    lines.append(
        f"| **첫 화면 노출 칸 수** | **{counts.get('블로그', 0)}칸** | **{counts.get('카페', 0)}칸** "
        f"| **{counts.get('웹문서', 0)}칸** | **{counts.get('인플루언서', 0)}칸** | **{total_slots}칸** |"
    )
    if total_slots > 0:
        b_pct = counts.get("블로그", 0) / total_slots * 100
        c_pct = counts.get("카페", 0) / total_slots * 100
        w_pct = counts.get("웹문서", 0) / total_slots * 100
        i_pct = counts.get("인플루언서", 0) / total_slots * 100
        lines.append(
            f"| **비중 (%)** | {b_pct:.1f}% | {c_pct:.1f}% | {w_pct:.1f}% | {i_pct:.1f}% | 100.0% |"
        )
    lines.append("")
    lines.append("### ② 통합검색 첫 화면 섹션 배치 순서 (위 → 아래)")
    lines.append("")
    for idx, grp in enumerate(serp["area_groups"], 1):
        items = grp["items"]
        if items:
            type_breakdown = {}
            for it in items:
                type_breakdown[it["doc_type"]] = type_breakdown.get(it["doc_type"], 0) + 1
            bd_str = ", ".join(f"{k} {v}칸" for k, v in type_breakdown.items())
            lines.append(f"{idx}. **{grp['area_label']}** (`{grp['area']}`) — 총 {len(items)}칸 ({bd_str})")
        else:
            lines.append(f"{idx}. **{grp['area_label']}** (`{grp['area']}`)")

    lines.append("")
    lines.append("---")
    lines.append("")

    # 2. AI 브리핑 및 인용된 글
    lines.append("## 2. AI 브리핑 (AI Briefing) 및 인용 출처 글")
    lines.append("")
    if not serp["ai_briefings"]:
        lines.append("- 해당 검색어에는 현재 **AI 브리핑** 블록이 노출되지 않습니다.")
    else:
        for b_idx, aib in enumerate(serp["ai_briefings"], 1):
            lines.append(f"### ① AI 브리핑 #{b_idx} (`{aib['area']}`)")
            if aib["summary"]:
                lines.append(f"- **AI 요약문**: {aib['summary']}")
            sources = aib["sources"]
            lines.append(f"- **인용된 출처 글 ({len(sources)}건)**:")
            lines.append("")
            if sources:
                lines.append("| 순번 | 플랫폼 | 채널/블로거 | 인용된 글 제목 | 작성일 | URL |")
                lines.append("|---:|---|---|---|---|---|")
                for s in sources:
                    is_mine = " ⭐**(내 블로그)**" if target_blog_id and target_blog_id in s["url"] else ""
                    lines.append(
                        f"| {s['rank']} | {s['platform']} | {s['source_name']}{is_mine} "
                        f"| {s['title']} | {s['date']} | `{s['url']}` |"
                    )
    lines.append("")
    lines.append("---")
    lines.append("")

    # 3. 통합검색 영역별 순위 (인플루언서·스마트블록·인기글·통합랭킹) 및 상위 글 제목
    lines.append("## 3. 통합검색 영역별 순위 및 상위 노출 글 제목")
    lines.append("")
    my_hits = [
        it for it in serp["organic_items"]
        if target_blog_id and (target_blog_id in it["url"] or target_blog_id in it["author_url"])
    ]
    if my_hits:
        lines.append(f"> ⭐ **`{target_blog_id}` 노출 감지 ({len(my_hits)}건)**:")
        for hit in my_hits:
            lines.append(
                f"> - **{hit['area_label']} {hit['area_rank']}위** (전체 {hit['overall_order']}번째): "
                f"`{hit['title']}` ({hit['url']})"
            )
        lines.append("")
    else:
        lines.append(f"> ℹ️ 첫 화면 통합검색 문서({total_slots}건) 내 `{target_blog_id}` 블로그 노출 없음")
        lines.append("")

    for grp in serp["area_groups"]:
        items = grp["items"]
        if not items:
            continue
        lines.append(f"### ▸ {grp['area_label']} (`{grp['area']}` — {len(items)}칸)")
        lines.append("")
        lines.append("| 영역순위 | 유형 | 작성자/출처 | 인용/정보 | 작성자 영향력(15단계 환산) | 상위 글 제목 | 작성일 | URL |")
        lines.append("|---:|---|---|---|---|---|---|---|")
        for it in items:
            star = " ⭐" if target_blog_id and (target_blog_id in it["url"] or target_blog_id in it["author_url"]) else ""
            badge = it["quote_badge"] or "-"
            inf_tier = it.get("influence_tier", "-")
            short_url = it["url"].replace("https://", "").replace("http://", "")
            if "?" in short_url and ("cafe.naver.com" in short_url or "in.naver.com" in short_url):
                short_url = short_url.split("?")[0]
            lines.append(
                f"| **{it['area_rank']}위** | {it['doc_type']} | {it['author']}{star} "
                f"| {badge} | {inf_tier} | {it['title']} | {it['date']} | `{short_url}` |"
            )
        lines.append("")

    lines.append("---")
    lines.append("")

    # 3-2. 블로그/카페/인플루언서 TOP 7 및 「작성자 영향력」 15단계 자체 진단
    lines.append("## 4. 블로그 · 카페 · 인플루언서 TOP 7 및 「작성자 영향력」 진단")
    lines.append("")
    blog_inf_items = [it for it in serp["organic_items"] if it["doc_type"] in ("블로그", "인플루언서")][:7]
    cafe_items = [it for it in serp["organic_items"] if it["doc_type"] == "카페"][:7]

    if blog_inf_items:
        avg_lv = sum(it.get("influence_level", 8) for it in blog_inf_items) / len(blog_inf_items)
        inf_cnt = sum(1 for it in blog_inf_items if it.get("is_influencer"))
        mate_cnt_num = sum(1 for it in blog_inf_items if it.get("mate_citation_count", 0) > 0)
        avg_cite = int(sum(it.get("mate_citation_count", 0) for it in blog_inf_items) / len(blog_inf_items))
        if avg_lv >= 13.5:
            diff_badge = "🔴 최상 (Lv.14~15 인플루언서·메이트 장악 — 롱테일 우회 권장)"
        elif avg_lv >= 11.5:
            diff_badge = "🟠 상 (Lv.12~13 우수 메이트·인플루언서 다수)"
        elif avg_lv >= 9.5:
            diff_badge = "🟡 중 (Lv.10~11 최적 블로거 경쟁)"
        else:
            diff_badge = "🟢 하~중하 (Lv.7~9 일반/준최 블로거 진입 가능)"

        lines.append("### ① 상위 노출 블로그·인플루언서 TOP 7 「작성자 영향력」 요약")
        lines.append(f"- **TOP {len(blog_inf_items)} 평균 작성자 영향력**: **Lv.{avg_lv:.1f} / 15단계** ({diff_badge})")
        lines.append(f"- **인플루언서 비중**: {inf_cnt}/{len(blog_inf_items)}명 ({inf_cnt/len(blog_inf_items)*100:.0f}%)")
        lines.append(f"- **AI 메이트 인용 보유 블로거 비중**: {mate_cnt_num}/{len(blog_inf_items)}명 (평균 누적 인용수: `{avg_cite:,}회`)")
        lines.append("")
        lines.append("| TOP 순위 | 노출 영역 | 유형 | 블로거/창작자 | 누적 AI 인용수 | 작성자 영향력(15단계) | 글 제목 | 작성일 |")
        lines.append("|---:|---|---|---|---:|---|---|---|")
        for idx, it in enumerate(blog_inf_items, 1):
            c_str = f"{it['mate_citation_count']:,}회 ({it['quote_badge']})" if it.get("mate_citation_count") else "-"
            lines.append(
                f"| **TOP {idx}** | {it['area']} ({it['area_rank']}위) | {it['doc_type']} | **{it['author']}** "
                f"| {c_str} | **{it['influence_tier']}** | {it['title']} | {it['date']} |"
            )
        lines.append("")

    if cafe_items:
        lines.append(f"### ② 상위 노출 카페 글 TOP {len(cafe_items)}")
        lines.append("")
        lines.append("| TOP 순위 | 노출 영역 | 카페명 | 글 제목 | 작성일 | URL |")
        lines.append("|---:|---|---|---|---|---|")
        for idx, it in enumerate(cafe_items, 1):
            short_url = it["url"].split("?")[0].replace("https://", "")
            lines.append(
                f"| **TOP {idx}** | {it['area']} ({it['area_rank']}위) | **{it['author']}** | {it['title']} | {it['date']} | `{short_url}` |"
            )
        lines.append("")

    # 3-3. 네이버 메이트 (AI 픽 크리에이터) 명단
    ai_mates = serp.get("ai_mates") or []
    if ai_mates:
        topic_name = ai_mates[0].get("topic", "네이버 메이트")
        lines.append(f"### ③ {topic_name} 명단 ({len(ai_mates)}명)")
        lines.append("")
        lines.append("| 순번 | 플랫폼 | 크리에이터 / 커뮤니티명 | 누적 AI 인용수 | 소개 설명 | URL |")
        lines.append("|---:|---|---|---|---|---|")
        for m in ai_mates:
            lines.append(
                f"| {m['rank']} | {m['platform']} | **{m['name']}** | `{m['quote_count']}` "
                f"| {m['description']} | `{m['url']}` |"
            )
        lines.append("")

    lines.append("---")
    lines.append("")

    # 5. 검색화면 자동완성·함께 찾는 검색어·연관질문·검색광고 키워드
    lines.append("## 5. 검색화면 키워드 확장 (자동완성 · 함께 찾는 검색어 · AI 관련질문)")
    lines.append("")
    lines.append(f"### ① 검색창 자동완성 검색어 ({len(autocomplete)}개)")
    if autocomplete:
        lines.append("  " + " | ".join(f"`{kw}`" for kw in autocomplete))
    else:
        lines.append("- 자동완성 결과 없음")
    lines.append("")

    lines.append(f"### ② 함께 많이 찾는 검색어 / 연관검색어 ({len(serp['also_searched'])}개)")
    if serp["also_searched"]:
        items_str = []
        for item in serp["also_searched"]:
            b_txt = f" ({item['badge']})" if item.get("badge") else ""
            items_str.append(f"{item['rank']}. `{item['query']}`{b_txt}")
        lines.append("  " + " | ".join(items_str))
    elif serp["ssr_related_keywords"]:
        lines.append("  " + " | ".join(f"`{kw}`" for kw in serp["ssr_related_keywords"]))
    else:
        lines.append("- 노출된 연관/함께 찾는 검색어 없음")
    lines.append("")

    lines.append(f"### ③ AI 생성 관련질문 (People Also Ask, {len(serp['related_questions'])}건)")
    if serp["related_questions"]:
        for idx, rq in enumerate(serp["related_questions"], 1):
            lines.append(f"{idx}. **{rq['question']}**")
            if rq["answer_summary"]:
                lines.append(f"   - 요약: {rq['answer_summary']}")
    else:
        lines.append("- 관련질문 블록 없음")
    lines.append("")

    if serp["shortents_topics"]:
        lines.append(f"### ④ 숏텐츠 추천 토픽 ({len(serp['shortents_topics'])}건)")
        for idx, t in enumerate(serp["shortents_topics"][:10], 1):
            lines.append(f"- {t}")
        lines.append("")

    if searchad_keywords:
        lines.append(f"### ⑤ 검색광고 API 연관 키워드 및 월간 검색량 (상위 {len(searchad_keywords)}개)")
        lines.append("")
        lines.append("| 연관 키워드 | PC 월간 검색량 | 모바일 월간 검색량 | 합계 | 경쟁정도 |")
        lines.append("|---|---:|---:|---:|---|")
        for sk in searchad_keywords:
            lines.append(f"| `{sk['keyword']}` | {sk['pc']:,} | {sk['mobile']:,} | **{sk['total']:,}** | {sk['comp_idx']} |")
        lines.append("")

    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="네이버 통합검색(SERP) 영역별 순위·AI 브리핑·자동완성·칸 수 분석기")
    parser.add_argument("queries", nargs="*", help="분석할 검색어 (여러 개 입력 가능)")
    parser.add_argument("--blog-id", default="lifenknow", help="순위 노출 여부를 추적할 내 블로그 ID (기본값: lifenknow)")
    parser.add_argument("--html-file", default=None, help="네트워크 호출 대신 로컬에 저장된 SERP HTML 파일 분석 (테스트용)")
    parser.add_argument("--json-out", default=None, help="분석 결과 JSON 저장 경로")
    parser.add_argument("--md-out", default=None, help="분석 리포트 마크다운 저장 경로")
    args = parser.parse_args()

    if not args.queries and not args.html_file:
        parser.error("검색어를 최소 1개 입력하거나 --html-file 옵션을 지정해 주세요.")

    queries = args.queries or ["제육볶음 레시피"]
    all_results = []

    for q in queries:
        if args.html_file:
            html_text = Path(args.html_file).read_text(encoding="utf-8", errors="ignore")
            ac_list = []
            serp_data = parse_serp_html(html_text, q, fetch_remote_qra=False)
            searchad_list = []
        else:
            ac_list = fetch_autocomplete(q)
            html_text = fetch_serp_html(q, device="pc")
            serp_data = parse_serp_html(html_text, q, fetch_remote_qra=True)
            searchad_list = try_fetch_searchad_related(q)

        serp_data["autocomplete"] = ac_list
        serp_data["searchad_keywords"] = searchad_list
        all_results.append(serp_data)

        report_md = build_markdown_report(
            serp=serp_data,
            autocomplete=ac_list,
            searchad_keywords=searchad_list,
            target_blog_id=args.blog_id,
        )

        if args.md_out:
            out_md_path = Path(args.md_out)
        else:
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            safe_q = re.sub(r"[^\w가-힣\-]+", "_", q).strip("_")
            date_compact = datetime.date.today().strftime("%Y%m%d")
            out_md_path = DATA_DIR / f"serp_analysis_{safe_q}_{date_compact}.md"

        out_md_path.write_text(report_md, encoding="utf-8")
        print(report_md)
        print(f"\n[SAVED MARKDOWN] {out_md_path}")

        if not args.json_out:
            safe_q = re.sub(r"[^\w가-힣\-]+", "_", q).strip("_")
            date_compact = datetime.date.today().strftime("%Y%m%d")
            default_json_path = DATA_DIR / f"serp_analysis_{safe_q}_{date_compact}.json"
            default_json_path.write_text(json.dumps(serp_data, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"[SAVED JSON] {default_json_path}")

    if args.json_out:
        out_json_path = Path(args.json_out)
        out_json_path.parent.mkdir(parents=True, exist_ok=True)
        out_json_path.write_text(
            json.dumps(all_results if len(all_results) > 1 else all_results[0], ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        print(f"[SAVED JSON] {out_json_path}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
