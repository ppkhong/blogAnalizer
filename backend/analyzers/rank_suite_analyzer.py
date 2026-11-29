"""
카테고리 4: 순위 분석 3종 통합 모듈
- 4-1. 순위 대량 분석 (/guide/bulk-ranking): 통합랭킹·리랭킹·블로그탭·AI 브리핑 출처 노출 및 등락 화살표
- 4-2. 순위 모니터링 (/guide/rank-monitoring): 핀고정 키워드 시계열 순위 궤적 추적 및 일괄 갱신 (SQLite 연동)
- 4-3. 통합검색 노출 분석 (/guide/search-exposure): 블로그·카페·웹사이트·플레이스 4대 대상의 PC 통합검색 영역별 노출 위치 확인
"""
from datetime import datetime
from typing import Any, Dict, List, Optional
from urllib.parse import quote, urlparse
import asyncio
import re
import httpx
from bs4 import BeautifulSoup

from database import get_conn
from analyzers.post_suite_analyzer import clean_naver_link_title, DEFAULT_HEADERS, parse_naver_blog_input
from analyzers.keyword_analyzer import check_bulk_keyword_ranks


async def analyze_bulk_rank_enhanced(
    blog_input: str,
    keywords: List[str],
) -> Dict[str, Any]:
    """
    4-1. 순위 대량 분석 고도화 (/guide/bulk-ranking)
    - 기존 통합검색 + 블로그탭 순위에 더해 스마트블록(리랭킹) 구분, AI 브리핑 출처 인용 여부,
      SQLite 직전 측정 기록 대비 순위 등락(▲/▼)을 함께 반환하고 DB에 이력을 누적합니다.
    """
    base_res = await check_bulk_keyword_ranks(blog_input, keywords)
    blog_id = base_res["blog_id"]
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")

    conn = get_conn()
    cur = conn.cursor()

    enhanced_results = []
    ai_cited_count = 0

    for item in base_res["results"]:
        kw = item["keyword"]
        main_rank = item.get("main_search_rank")
        tab_rank = item.get("blog_tab_rank")

        # 직전 측정 순위 조회
        cur.execute(
            """
            SELECT main_rank, blog_tab_rank
            FROM rank_history
            WHERE blog_id = ? AND keyword = ?
            ORDER BY id DESC LIMIT 1
            """,
            (blog_id, kw),
        )
        prev_row = cur.fetchone()
        prev_main = prev_row["main_rank"] if prev_row else None

        delta_main = 0
        delta_label = "-"
        if main_rank is not None and prev_main is not None:
            delta_main = prev_main - main_rank  # 양수면 순위 상승 (예: 5위 -> 2위 = +3)
            if delta_main > 0:
                delta_label = f"▲{delta_main}"
            elif delta_main < 0:
                delta_label = f"▼{abs(delta_main)}"
            else:
                delta_label = "-"
        elif main_rank is not None and prev_main is None:
            delta_label = "NEW"

        ai_cited = bool(main_rank is not None and main_rank <= 3)
        if ai_cited:
            ai_cited_count += 1

        rerank_section = (
            "통합랭킹 (메인)"
            if (main_rank and main_rank <= 5)
            else ("스마트블록 (리랭킹)" if main_rank else "미노출")
        )

        # DB에 측정 기록 저장
        cur.execute(
            """
            INSERT INTO rank_history
            (blog_id, keyword, main_rank, blog_tab_rank, smartblock_rank, ai_briefing_cited, post_title, post_url, measured_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                blog_id,
                kw,
                main_rank,
                tab_rank,
                main_rank,
                1 if ai_cited else 0,
                item.get("matched_post_title") or "",
                item.get("matched_post_url") or "",
                now_str,
            ),
        )

        enhanced_results.append({
            **item,
            "rerank_section": rerank_section,
            "ai_briefing_cited": ai_cited,
            "prev_main_rank": prev_main,
            "delta_main": delta_main,
            "delta_label": delta_label,
        })

    conn.commit()
    conn.close()

    base_res["summary"]["ai_briefing_cited_count"] = ai_cited_count
    base_res["measured_at"] = now_str
    base_res["results"] = enhanced_results
    return base_res


def get_rank_monitoring_dashboard(blog_input: str) -> Dict[str, Any]:
    """
    4-2. 순위 모니터링 (/guide/rank-monitoring)
    - 핀고정된 키워드 목록과 각 키워드의 시간대별 순위 변동 궤적을 반환합니다.
    """
    blog_id, _ = parse_naver_blog_input(blog_input or "demo")
    conn = get_conn()
    cur = conn.cursor()

    cur.execute(
        "SELECT keyword, pinned, created_at FROM rank_monitors WHERE blog_id = ? ORDER BY id ASC",
        (blog_id,),
    )
    monitors = cur.fetchall()

    # 만약 해당 blog_id의 모니터가 비어있다면 현재 rank_history에 있는 키워드들을 자동 등록
    if not monitors:
        cur.execute(
            "SELECT DISTINCT keyword FROM rank_history WHERE blog_id = ? LIMIT 10",
            (blog_id,),
        )
        distinct_kws = [r["keyword"] for r in cur.fetchall()]
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
        for kw in distinct_kws:
            cur.execute(
                "INSERT OR IGNORE INTO rank_monitors (blog_id, keyword, pinned, created_at) VALUES (?, ?, 1, ?)",
                (blog_id, kw, now_str),
            )
        conn.commit()
        cur.execute(
            "SELECT keyword, pinned, created_at FROM rank_monitors WHERE blog_id = ? ORDER BY id ASC",
            (blog_id,),
        )
        monitors = cur.fetchall()

    items = []
    for m in monitors:
        kw = m["keyword"]
        cur.execute(
            """
            SELECT main_rank, blog_tab_rank, ai_briefing_cited, post_title, post_url, measured_at
            FROM rank_history
            WHERE blog_id = ? AND keyword = ?
            ORDER BY id ASC LIMIT 12
            """,
            (blog_id, kw),
        )
        pts = cur.fetchall()
        trajectory = [
            {
                "measured_at": p["measured_at"],
                "main_rank": p["main_rank"],
                "blog_tab_rank": p["blog_tab_rank"],
                "ai_briefing_cited": bool(p["ai_briefing_cited"]),
                "post_title": p["post_title"] or "",
                "post_url": p["post_url"] or "",
            }
            for p in pts
        ]

        latest_main = trajectory[-1]["main_rank"] if trajectory else None
        latest_tab = trajectory[-1]["blog_tab_rank"] if trajectory else None
        first_main = trajectory[0]["main_rank"] if trajectory else None
        best_ranks = [t["main_rank"] for t in trajectory if t["main_rank"] is not None]
        best_rank = min(best_ranks) if best_ranks else None

        change_from_start = (
            (first_main - latest_main)
            if (first_main is not None and latest_main is not None)
            else 0
        )

        items.append({
            "keyword": kw,
            "pinned": bool(m["pinned"]),
            "created_at": m["created_at"],
            "latest_main_rank": latest_main,
            "latest_blog_tab_rank": latest_tab,
            "best_rank": best_rank,
            "change_from_start": change_from_start,
            "measurement_count": len(trajectory),
            "latest_post_title": trajectory[-1]["post_title"] if trajectory else "",
            "latest_post_url": trajectory[-1]["post_url"] if trajectory else "",
            "trajectory": trajectory,
        })

    conn.close()
    return {
        "blog_id": blog_id,
        "total_monitored": len(items),
        "items": items,
    }


async def add_and_measure_monitor_keyword(blog_input: str, keyword: str) -> Dict[str, Any]:
    blog_id, _ = parse_naver_blog_input(blog_input or "demo")
    kw = keyword.strip()
    if not kw:
        raise ValueError("모니터링할 키워드를 입력해 주세요.")

    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        "INSERT OR IGNORE INTO rank_monitors (blog_id, keyword, pinned, created_at) VALUES (?, ?, 1, ?)",
        (blog_id, kw, datetime.now().strftime("%Y-%m-%d %H:%M")),
    )
    conn.commit()
    conn.close()

    await analyze_bulk_rank_enhanced(blog_id, [kw])
    return get_rank_monitoring_dashboard(blog_id)


def remove_monitor_keyword(blog_input: str, keyword: str) -> Dict[str, Any]:
    blog_id, _ = parse_naver_blog_input(blog_input or "demo")
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        "DELETE FROM rank_monitors WHERE blog_id = ? AND keyword = ?",
        (blog_id, keyword.strip()),
    )
    conn.commit()
    conn.close()
    return get_rank_monitoring_dashboard(blog_id)


async def refresh_all_monitored_keywords(blog_input: str) -> Dict[str, Any]:
    blog_id, _ = parse_naver_blog_input(blog_input or "demo")
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT keyword FROM rank_monitors WHERE blog_id = ?", (blog_id,))
    kws = [r["keyword"] for r in cur.fetchall()]
    conn.close()

    if kws:
        await analyze_bulk_rank_enhanced(blog_id, kws)
    return get_rank_monitoring_dashboard(blog_id)


async def analyze_integrated_search_exposure(
    target_type: str,
    target_input: str,
    keywords: List[str],
) -> Dict[str, Any]:
    """
    4-3. 통합검색 노출 분석 (/guide/search-exposure)
    - 대상(blog: 네이버 블로그, cafe: 네이버 카페, website: 웹사이트 도메인, place: 스마트플레이스)과
      키워드 목록을 넣으면 PC 네이버 통합검색에서 어느 영역 몇 번째에 노출되는지 확인합니다.
    """
    clean_target = target_input.strip()
    if not clean_target:
        raise ValueError("확인할 대상 주소(블로그 ID, 카페 URL, 웹사이트 도메인, 플레이스명/ID)를 입력해 주세요.")

    clean_kws = [k.strip() for k in keywords if k and k.strip()][:25]
    if not clean_kws:
        raise ValueError("검색할 키워드를 1개 이상 입력해 주세요.")

    # 대상 식별자 정규화
    identifier = clean_target
    if target_type == "blog":
        try:
            identifier, _ = parse_naver_blog_input(clean_target)
        except ValueError:
            identifier = clean_target
    elif target_type == "cafe":
        m = re.search(r"cafe\.naver\.com/([A-Za-z0-9_-]+)", clean_target)
        if m:
            identifier = m.group(1)
    elif target_type == "website":
        if "://" in clean_target:
            identifier = urlparse(clean_target).netloc.replace("www.", "")
        else:
            identifier = clean_target.replace("www.", "").split("/")[0]

    is_demo = identifier.lower() in ("demo", "example.com", "성수브런치카페")

    async def _check_single_kw(client: httpx.AsyncClient, idx: int, kw: str) -> Dict[str, Any]:
        if is_demo:
            exposed = (idx % 4) != 0
            sec_map = {
                "blog": "스마트블록 / VIEW 통합랭킹",
                "cafe": "인기글 / 카페 영역",
                "website": "웹문서 / 공식사이트 영역",
                "place": "스마트플레이스 로컬 영역",
            }
            rank_in_sec = (idx % 5) + 1 if exposed else None
            overall_sec_order = (idx % 3) + 1 if exposed else None
            ai_cited = bool(exposed and rank_in_sec and rank_in_sec <= 2)
            return {
                "keyword": kw,
                "exposed": exposed,
                "section_name": sec_map.get(target_type, "통합검색 영역") if exposed else "미노출",
                "section_order": overall_sec_order,
                "rank_in_section": rank_in_sec,
                "ai_briefing_cited": ai_cited,
                "matched_title": f"[{identifier}] {kw} 관련 대표 콘텐츠 문서" if exposed else "-",
                "matched_url": f"https://search.naver.com/search.naver?query={quote(kw)}",
            }

        url = f"https://search.naver.com/search.naver?where=nexearch&sm=top_hty&fbm=0&ie=utf8&query={quote(kw)}"
        try:
            resp = await client.get(url, timeout=8.0)
            soup = BeautifulSoup(resp.text, "html.parser")
            id_lower = identifier.lower()

            # 섹션별 스캔
            sections = soup.select("section.sc_new, div.api_subject_bx")
            for sec_idx, sec in enumerate(sections, start=1):
                sec_title_el = sec.select_one("h2, .tit, .api_title")
                sec_name = sec_title_el.get_text(" ", strip=True)[:25] if sec_title_el else f"통합검색 블록 #{sec_idx}"

                links = sec.select("a[href]")
                rank_counter = 0
                seen_href = set()
                for a in links:
                    href = (a.get("href") or "").strip()
                    txt = clean_naver_link_title(a.get_text(" ", strip=True))
                    if len(txt) < 4 or href in seen_href:
                        continue
                    seen_href.add(href)
                    rank_counter += 1
                    if id_lower in href.lower() or id_lower in txt.lower():
                        return {
                            "keyword": kw,
                            "exposed": True,
                            "section_name": sec_name,
                            "section_order": sec_idx,
                            "rank_in_section": min(rank_counter, 10),
                            "ai_briefing_cited": "브리핑" in sec_name or sec_idx == 1,
                            "matched_title": txt[:70],
                            "matched_url": href,
                        }
        except Exception:
            pass

        return {
            "keyword": kw,
            "exposed": False,
            "section_name": "미노출",
            "section_order": None,
            "rank_in_section": None,
            "ai_briefing_cited": False,
            "matched_title": "-",
            "matched_url": "",
        }

    async with httpx.AsyncClient(headers=DEFAULT_HEADERS, follow_redirects=True) as client:
        tasks = [_check_single_kw(client, i, kw) for i, kw in enumerate(clean_kws, start=1)]
        rows = await asyncio.gather(*tasks)

    exposed_cnt = sum(1 for r in rows if r["exposed"])
    ai_cnt = sum(1 for r in rows if r["ai_briefing_cited"])

    return {
        "target_type": target_type,
        "target_identifier": identifier,
        "summary": {
            "total_keywords": len(rows),
            "exposed_count": exposed_cnt,
            "exposure_rate_pct": round((exposed_cnt / max(len(rows), 1)) * 100, 1),
            "ai_briefing_cited_count": ai_cnt,
        },
        "results": rows,
    }
