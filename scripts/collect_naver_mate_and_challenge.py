#!/usr/bin/env python3
"""
네이버 인플루언서 키워드 챌린지 (키워드 · 참여 인원) & 네이버 메이트 명단 수집기
=================================================================================
- 비로그인(무쿠키) 공개 웹/API 조회를 통해 계정 리스크 없이 수집합니다.
1. 키워드 챌린지 (https://in.naver.com/keywords)
   - 카테고리별 추천 챌린지 키워드 및 참여 창작자(인원) 수 추출
2. 네이버 메이트 명단 (https://mate.naver.com/#partners 및 통합검색 apB_ugC 블록)
   - 주제별 공식 선정 크리에이터(블로그) 및 커뮤니티(카페), 누적 AI 인용수 추출
"""
from __future__ import annotations

import argparse
import datetime
import html as html_lib
import json
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"

USER_AGENT_PC = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)


def strip_tags(text: str) -> str:
    if not text:
        return ""
    cleaned = re.sub(r"<[^>]+>", "", text)
    cleaned = html_lib.unescape(cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def fetch_url(url: str, referer: str = "https://www.naver.com/") -> str:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT_PC,
            "Referer": referer,
            "Accept": "text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8",
            "Accept-Language": "ko-KR,ko;q=0.9",
        },
    )
    with urllib.request.urlopen(req, timeout=12) as resp:
        return resp.read().decode("utf-8", errors="ignore")


def parse_keyword_challenge_html(html: str) -> list[dict]:
    """in.naver.com/keywords HTML 또는 내장 JSON(__NEXT_DATA__ / window.__PRELOADED_STATE__)에서 키워드·참여인원 파싱."""
    items: list[dict] = []

    # 1. JSON state 탐색 (__NEXT_DATA__ 등)
    for m in re.finditer(r'"keyword"\s*:\s*"([^"]+)"[^{}]{0,300}?"(?:participantCount|creatorCount|contentCount|count)"\s*:\s*(\d+)', html):
        kw = m.group(1).strip()
        cnt = int(m.group(2))
        if kw and not any(x["keyword"] == kw for x in items):
            items.append({"keyword": kw, "participants": cnt, "category": ""})

    # 2. HTML DOM 패턴 탐색 (키워드명 + 참여 N명/건)
    if not items:
        for block_m in re.finditer(r'<(?:li|div|a)[^>]*class="[^"]*(?:keyword|item|card)[^"]*"[^>]*>(.*?)</(?:li|div|a)>', html, re.S):
            chunk = block_m.group(1)
            texts = [strip_tags(t) for t in re.findall(r">([^<>]+)<", chunk) if strip_tags(t)]
            if not texts:
                continue
            kw_cand = ""
            part_cnt = None
            for t in texts:
                m_cnt = re.search(r"([\d,]+)\s*(?:명|건|참여)", t)
                if m_cnt:
                    part_cnt = int(m_cnt.group(1).replace(",", ""))
                elif not kw_cand and 1 < len(t) <= 25 and not t.startswith("#"):
                    kw_cand = t
            if kw_cand and part_cnt is not None and not any(x["keyword"] == kw_cand for x in items):
                items.append({"keyword": kw_cand, "participants": part_cnt, "category": ""})

    return items


def parse_mate_from_serp_html(html: str) -> dict:
    """통합검색 HTML 내 apB_ugC (네이버 메이트) 블록에서 주제명 및 크리에이터 명단 추출."""
    decoder = json.JSONDecoder()
    pattern = re.compile(r'entry\.bootstrap\(document\.getElementById\("(fdr-[a-f0-9]+)"\),\s*')

    for m in pattern.finditer(html):
        try:
            obj, _ = decoder.raw_decode(html, m.end())
        except Exception:
            continue
        meta = obj.get("meta") or {}
        area = meta.get("area") or ""
        block_id = (obj.get("refs") or {}).get("blockId") or ""
        if area != "apB_ugC" and "aipick" not in block_id:
            continue

        fdr_id = m.group(1)
        div_idx = html.find(f'id="{fdr_id}"')
        div_chunk = html[div_idx : div_idx + 70000] if div_idx >= 0 else ""

        # 헤더 제목 (예: 레시피 주제 네이버 메이트)
        topic_m = re.search(r"([가-힣A-Za-z·/\s]+주제\s*네이버\s*메이트)", div_chunk)
        topic_title = strip_tags(topic_m.group(1)) if topic_m else "네이버 메이트"

        # <a> 태그 기반 추출
        mates = []
        for am in re.finditer(r'<a[^>]+href="(https?://(?:blog|cafe|in)\.naver\.com/[^"]+)"[^>]*>(.*?)</a>', div_chunk, re.S):
            href = am.group(1)
            spans = [strip_tags(s) for s in re.findall(r">([^<>]+)<", am.group(2)) if strip_tags(s) and strip_tags(s) != "새 창 열림"]
            if len(spans) >= 2:
                name = spans[0]
                platform = spans[1] if spans[1] in ("블로그", "카페", "인플루언서") else ("카페" if "cafe.naver.com" in href else "블로그")
                quote_str = next((s for s in spans if "인용" in s), "")
                desc = spans[-1] if len(spans) >= 4 else ""
                if not any(x["url"] == href for x in mates):
                    mates.append({
                        "rank": len(mates) + 1,
                        "name": name,
                        "platform": platform,
                        "quote_count": quote_str,
                        "description": desc,
                        "url": href,
                    })
        return {"topic": topic_title, "mates": mates}

    return {"topic": "", "mates": []}


