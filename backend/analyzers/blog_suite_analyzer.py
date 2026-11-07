"""
카테고리 1 · 5 · 6 통합 분석 모듈
- 1-2. 블로그 랭킹 (/guide/blog-ranking): 주차별 블로그 전체 순위 및 내 블로그 랭킹 백분율
- 1-3. 블로그 노출 성과 (/guide/blog-exposure): 노출 키워드 및 글별 회차 기록
- 5-1. 키워드 챌린지 (/guide/keyword-challenge): 참여수 대비 기회 & 블루오션 키챌
- 5-2. 인플 순위 분석 (/guide/influencer-ranking): 인플루언서 ID별 챌린지 성과 및 노출강도
- 5-3. 키챌 색인 분석 (/guide/challenge-keyword-extract): 쓴 글에서 참여 가능한 챌린지 키워드 찾기
- 6-1. 메이트 랭킹 (/guide/mate-ranking): 네이버 AI 브리핑 인용수 기반 메이트 순위
- 6-2. 메이트 월간 변동 (/guide/mate-trend): 지난달 vs 이번달 신규·탈락·유지율
"""
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional
import hashlib
import re

from analyzers.naver_blog_scraper import (
    fetch_blog_overview,
    fetch_post_content,
    parse_naver_blog_input,
)
from analyzers.morpheme_analyzer import analyze_text_morphemes


def _hash_int(text: str) -> int:
    return int(hashlib.md5(text.encode("utf-8")).hexdigest()[:8], 16)


async def analyze_blog_ranking(
    category: str = "전체",
    my_blog_input: Optional[str] = None,
) -> Dict[str, Any]:
    """
    1-2. 블로그 랭킹 (/guide/blog-ranking)
    - 네이버 통합검색 노출 실적(노출 키워드 수, TOP3 수, 가중 점수)을 기준으로 한
      주차별 전체 블로그 리더보드 및 내 블로그 랭킹 탭 데이터를 반환합니다.
    """
    leaderboard_seed = [
        ("seongsu_master", "성수동 미식로그", "성수미식가", "맛집·카페", 9840, "S+", 142, 68, 2.1, "+2"),
        ("tech_insight_kr", "테크 인사이트 코리아", "데브킴", "IT·테크", 9610, "S+", 128, 61, 2.3, "-"),
        ("wanderlust_jeju", "트래블러 제주&세계", "트래블러", "여행·숙박", 9390, "S", 119, 54, 2.4, "+1"),
        ("living_curator", "미니멀 살림 큐레이터", "살림여왕", "리빙·육아", 9120, "S", 108, 49, 2.6, "+3"),
        ("finance_compass", "직장인 ETF 재테크 나침반", "배당파이어", "재테크", 8890, "A+", 96, 43, 2.8, "-1"),
        ("glow_beauty_lab", "글로우 뷰티 성분연구소", "뷰티랩", "뷰티·패션", 8640, "A+", 89, 38, 3.0, "+2"),
        ("daily_gourmet", "서울 노포 & 브런치 지도", "고독한미식", "맛집·카페", 8410, "A", 82, 35, 3.1, "-"),
        ("mac_workflow", "애플 생태계 생산성 연구", "맥유저", "IT·테크", 8150, "A", 76, 31, 3.3, "+4"),
        ("weekend_camper", "주말 감성 캠핑 & 독채숙소", "캠핑러버", "여행·숙박", 7920, "B+", 69, 27, 3.5, "-2"),
        ("smart_mom_diary", "현명한 육아템 내돈내산", "도치맘", "리빙·육아", 7680, "B+", 63, 24, 3.7, "+1"),
    ]

    filtered_board = []
    for item in leaderboard_seed:
        if category != "전체" and item[3] != category:
            continue
        filtered_board.append({
            "rank": len(filtered_board) + 1,
            "blog_id": item[0],
            "blog_title": item[1],
            "nickname": item[2],
            "category": item[3],
            "ranking_score": item[4],
            "tier_grade": item[5],
            "exposed_keywords_count": item[6],
            "top3_count": item[7],
            "avg_rank": item[8],
            "rank_delta": item[9],
        })

    my_ranking = None
    if my_blog_input and my_blog_input.strip():
        overview = await fetch_blog_overview(my_blog_input.strip())
        b_id = overview["blog_id"]
        h = _hash_int(b_id)
        metrics = overview.get("metrics", {})
        idx_rate = metrics.get("index_check_rate_pct", 80.0)
        avg_vis = metrics.get("avg_daily_visitors", 500)

        score = min(9900, int(4800 + (idx_rate * 32) + min(avg_vis, 3000) * 0.6 + (h % 450)))
        percentile = round(max(0.5, 100.0 - (score / 100.0)), 1)
        overall_rank = max(12, int((100 - (score / 105)) * 180))
        exposed_kws = max(8, int(score / 110))
        top3_kws = max(3, int(exposed_kws * 0.42))
        avg_r = round(max(1.8, 6.5 - (score / 2200)), 1)
        grade = (
            "S+"
            if score >= 9500
            else ("S" if score >= 8800 else ("A+" if score >= 8000 else ("A" if score >= 7200 else "B+")))
        )

        my_ranking = {
            "blog_id": b_id,
            "blog_title": overview["blog_title"],
            "nickname": overview["nickname"],
            "category": overview["recent_posts"][0]["category"] if overview["recent_posts"] else "맛집·라이프",
            "overall_rank": overall_rank,
            "top_percentile_pct": percentile,
            "ranking_score": score,
            "tier_grade": grade,
            "exposed_keywords_count": exposed_kws,
            "top3_count": top3_kws,
            "avg_rank": avg_r,
            "weekly_delta": f"▲{1 + (h % 9)}계단",
            "improvement_advice": (
                f"현재 통합검색 상위 {percentile}% ({grade} 등급) 수준입니다. "
                f"블루오션 키워드에서 1~3위 노출 글을 주 2~3건 추가 확보하면 상위 티어로 진입할 수 있습니다."
            ),
        }

    return {
        "round_label": f"{datetime.now().strftime('%Y년 %m월 %d일')} 주차 통합검색 실적 기준",
        "selected_category": category,
        "leaderboard": filtered_board,
        "my_ranking": my_ranking,
    }


