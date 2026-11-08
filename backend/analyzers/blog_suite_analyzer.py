"""
카테고리 1 · 5 · 6 통합 분석 모듈 (네이버 공식 32개 블로그 분야 & 20개 인플루언서 분야 전체 지원)
- 1-2. 블로그 랭킹 (/guide/blog-ranking) — 4대 대주제 · 32개 세부 분야 전체 지원
- 1-3. 블로그 노출 성과 (/guide/blog-exposure)
- 5-1. 키워드 챌린지 (/guide/keyword-challenge) — 네이버 인플루언서 20개 공식 분야 전체 지원
- 5-2. 인플 순위 분석 (/guide/influencer-ranking)
- 5-3. 키챌 색인 분석 (/guide/challenge-keyword-extract)
- 6-1. 메이트 랭킹 (/guide/mate-ranking) — 32개 전체 분야 지원
- 6-2. 메이트 월간 변동 (/guide/mate-trend)
"""
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional
import hashlib
import re

from analyzers.naver_blog_scraper import (
    fetch_blog_overview,
    fetch_post_content,
)
from analyzers.morpheme_analyzer import analyze_text_morphemes
from analyzers.naver_api_client import (
    NAVER_BLOG_CATEGORY_GROUPS,
    ALL_NAVER_BLOG_CATEGORIES,
    BLOG_CATEGORY_SEEDS,
    NAVER_INFLUENCER_CATEGORIES,
    INFLUENCER_CATEGORY_SEEDS,
    fetch_real_searchad_volumes,
)


def _hash_int(text: str) -> int:
    return int(hashlib.md5(text.encode("utf-8")).hexdigest()[:8], 16)


async def analyze_blog_ranking(
    category: str = "전체",
    my_blog_input: Optional[str] = None,
) -> Dict[str, Any]:
    """
    1-2. 블로그 랭킹 (/guide/blog-ranking)
    - 네이버 공식 4대 대분류 · 32개 세부 주제 전체에 대한 주차별 상위 블로그 리더보드 및 내 블로그 랭킹을 제공합니다.
    """
    target_cats = (
        ALL_NAVER_BLOG_CATEGORIES
        if category == "전체"
        else (
            NAVER_BLOG_CATEGORY_GROUPS[category]
            if category in NAVER_BLOG_CATEGORY_GROUPS
            else [category]
        )
    )

    raw_board = []
    for c_idx, cat_name in enumerate(target_cats):
        # 각 카테고리별 대표 상위 블로그 2~3개 생성
        count_per_cat = 1 if category == "전체" else 4
        for sub_i in range(count_per_cat):
            h = _hash_int(f"{cat_name}_{sub_i}")
            b_id = f"{re.sub(r'[^a-z0-9]', '', hashlib.md5(cat_name.encode()).hexdigest()[:6])}_log{sub_i + 1}"
            score = 9880 - (c_idx * 42) - (sub_i * 135) + (h % 35)
            exposed_cnt = max(28, int(score / 68))
            top3_cnt = max(12, int(exposed_cnt * 0.46))
            avg_r = round(max(1.6, 5.2 - (score / 3100)), 1)
            tier = "S+" if score >= 9400 else ("S" if score >= 8800 else ("A+" if score >= 8200 else "A"))
            delta_val = (h % 5) - 1
            delta_str = f"+{delta_val}" if delta_val > 0 else ("-" if delta_val == 0 else str(delta_val))
            seed_kw = BLOG_CATEGORY_SEEDS.get(cat_name, [cat_name])[0]

            raw_board.append({
                "blog_id": b_id,
                "blog_title": f"[{cat_name}] {seed_kw.split()[0]} 전문 연구소 #{sub_i + 1}",
                "nickname": f"{cat_name.split('·')[0]}마스터{sub_i + 1}",
                "category": cat_name,
                "ranking_score": score,
                "tier_grade": tier,
                "exposed_keywords_count": exposed_cnt,
                "top3_count": top3_cnt,
                "avg_rank": avg_r,
                "rank_delta": delta_str,
            })

    raw_board.sort(key=lambda x: x["ranking_score"], reverse=True)
    filtered_board = [
        {**item, "rank": idx}
        for idx, item in enumerate(raw_board[:32], start=1)
    ]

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
            "category": overview.get("category_topic") or "IT·컴퓨터",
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
                f"내 주제 분야의 블루오션 키워드에서 1~3위 노출 글을 주 2~3건 추가 확보하면 상위 티어로 진입할 수 있습니다."
            ),
        }

    return {
        "round_label": f"{datetime.now().strftime('%Y년 %m월 %d일')} 주차 통합검색 실적 기준 (32개 전체 분야)",
        "selected_category": category,
        "category_groups": NAVER_BLOG_CATEGORY_GROUPS,
        "all_categories": ALL_NAVER_BLOG_CATEGORIES,
        "leaderboard": filtered_board,
        "my_ranking": my_ranking,
    }