def main() -> int:
    parser = argparse.ArgumentParser(description="키워드 챌린지 및 네이버 메이트 명단 수집기")
    parser.add_argument("--query", default="제육볶음 레시피", help="네이버 메이트 블록을 조회할 검색어")
    parser.add_argument("--serp-html", default=None, help="로컬 SERP HTML 파일에서 네이버 메이트 추출 (오프라인용)")
    parser.add_argument("--json-out", default=None, help="JSON 저장 경로")
    args = parser.parse_args()

    if args.serp_html and Path(args.serp_html).exists():
        html = Path(args.serp_html).read_text(encoding="utf-8", errors="ignore")
        mate_info = parse_mate_from_serp_html(html)
        challenge_items = []
    else:
        q_enc = urllib.parse.quote(args.query)
        serp_url = f"https://search.naver.com/search.naver?where=nexearch&query={q_enc}"
        serp_html = fetch_url(serp_url)
        mate_info = parse_mate_from_serp_html(serp_html)
        try:
            kw_html = fetch_url("https://in.naver.com/keywords", referer="https://in.naver.com/")
            challenge_items = parse_keyword_challenge_html(kw_html)
        except Exception:
            challenge_items = []

    lines = [
        f"# 네이버 메이트 명단 & 키워드 챌린지 리포트",
        "",
        f"- **수집 시각**: `{datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S KST')}`",
        f"- **조회 검색어**: `{args.query}`",
        "",
        "---",
        "",
        f"## 1. {mate_info['topic'] or '네이버 메이트'} 명단 ({len(mate_info['mates'])}명)",
        "",
    ]
    if mate_info["mates"]:
        lines.append("| 순번 | 플랫폼 | 크리에이터 / 카페명 | 누적 AI 인용수 | 소개 설명 | URL |")
        lines.append("|---:|---|---|---|---|---|")
        for m in mate_info["mates"]:
            lines.append(
                f"| {m['rank']} | {m['platform']} | **{m['name']}** | `{m['quote_count']}` "
                f"| {m['description']} | `{m['url']}` |"
            )
    else:
        lines.append("- 해당 검색어 결과에 네이버 메이트 블록이 노출되지 않았습니다.")

    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append(f"## 2. 인플루언서 키워드 챌린지 ({len(challenge_items)}건)")
    lines.append("")
    if challenge_items:
        lines.append("| 순번 | 챌린지 키워드 | 참여 인원/건수 |")
        lines.append("|---:|---|---:|")
        for idx, c in enumerate(challenge_items, 1):
            lines.append(f"| {idx} | `{c['keyword']}` | {c['participants']:,} |")
    else:
        lines.append("- 키워드 챌린지 항목은 온라인 실행 시(`--serp-html` 미지정 시) `in.naver.com/keywords`에서 실시간 수집됩니다.")

    md = "\n".join(lines) + "\n"
    print(md)

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    safe_q = re.sub(r"[^\w가-힣\-]+", "_", args.query).strip("_")
    date_compact = datetime.date.today().strftime("%Y%m%d")

    out_md_path = DATA_DIR / f"naver_mate_{safe_q}_{date_compact}.md"
    out_md_path.write_text(md, encoding="utf-8")
    print(f"[SAVED MARKDOWN] {out_md_path}")

    payload = {
        "query": args.query,
        "collected_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S KST"),
        "mate": mate_info,
        "keyword_challenge": challenge_items,
    }
    out_json_path = Path(args.json_out) if args.json_out else (DATA_DIR / f"naver_mate_{safe_q}_{date_compact}.json")
    out_json_path.parent.mkdir(parents=True, exist_ok=True)
    out_json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[SAVED JSON] {out_json_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