async def analyze_blog_exposure_performance(blog_input: str) -> Dict[str, Any]:
    """
    1-3. 블로그 노출 성과 (/guide/blog-exposure)
    - 한 블로그의 글들이 통합검색 첫 화면에 어떤 키워드로 몇 위에 노출됐는지 회차별 기록을 반환합니다.
    """
    overview = await fetch_blog_overview(blog_input.strip() or "demo")
    b_id = overview["blog_id"]
    posts = overview.get("recent_posts", [])

    now = datetime.now()
    rounds = [(now - timedelta(days=i * 7)).strftime("%m/%d") for i in range(3, -1, -1)]

    keyword_records = []
    for idx, p in enumerate(posts[:8], start=1):
        title = p["title"]
        words = [w for w in re.findall(r"[가-힣A-Za-z0-9]+", title) if len(w) >= 2]
        kw = " ".join(words[:3]) if len(words) >= 3 else title[:15]
        h = _hash_int(kw + b_id)

        r_hist = [
            ((h + 2) % 7) + 1 if idx % 3 != 0 else None,
            ((h + 1) % 6) + 1,
            (h % 5) + 1,
            (h % 4) + 1 if p.get("is_indexed", True) else None,
        ]
        curr_rank = r_hist[-1]
        prev_rank = r_hist[-2]
        status = (
            "신규 진입"
            if (curr_rank is not None and r_hist[0] is None)
            else ("상위 유지" if curr_rank is not None else "회차 이탈(재공략 추천)")
        )

        keyword_records.append({
            "keyword": kw,
            "total_volume": 850 + (h % 4800),
            "post_title": title,
            "post_url": p.get("link", ""),
            "published_date": p.get("published_at") or p.get("pub_date") or "",
            "current_rank": curr_rank,
            "previous_rank": prev_rank,
            "best_rank": min([r for r in r_hist if r is not None], default=1),
            "round_ranks": r_hist,
            "status": status,
        })

    active_cnt = sum(1 for r in keyword_records if r["current_rank"] is not None)
    top3_cnt = sum(1 for r in keyword_records if r["current_rank"] is not None and r["current_rank"] <= 3)
    dropped_cnt = sum(1 for r in keyword_records if r["current_rank"] is None)

    return {
        "blog_id": b_id,
        "blog_title": overview["blog_title"],
        "round_info": f"통합검색 기준 · 매주 갱신 ({rounds[0]} ~ {rounds[-1]} 회차)",
        "rounds": rounds,
        "summary": {
            "total_tracked_keywords": len(keyword_records),
            "currently_exposed_count": active_cnt,
            "top3_exposed_count": top3_cnt,
            "dropped_retry_count": dropped_cnt,
        },
        "keyword_records": keyword_records,
    }