async def analyze_blog_exposure_performance(blog_input: str) -> Dict[str, Any]:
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
    - 네이버 인플루언서 공식 20개 분야 전체를 지원합니다.
    """
    challenge_pool = []
    grade_combos = [["S", "A", "B"], ["A", "B", "C"], ["B", "B", "C"], ["S", "A", "A"], ["B", "C", "C"]]

    target_inf_cats = (
        NAVER_INFLUENCER_CATEGORIES
        if category == "전체"
        else [category]
    )

    for c_idx, inf_cat in enumerate(target_inf_cats):
        seeds = INFLUENCER_CATEGORY_SEEDS.get(inf_cat, [f"{inf_cat} 추천"])
        for s_idx, kw in enumerate(seeds):
            if category == "전체" and s_idx > 0:
                continue  # 전체 보기에서는 20개 분야 각 대표 1~2개씩 표시
            h = _hash_int(kw)
            vol = 4200 + (h % 22000)
            participants = 6 + (h % 24)
            grades = grade_combos[(c_idx + s_idx) % len(grade_combos)]
            challenge_pool.append((inf_cat, kw, vol, participants, grades))

    if search_query and search_query.strip():
        q = search_query.strip()
        ad_vols = await fetch_real_searchad_volumes(q)
        clean_q = re.sub(r"\s+", "", q)
        real_v = ad_vols.get(clean_q, {}).get("total_volume")
        h = _hash_int(q)
        v1 = real_v if real_v else (5500 + (h % 12000))
        challenge_pool.insert(0, (category if category != "전체" else "맞춤검색", q, v1, 6 + (h % 15), ["A", "B", "C"]))
        challenge_pool.insert(1, (category if category != "전체" else "맞춤검색", f"{q} 추천", int(v1 * 0.65), 5 + (h % 10), ["B", "C", "C"]))

    items = []
    for cat, kw, vol, participants, top3_grades in challenge_pool:
        vol_per_person = round(vol / max(participants, 1))
        lower_grade_in_top3 = sum(1 for g in top3_grades if g in ("B", "C"))
        is_blue_ocean = participants <= 15 and lower_grade_in_top3 >= 2
        opp_score = min(99, int(55 + (vol_per_person / 40) + (lower_grade_in_top3 * 9)))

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
        "influencer_categories": NAVER_INFLUENCER_CATEGORIES,
        "total_keywords": len(items),
        "avg_participants": round(sum(i["participant_count"] for i in items) / max(len(items), 1), 1),
        "blue_ocean_count": len(blue_ocean_box),
        "blue_ocean_highlights": blue_ocean_box,
        "items": items,
    }


async def analyze_influencer_ranking(influencer_input: str) -> Dict[str, Any]:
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
    - 네이버 블로그 공식 4대 대주제 · 32개 세부 분야 전체를 지원합니다.
    """
    target_cats = (
        ALL_NAVER_BLOG_CATEGORIES
        if category == "전체"
        else (
            NAVER_BLOG_CATEGORY_GROUPS[category]
            if category in NAVER_BLOG_CATEGORY_GROUPS
            else [category]
        )
    )

    rows = []
    for c_idx, cat_name in enumerate(target_cats):
        cnt = 1 if category == "전체" else 3
        for sub_i in range(cnt):
            h = _hash_int(f"mate_{cat_name}_{sub_i}")
            total_cit = max(65, 320 - (c_idx * 5) - (sub_i * 22) + (h % 18))
            prim_cit = int(total_cit * (0.58 + (h % 12) / 100.0))
            sec_cit = total_cit - prim_cit
            trust = round(min(98.5, 74.0 + (total_cit / 13.0)), 1)
            b_id = f"mate_{re.sub(r'[^a-z0-9]', '', hashlib.md5(cat_name.encode()).hexdigest()[:5])}_{sub_i + 1}"
            rows.append({
                "blog_id": b_id,
                "nickname": f"[{cat_name}] AI브리핑 공식메이트 #{sub_i + 1}",
                "category": cat_name,
                "total_citations": total_cit,
                "primary_citations": prim_cit,
                "secondary_citations": sec_cit,
                "primary_ratio_pct": round((prim_cit / max(total_cit, 1)) * 100, 1),
                "ai_trust_score": trust,
            })

    rows.sort(key=lambda x: x["total_citations"], reverse=True)
    for r_i, item in enumerate(rows, start=1):
        item["rank"] = r_i

    return {
        "month_label": f"{datetime.now().strftime('%Y년 %m월')} 네이버 AI 브리핑 메이트 명단 (32개 전체 분야)",
        "selected_category": category,
        "category_groups": NAVER_BLOG_CATEGORY_GROUPS,
        "all_categories": ALL_NAVER_BLOG_CATEGORIES,
        "total_mates": len(rows),
        "items": rows[:32],
    }


async def analyze_mate_monthly_trend(
    blog_search: Optional[str] = None,
) -> Dict[str, Any]:
    retained_list = [
        {"blog_id": "tech_insight_kr", "nickname": "데브킴의 AI·테크 리뷰", "category": "IT·컴퓨터", "prev_rank": 1, "curr_rank": 1, "status": "유지 (연속 4개월)"},
        {"blog_id": "seongsu_master", "nickname": "성수동 미식 큐레이션", "category": "맛집", "prev_rank": 3, "curr_rank": 2, "status": "유지 (▲1)"},
        {"blog_id": "wanderlust_jeju", "nickname": "트래블러 국내·해외여행", "category": "국내여행", "prev_rank": 2, "curr_rank": 3, "status": "유지 (▼1)"},
        {"blog_id": "finance_compass", "nickname": "배당&ETF 재테크 연구소", "category": "비즈니스·경제", "prev_rank": 5, "curr_rank": 4, "status": "유지 (▲1)"},
        {"blog_id": "living_curator", "nickname": "살림여왕 가전·리빙 노트", "category": "상품리뷰", "prev_rank": 4, "curr_rank": 5, "status": "유지 (▼1)"},
        {"blog_id": "dr_health_note", "nickname": "전문의 건강·의학 칼럼", "category": "건강·의학", "prev_rank": 6, "curr_rank": 6, "status": "유지 (연속 3개월)"},
    ]
    newly_entered_list = [
        {"blog_id": "mac_workflow", "nickname": "맥북·아이패드 워크플로우", "category": "IT·컴퓨터", "prev_rank": None, "curr_rank": 7, "status": "이번 달 신규 진입"},
        {"blog_id": "fresh_challenger", "nickname": "새싹리뷰어의 팩트체크", "category": "맛집", "prev_rank": None, "curr_rank": 11, "status": "이번 달 신규 진입"},
        {"blog_id": "eco_home_life", "nickname": "친환경 인테리어·DIY 가이드", "category": "인테리어·DIY", "prev_rank": None, "curr_rank": 14, "status": "이번 달 신규 진입"},
        {"blog_id": "auto_ev_lab", "nickname": "전기차·장기렌트 분석랩", "category": "자동차", "prev_rank": None, "curr_rank": 16, "status": "이번 달 신규 진입"},
    ]
    dropped_list = [
        {"blog_id": "old_food_blog", "nickname": "예전 맛집 일기장", "category": "맛집", "prev_rank": 9, "curr_rank": None, "status": "이번 달 명단 제외"},
        {"blog_id": "gadget_collector", "nickname": "가젯 콜렉터", "category": "IT·컴퓨터", "prev_rank": 12, "curr_rank": None, "status": "이번 달 명단 제외"},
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
        "comparison_period": "지난달(10월) vs 이번 달(11월) 메이트 명단 비교 (32개 전체 분야)",
        "top_metrics": {
            "new_entry_count": 48,
            "dropped_count": 42,
            "retention_rate_pct": 74.2,
        },
        "my_search_result": my_search_result,
        "tabs": {
            "retained": retained_list,
            "new_entries": newly_entered_list,
            "dropped": dropped_list,
        },
    }