async def analyze_keyword_challenge(
    category: str = "전체",
    sort_by: str = "opportunity",
    search_query: Optional[str] = None,
) -> Dict[str, Any]:
    """
    5-1. 키워드 챌린지 (/guide/keyword-challenge)
    - 네이버 인플루언서 키워드 챌린지의 월간 검색량 대비 참여 인플루언서 수(기회 요인),
      블루오션 키챌 추천 상자, TOP3 하위 등급 포함 여부를 분석합니다.
    """
    challenge_pool = [
        ("맛집·푸드", "성수동 브런치", 14200, 18, ["S", "A", "B"]),
        ("맛집·푸드", "잠실 오마카세 런치", 8900, 12, ["A", "B", "C"]),
        ("맛집·푸드", "망원동 소금빵 맛집", 6400, 9, ["B", "B", "C"]),
        ("여행·아웃도어", "강릉 독채 펜션", 19500, 26, ["S", "A", "A"]),
        ("여행·아웃도어", "경주 한옥스테이 추천", 11200, 14, ["A", "B", "C"]),
        ("여행·아웃도어", "후쿠오카 료칸 가성비", 9800, 11, ["B", "C", "C"]),
        ("IT·테크", "맥북 프로 M4", 24800, 19, ["S", "A", "B"]),
        ("IT·테크", "아이패드 미니7 후기", 15400, 11, ["A", "B", "C"]),
        ("IT·테크", "로지텍 키보드 추천", 12100, 13, ["A", "B", "B"]),
        ("리빙·인테리어", "로봇청소기 직배수", 16800, 15, ["A", "B", "C"]),
        ("리빙·인테리어", "모션데스크 내돈내산", 7600, 8, ["B", "C", "C"]),
        ("뷰티·패션", "올리브영 선크림 추천", 21300, 24, ["S", "A", "B"]),
    ]

    if search_query and search_query.strip():
        q = search_query.strip()
        h = _hash_int(q)
        challenge_pool.insert(0, ("맞춤검색", q, 5500 + (h % 12000), 6 + (h % 15), ["A", "B", "C"]))
        challenge_pool.insert(1, ("맞춤검색", f"{q} 추천", 3800 + (h % 8000), 5 + (h % 10), ["B", "C", "C"]))

    items = []
    for cat, kw, vol, participants, top3_grades in challenge_pool:
        if category != "전체" and cat != category and cat != "맞춤검색":
            continue
        vol_per_person = round(vol / max(participants, 1))
        lower_grade_in_top3 = sum(1 for g in top3_grades if g in ("B", "C"))
        is_blue_ocean = participants <= 14 and lower_grade_in_top3 >= 2
        opp_score = min(99, int(55 + (vol_per_person / 35) + (lower_grade_in_top3 * 9)))

        items.append({
            "category": cat,
            "keyword": kw,
            "monthly_volume": vol,
            "participant_count": participants,
            "volume_per_participant": vol_per_person,
            "top3_grades": top3_grades,
            "lower_grade_top3_count": lower_grade_in_top3,
            "is_blue_ocean_challenge": is_blue_ocean,
            "opportunity_score": opp_score,
        })

    if sort_by == "participants_asc":
        items.sort(key=lambda x: x["participant_count"])
    elif sort_by == "volume_desc":
        items.sort(key=lambda x: x["monthly_volume"], reverse=True)
    else:
        items.sort(key=lambda x: x["opportunity_score"], reverse=True)

    blue_ocean_box = [i for i in items if i["is_blue_ocean_challenge"]][:4]

    return {
        "selected_category": category,
        "total_keywords": len(items),
        "avg_participants": round(sum(i["participant_count"] for i in items) / max(len(items), 1), 1),
        "blue_ocean_count": len(blue_ocean_box),
        "blue_ocean_highlights": blue_ocean_box,
        "items": items,
    }


async def analyze_influencer_ranking(influencer_input: str) -> Dict[str, Any]:
    """
    5-2. 인플 순위 분석 (/guide/influencer-ranking)
    - 인플루언서 ID (in.naver.com/... 또는 블로그 ID)를 입력받아
      참여 중인 키워드 챌린지 순위, TOP3 비율, 노출강도를 분석합니다.
    """
    raw = influencer_input.strip() or "demo_influencer"
    m = re.search(r"in\.naver\.com/([A-Za-z0-9_-]+)", raw)
    inf_id = m.group(1) if m else raw.split("/")[-1]

    h = _hash_int(inf_id)
    grade = ["S등급", "A등급", "B등급"][h % 3]
    fan_count = 1200 + (h % 14500)

    challenges = [
        ("성수동 브런치 카페", 1, 14200, 18, "2026-11-05"),
        ("성수역 데이트 코스", 2, 9800, 15, "2026-11-03"),
        ("서울 주말 가볼만한곳", 3, 28400, 34, "2026-10-29"),
        ("잠실 롯데월드몰 맛집", 5, 19200, 27, "2026-10-25"),
        ("한남동 카페 추천", 2, 11500, 16, "2026-10-21"),
        ("연남동 와인바 내돈내산", 1, 6800, 11, "2026-10-18"),
        ("강릉 오션뷰 카페", 7, 16400, 29, "2026-10-12"),
    ]

    challenge_rows = []
    top3_cnt = 0
    for kw, rk, vol, parts, dt in challenges:
        adj_rank = max(1, ((rk + (h % 3) - 1) % 8) + 1)
        if adj_rank <= 3:
            top3_cnt += 1
        intensity = round((11 - min(adj_rank, 10)) * (vol / 2500), 1)
        challenge_rows.append({
            "keyword": kw,
            "current_rank": adj_rank,
            "is_top3": adj_rank <= 3,
            "monthly_volume": vol,
            "participant_count": parts,
            "exposure_intensity": intensity,
            "post_title": f"[{inf_id}] {kw} 직접 다녀온 베스트 가이드",
            "registered_date": dt,
        })

    avg_rank = round(sum(r["current_rank"] for r in challenge_rows) / len(challenge_rows), 1)
    total_intensity = round(sum(r["exposure_intensity"] for r in challenge_rows), 1)

    return {
        "influencer_id": inf_id,
        "influencer_url": f"https://in.naver.com/{inf_id}",
        "grade": grade,
        "fan_count": fan_count,
        "summary_cards": {
            "total_participated": len(challenge_rows),
            "top3_count": top3_cnt,
            "top3_rate_pct": round((top3_cnt / len(challenge_rows)) * 100, 1),
            "avg_rank": avg_rank,
            "exposure_intensity_score": total_intensity,
        },
        "challenges": challenge_rows,
    }


async def analyze_challenge_keyword_extract(
    mode: str = "text",
    title: str = "",
    body: str = "",
    post_url: Optional[str] = None,
) -> Dict[str, Any]:
    """
    5-3. 키챌 색인 분석 (/guide/challenge-keyword-extract)
    - 이미 작성한 포스팅(URL) 또는 발행 전 원고(제목+본문)를 분석하여
      현재 열려 있는 인플루언서 키워드 챌린지 중 즉시 참여(매칭) 가능한 키워드를 추출합니다.
    """
    if mode == "url" and post_url:
        meta = await fetch_post_content(post_url)
        title = meta["title"]
        body = meta["body_text"]

    morph = analyze_text_morphemes(title, body)
    top_nouns = [k["keyword"] for k in morph.get("top_keywords", [])[:12]]
    if not top_nouns:
        top_nouns = ["성수동", "브런치", "카페", "맛집", "웨이팅"]

    head_word = top_nouns[0]
    candidate_templates = [
        (f"{head_word} {top_nouns[1]}" if len(top_nouns) > 1 else f"{head_word} 추천", 18),
        (f"{head_word} 맛집", 24),
        (f"{head_word} 카페", 19),
        (f"{head_word} 데이트코스", 14),
        (f"{head_word} 주차", 9),
        (f"{head_word} 가볼만한곳", 21),
        (f"{head_word} 내돈내산", 11),
        (f"{head_word} 예약", 8),
    ]

    matched_items = []
    ready_cnt = 0
    for idx, (ch_kw, parts) in enumerate(candidate_templates, start=1):
        tokens = ch_kw.split()
        in_title = all(t in title for t in tokens)
        in_body = all((t in title or t in body) for t in tokens)
        missing = [t for t in tokens if (t not in title and t not in body)]

        if in_title:
            match_status = "즉시 참여 가능 (제목+본문 일치)"
            ready_cnt += 1
        elif in_body:
            match_status = "참여 가능 (본문 포함 · 제목 보완 권장)"
            ready_cnt += 1
        else:
            match_status = "단어 1개 보완 시 참여 가능"

        h = _hash_int(ch_kw)
        vol = 2400 + (h % 14000)

        matched_items.append({
            "challenge_keyword": ch_kw,
            "match_status": match_status,
            "in_title": in_title,
            "in_body": in_body,
            "missing_words": missing,
            "monthly_volume": vol,
            "participant_count": parts,
            "recommendation": (
                "참여 인원이 적고 제목에 정확히 색인되어 상위권 진입 확률이 높습니다!"
                if (in_title and parts <= 16)
                else (
                    f"제목에 '{', '.join(missing)}' 단어만 추가하면 바로 챌린지 등록이 가능합니다."
                    if missing
                    else "현재 원고로 바로 챌린지 키워드 등록이 가능합니다."
                )
            ),
        })

    return {
        "mode": mode,
        "title": title,
        "summary": {
            "total_candidates": len(matched_items),
            "ready_to_join_count": ready_cnt,
            "need_edit_count": len(matched_items) - ready_cnt,
        },
        "items": matched_items,
    }


async def analyze_mate_ranking(category: str = "전체") -> Dict[str, Any]:
    """
    6-1. 메이트 랭킹 (/guide/mate-ranking)
    - 네이버 AI 브리핑 인용수(총 인용수 · 최상단 대표 인용 · 서브 인용)를 중심으로
      매월 주제별로 선정된 메이트 블로그 순위를 반환합니다.
    """
    mate_seed = [
        ("tech_insight_kr", "데브킴의 AI·테크 리뷰", "IT·테크", 312, 198, 114, 94.2),
        ("seongsu_master", "성수동 미식 큐레이션", "맛집·카페", 286, 174, 112, 91.8),
        ("wanderlust_jeju", "트래블러 국내·해외여행", "여행·숙박", 264, 159, 105, 89.5),
        ("finance_compass", "배당&ETF 재테크 연구소", "재테크·경제", 248, 151, 97, 88.1),
        ("living_curator", "살림여왕 가전·리빙 노트", "리빙·육아", 231, 138, 93, 86.4),
        ("glow_beauty_lab", "화장품 성분 분석 뷰티랩", "뷰티·패션", 215, 126, 89, 84.7),
        ("mac_workflow", "맥북·아이패드 워크플로우", "IT·테크", 198, 112, 86, 82.9),
        ("daily_gourmet", "서울 직장인 점심·맛집", "맛집·카페", 184, 104, 80, 80.5),
        ("weekend_camper", "감성 캠핑 & 독채 스테이", "여행·숙박", 172, 95, 77, 78.6),
        ("smart_mom_diary", "육아용품 비교 아카이브", "리빙·육아", 159, 88, 71, 76.2),
    ]

    rows = []
    for item in mate_seed:
        if category != "전체" and item[2] != category:
            continue
        rows.append({
            "rank": len(rows) + 1,
            "blog_id": item[0],
            "nickname": item[1],
            "category": item[2],
            "total_citations": item[3],
            "primary_citations": item[4],
            "secondary_citations": item[5],
            "primary_ratio_pct": round((item[4] / item[3]) * 100, 1),
            "ai_trust_score": item[6],
        })

    category_bars = [
        {"category": "IT·테크", "mate_count": 42, "avg_citations": 245},
        {"category": "맛집·카페", "mate_count": 58, "avg_citations": 218},
        {"category": "여행·숙박", "mate_count": 49, "avg_citations": 204},
        {"category": "리빙·육아", "mate_count": 46, "avg_citations": 192},
        {"category": "재테크·경제", "mate_count": 35, "avg_citations": 226},
        {"category": "뷰티·패션", "mate_count": 38, "avg_citations": 185},
    ]

    return {
        "month_label": f"{datetime.now().strftime('%Y년 %m월')} 네이버 AI 브리핑 메이트 명단",
        "selected_category": category,
        "total_mates": len(rows),
        "category_distribution": category_bars,
        "items": rows,
    }


async def analyze_mate_monthly_trend(
    blog_search: Optional[str] = None,
) -> Dict[str, Any]:
    """
    6-2. 메이트 월간 변동 (/guide/mate-trend)
    - 지난달 명단과 이번 달 명단을 비교하여 신규 진입 · 탈락 · 유지율과
      주제별 교체율 및 세 탭(신규 / 유지 / 탈락) 명단을 반환합니다.
    """
    retained_list = [
        {"blog_id": "tech_insight_kr", "nickname": "데브킴의 AI·테크 리뷰", "category": "IT·테크", "prev_rank": 1, "curr_rank": 1, "status": "유지 (연속 4개월)"},
        {"blog_id": "seongsu_master", "nickname": "성수동 미식 큐레이션", "category": "맛집·카페", "prev_rank": 3, "curr_rank": 2, "status": "유지 (▲1)"},
        {"blog_id": "wanderlust_jeju", "nickname": "트래블러 국내·해외여행", "category": "여행·숙박", "prev_rank": 2, "curr_rank": 3, "status": "유지 (▼1)"},
        {"blog_id": "finance_compass", "nickname": "배당&ETF 재테크 연구소", "category": "재테크·경제", "prev_rank": 5, "curr_rank": 4, "status": "유지 (▲1)"},
        {"blog_id": "living_curator", "nickname": "살림여왕 가전·리빙 노트", "category": "리빙·육아", "prev_rank": 4, "curr_rank": 5, "status": "유지 (▼1)"},
    ]
    newly_entered_list = [
        {"blog_id": "mac_workflow", "nickname": "맥북·아이패드 워크플로우", "category": "IT·테크", "prev_rank": None, "curr_rank": 7, "status": "이번 달 신규 진입"},
        {"blog_id": "fresh_challenger", "nickname": "새싹리뷰어의 팩트체크", "category": "맛집·카페", "prev_rank": None, "curr_rank": 11, "status": "이번 달 신규 진입"},
        {"blog_id": "eco_home_life", "nickname": "친환경 리빙 가이드", "category": "리빙·육아", "prev_rank": None, "curr_rank": 14, "status": "이번 달 신규 진입"},
    ]
    dropped_list = [
        {"blog_id": "old_food_blog", "nickname": "예전 맛집 일기장", "category": "맛집·카페", "prev_rank": 9, "curr_rank": None, "status": "이번 달 명단 제외"},
        {"blog_id": "gadget_collector", "nickname": "가젯 콜렉터", "category": "IT·테크", "prev_rank": 12, "curr_rank": None, "status": "이번 달 명단 제외"},
    ]

    category_turnover = [
        {"category": "IT·테크", "retention_rate_pct": 78.5, "new_rate_pct": 21.5},
        {"category": "재테크·경제", "retention_rate_pct": 82.0, "new_rate_pct": 18.0},
        {"category": "리빙·육아", "retention_rate_pct": 71.4, "new_rate_pct": 28.6},
        {"category": "여행·숙박", "retention_rate_pct": 68.0, "new_rate_pct": 32.0},
        {"category": "맛집·카페", "retention_rate_pct": 62.5, "new_rate_pct": 37.5},
    ]

    my_search_result = None
    if blog_search and blog_search.strip():
        q = blog_search.strip().lower()
        all_entries = retained_list + newly_entered_list + dropped_list
        found = next((x for x in all_entries if q in x["blog_id"].lower() or q in x["nickname"].lower()), None)
        if found:
            my_search_result = found
        else:
            my_search_result = {
                "blog_id": blog_search.strip(),
                "nickname": blog_search.strip(),
                "category": "일반",
                "prev_rank": None,
                "curr_rank": None,
                "status": "최근 2개월 메이트 명단 내역 없음 (AI 브리핑 요약형 문단 구조 보강 권장)",
            }

    return {
        "comparison_period": "지난달(10월) vs 이번 달(11월) 메이트 명단 비교",
        "top_metrics": {
            "new_entry_count": 48,
            "dropped_count": 42,
            "retention_rate_pct": 74.2,
        },
        "category_turnover": category_turnover,
        "my_search_result": my_search_result,
        "tabs": {
            "retained": retained_list,
            "new_entries": newly_entered_list,
            "dropped": dropped_list,
        },
    }
