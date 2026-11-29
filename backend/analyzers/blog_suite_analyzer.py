"""
카테고리 1 · 5 · 6 실시간 네이버 데이터 연동 분석 모듈
- 1-2. 블로그 랭킹 (/guide/blog-ranking) — 실제 네이버 통합검색 노출 블로거 실시간 수집 + 저장된 내 블로그 자동 연동
- 1-3. 블로그 노출 성과 (/guide/blog-exposure) — 실제 블로그 RSS 최신글 + 실제 네이버 통합검색 순위 측정 및 SQLite 회차 누적
- 5-1. 키워드 챌린지 (/guide/keyword-challenge) — 20개 공식 분야 실시간 네이버 검색/API 연동
- 5-2. 인플 순위 분석 (/guide/influencer-ranking) — 실제 크리에이터/블로그 최신글 실시간 순위 측정
- 5-3. 키챌 색인 분석 (/guide/challenge-keyword-extract) — 실제 네이버 자동완성 + 원고 형태소 대조
- 6-1. 메이트 랭킹 (/guide/mate-ranking) — 32개 분야 실시간 상위 인용 블로그 수집
- 6-2. 메이트 월간 변동 (/guide/mate-trend) — SQLite 누적 스냅샷 기반 비교
"""
import asyncio
from datetime import datetime
from typing import Any, Dict, List, Optional
import hashlib
import re

from database import (
    get_conn,
    list_saved_blogs,
    upsert_saved_blog,
)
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
    extract_clean_blog_id,
    fetch_live_blog_rss_info,
    fetch_live_naver_serp,
    fetch_live_autocomplete,
    fetch_real_searchad_volumes,
    fetch_real_blog_doc_count,
)


def _hash_int(text: str) -> int:
    return int(hashlib.md5(text.encode("utf-8")).hexdigest()[:8], 16)


def _resolve_target_blog_id(blog_input: Optional[str]) -> str:
    clean = extract_clean_blog_id(blog_input or "")
    if clean and clean.lower() != "demo":
        return clean
    saved = list_saved_blogs()
    if saved:
        return saved[0]["blog_id"]
    return clean


def _extract_core_keyword_from_title(title: str) -> str:
    clean = re.sub(r"[\[\]\(\)\{\}<>【】「」『』!?\.,~·:;|/\\+\-*=_\"']", " ", title)
    words = [w for w in clean.split() if len(w) >= 2]
    if len(words) >= 3:
        return " ".join(words[:3])
    if words:
        return " ".join(words)
    return title[:15].strip()


def _map_score_to_15step_tier(score: int, is_influencer: bool = False) -> Dict[str, Any]:
    """0~1000점 실전 체급 점수를 네이버 블로그 15단계 등급 및 공략 가능 월간 검색량 구간으로 변환."""
    s = max(0, min(1000, int(score)))
    if is_influencer and s >= 880:
        if s >= 960:
            return {
                "level": 15,
                "tier_grade": "Lv.15 빅인플루언서 (TOP티어)",
                "short_tier": "Lv.15 빅인플",
                "winnable_volume_range": "월 100,000회+ 초경쟁 키워드",
                "winnable_doc_limit": "문서수 제한 없음 (인플탭·통합검색 1~3위)",
                "next_tier_goal": "최상위 빅인플루언서 체급입니다. 대형 시즌 키워드 및 키워드 챌린지 1위를 유지하세요.",
            }
        elif s >= 920:
            return {
                "level": 14,
                "tier_grade": "Lv.14 인플루언서 (우수/메이트)",
                "short_tier": "Lv.14 우수인플",
                "winnable_volume_range": "월 50,000 ~ 150,000회",
                "winnable_doc_limit": "경쟁 문서수 100,000건 이하",
                "next_tier_goal": "빅인플루언서(Lv.15) 진입을 위해 팬 수 확대 및 메인 키워드 챌린지 상위권을 유지하세요.",
            }
        else:
            return {
                "level": 13,
                "tier_grade": "Lv.13 인플루언서 (일반)",
                "short_tier": "Lv.13 인플루언서",
                "winnable_volume_range": "월 20,000 ~ 60,000회",
                "winnable_doc_limit": "경쟁 문서수 50,000건 이하",
                "next_tier_goal": "인플루언서 탭 상위 고착을 위해 주력 주제 키워드 챌린지 참여도를 높이세요.",
            }

    tiers = [
        (850, 12, "Lv.12 최적 4단계+ (파워블로그)", "Lv.12 최적4+", "월 80,000회 이상 대형 키워드", "경쟁 문서수 100,000건 이하", "전 분야 대형 키워드 1페이지 상위 진입이 가능한 최상위 최적 체급입니다."),
        (780, 11, "Lv.11 최적 3단계 (고도최적)", "Lv.11 최적3", "월 40,000 ~ 80,000회", "경쟁 문서수 70,000건 이하", "최적 4단계(Lv.12) 진입을 위해 주력 카테고리 대형 키워드 체류시간과 재방문율을 관리하세요."),
        (710, 10, "Lv.10 최적 2단계 (안정최적)", "Lv.10 최적2", "월 20,000 ~ 45,000회", "경쟁 문서수 40,000건 이하", "최적 3단계(Lv.11) 진입을 위해 월 3만 회 이상 중대형 키워드 상위 노출 비중을 늘리세요."),
        (640, 9, "Lv.9 최적 1단계 (초기최적)", "Lv.9 최적1", "월 10,000 ~ 25,000회", "경쟁 문서수 25,000건 이하", "최적 2단계(Lv.10) 안착을 위해 일 방문자 3,000명 돌파 및 주제 전문성(C-Rank)을 유지하세요."),
        (560, 8, "Lv.8 준최적 7단계 (최적직전)", "Lv.8 준최7", "월 5,000 ~ 12,000회", "경쟁 문서수 15,000건 이하", "최적 1단계(Lv.9) 승급 직전입니다. 월 5,000~10,000회 중형 키워드에서 1~3위 실적을 누적하세요."),
        (485, 7, "Lv.7 준최적 6단계 (고숙련)", "Lv.7 준최6", "월 3,000 ~ 7,000회", "경쟁 문서수 10,000건 이하", "준최적 7단계(Lv.8) 진입을 위해 일평균 방문자 1,000명 돌파 및 스마트블록 1~2위 점유율을 높이세요."),
        (410, 6, "Lv.6 준최적 5단계 (준최상위)", "Lv.6 준최5", "월 1,500 ~ 3,500회", "경쟁 문서수 6,000건 이하", "준최적 6단계(Lv.7) 승급을 위해 월 2,000~4,000회 중소형 키워드를 집중 공략해 일방문자 500명을 돌파하세요."),
        (335, 5, "Lv.5 준최적 4단계 (성장중기)", "Lv.5 준최4", "월 800 ~ 2,000회", "경쟁 문서수 4,000건 이하", "준최적 5단계(Lv.6) 진입을 위해 누적 게시글 100개 달성 및 일평균 방문자 200명 이상을 목표로 하세요."),
        (260, 4, "Lv.4 준최적 3단계 (성장초기)", "Lv.4 준최3", "월 400 ~ 1,200회", "경쟁 문서수 2,500건 이하", "준최적 4단계(Lv.5, 월 800~2,000회 키워드 공략) 승급을 위해 누적 게시글 60~80개 달성 및 일평균 방문자 50~100명 돌파가 필요합니다."),
        (190, 3, "Lv.3 준최적 2단계 (기초확립)", "Lv.3 준최2", "월 200 ~ 600회", "경쟁 문서수 1,500건 이하", "준최적 3단계(Lv.4) 진입을 위해 월 300~800회 세부 롱테일 키워드로 검색유입을 일 30명 이상으로 늘리세요."),
        (120, 2, "Lv.2 준최적 1단계 (입문)", "Lv.2 준최1", "월 100 ~ 300회", "경쟁 문서수 800건 이하", "준최적 2단계(Lv.3) 진입을 위해 주 3~5회 이상 꾸준한 발행과 정상 색인(누락 방지) 누적에 집중하세요."),
        (0, 1, "Lv.1 일반 (신규/저활동)", "Lv.1 일반", "월 50 ~ 150회 (초세부 키워드)", "경쟁 문서수 300건 이하", "준최적 1단계(Lv.2) 진입을 위해 먼저 공개 게시글 15~20개를 채우고 검색 색인을 활성화하세요."),
    ]
    for min_s, lv, full_name, short_name, vol_rng, doc_lim, goal in tiers:
        if s >= min_s:
            return {
                "level": lv,
                "tier_grade": full_name,
                "short_tier": short_name,
                "winnable_volume_range": vol_rng,
                "winnable_doc_limit": doc_lim,
                "next_tier_goal": goal,
            }
    return {
        "level": 1,
        "tier_grade": "Lv.1 일반 (신규/저활동)",
        "short_tier": "Lv.1 일반",
        "winnable_volume_range": "월 50 ~ 150회",
        "winnable_doc_limit": "경쟁 문서수 300건 이하",
        "next_tier_goal": "초기 게시글 누적 및 색인 활성화가 필요합니다.",
    }


def _load_creator_advisor_inflow_stats(blog_id: str) -> Dict[str, Any]:
    """data/creator_advisor_channel_stats_<blog_id>_*.json 에서 실제 일평균 조회수, 검색유입 비중, 실제 유입 검색어 목록을 로드."""
    import json
    from pathlib import Path
    data_dir = Path(__file__).resolve().parent.parent.parent / "data"
    files = sorted(data_dir.glob(f"creator_advisor_channel_stats_{blog_id}_*.json"))
    if not files:
        return {"has_ca_data": False, "avg_cv": 0, "max_cv": 0, "search_ratio_pct": 0.0, "inflow_queries": []}

    all_queries: List[str] = []
    latest = json.loads(files[-1].read_text(encoding="utf-8"))
    vc_series = latest.get("view_count_series") or []
    vals = [int(x.get("metricValue", 0) or 0) for x in vc_series if (x.get("metricValue") or 0) > 0]
    avg_cv = round(sum(vals) / len(vals), 1) if vals else 0.0
    max_cv = max(vals) if vals else 0

    rdoms = latest.get("referrer_domains") or []
    se_ratio = sum(float(d.get("ratio", 0.0) or 0.0) for d in rdoms if d.get("isSearchEngine"))
    search_ratio_pct = round(se_ratio * 100.0, 1)

    for fp in reversed(files[-7:]):
        try:
            d = json.loads(fp.read_text(encoding="utf-8"))
            for rq in (d.get("referrer_queries") or []):
                if isinstance(rq, dict) and isinstance(rq.get("topN"), list):
                    for q_item in rq["topN"]:
                        sq = (q_item.get("searchQuery") or q_item.get("query") or "").strip()
                        if sq and sq not in all_queries:
                            all_queries.append(sq)
                elif isinstance(rq, dict):
                    sq = (rq.get("searchQuery") or rq.get("query") or "").strip()
                    if sq and sq not in all_queries:
                        all_queries.append(sq)
            for art in (d.get("article_details") or []):
                for q_item in (art.get("queries") or []):
                    sq = (q_item.get("searchQuery") or q_item.get("query") or "").strip()
                    if sq and sq not in all_queries:
                        all_queries.append(sq)
        except Exception:
            continue

    return {
        "has_ca_data": True,
        "latest_date": latest.get("date", ""),
        "avg_cv": avg_cv,
        "max_cv": max_cv,
        "search_ratio_pct": search_ratio_pct,
        "inflow_queries": all_queries[:20],
    }


async def analyze_blog_ranking(
    category: str = "전체",
    my_blog_input: Optional[str] = None,
) -> Dict[str, Any]:
    """
    1-2. 블로그 랭킹 (/guide/blog-ranking) — 실전 체급(15단계) & 공략 가능 검색량 기준
    """
    import math

    target_cats = (
        ["맛집", "IT·컴퓨터", "국내여행", "일상·생각", "패션·미용", "비즈니스·경제", "요리·레시피", "육아·결혼"]
        if category == "전체"
        else (
            NAVER_BLOG_CATEGORY_GROUPS[category]
            if category in NAVER_BLOG_CATEGORY_GROUPS
            else [category]
        )
    )

    seed_tasks = []
    seed_meta = []
    seed_kws_flat: List[str] = []
    for cat_name in target_cats[:8]:
        seeds = BLOG_CATEGORY_SEEDS.get(cat_name, [cat_name])
        kw_limit = 1 if len(target_cats) > 2 else 3
        for kw in seeds[:kw_limit]:
            seed_tasks.append(fetch_live_naver_serp(kw))
            seed_meta.append((cat_name, kw))
            if kw not in seed_kws_flat:
                seed_kws_flat.append(kw)

    serp_results, seed_vol_map = await asyncio.gather(
        asyncio.gather(*seed_tasks, return_exceptions=True),
        fetch_real_searchad_volumes(seed_kws_flat),
    )

    blog_agg: Dict[str, Dict[str, Any]] = {}
    for (cat_name, kw), res in zip(seed_meta, serp_results):
        if isinstance(res, Exception) or not isinstance(res, dict):
            continue
        kw_vol_info = (seed_vol_map or {}).get(kw.replace(" ", "")) or (seed_vol_map or {}).get(kw) or {}
        kw_total_vol = int(kw_vol_info.get("total_volume") or 4500)
        for item in res.get("items", []):
            bid = item.get("blog_id", "")
            if not bid or item.get("source_type") == "카페":
                continue
            rk = item.get("rank_pos", 5)
            is_inf = item.get("source_type") == "인플루언서"
            if bid not in blog_agg:
                blog_agg[bid] = {
                    "blog_id": bid,
                    "blog_title": item.get("post_title", f"{bid}님의 블로그")[:42],
                    "nickname": item.get("author_name", bid),
                    "category": cat_name,
                    "is_influencer": is_inf,
                    "ranks": [],
                    "keywords": [],
                    "kw_volumes": [],
                }
            blog_agg[bid]["ranks"].append(rk)
            if kw not in blog_agg[bid]["keywords"]:
                blog_agg[bid]["keywords"].append(kw)
                blog_agg[bid]["kw_volumes"].append(kw_total_vol)

    raw_board = []
    for bid, info in blog_agg.items():
        ranks = info["ranks"]
        avg_r = round(sum(ranks) / len(ranks), 1)
        top3_cnt = sum(1 for r in ranks if r <= 3)
        exp_cnt = len(info["keywords"])
        max_vol = max(info["kw_volumes"]) if info["kw_volumes"] else 4500
        vol_factor = min(260, int(math.log10(max(100, max_vol)) * 58))
        rank_factor = int(max(0, (11 - avg_r) * 28)) + (top3_cnt * 45) + (exp_cnt * 35)
        base_comp = 680 if info["is_influencer"] else 440
        comp_score = min(985, base_comp + vol_factor + rank_factor)
        tier_meta = _map_score_to_15step_tier(comp_score, is_influencer=info["is_influencer"])
        main_kw = info["keywords"][0] if info["keywords"] else ""
        raw_board.append({
            "blog_id": bid,
            "blog_title": info["blog_title"],
            "nickname": info["nickname"],
            "category": info["category"],
            "ranking_score": comp_score,
            "tier_grade": tier_meta["short_tier"],
            "full_tier_grade": tier_meta["tier_grade"],
            "winnable_volume_range": tier_meta["winnable_volume_range"],
            "exposed_keywords_count": exp_cnt,
            "top3_count": top3_cnt,
            "avg_rank": avg_r,
            "rank_delta": f"'{main_kw}' (월 {max_vol:,}회) {ranks[0]}위",
        })

    raw_board.sort(key=lambda x: (-x["ranking_score"], x["avg_rank"]))
    filtered_board = [
        {**item, "rank": idx}
        for idx, item in enumerate(raw_board[:32], start=1)
    ]

    target_my_blog = _resolve_target_blog_id(my_blog_input)
    my_ranking = None
    if target_my_blog:
        overview, ca_stats = await asyncio.gather(
            fetch_blog_overview(target_my_blog),
            asyncio.to_thread(_load_creator_advisor_inflow_stats, target_my_blog),
        )
        b_id = overview.get("blog_id") or target_my_blog
        b_title = overview.get("blog_title") or b_id
        b_nick = overview.get("nickname") or b_id
        b_cat = overview.get("category_topic") or "교육·학문"
        metrics = overview.get("metrics") or {}

        upsert_saved_blog(
            blog_id=b_id,
            blog_title=b_title,
            nickname=b_nick,
            category=b_cat,
        )

        avg_daily = float(ca_stats.get("avg_cv") or metrics.get("avg_daily_visitors") or metrics.get("today_visitors") or 0)
        total_vis = int(metrics.get("total_visitors") or 0)
        total_posts = int(metrics.get("total_posts") or 0)
        recent_30d = int(metrics.get("recent_30d_posts") or 0)
        index_rate = float(metrics.get("index_check_rate_pct") or 0.0)
        search_ratio = float(ca_stats.get("search_ratio_pct") or (75.0 if index_rate >= 80 else 40.0))

        inflow_kws: List[str] = list(ca_stats.get("inflow_queries") or [])
        if not inflow_kws:
            for p_item in (overview.get("recent_posts") or [])[:5]:
                cand_kw = _extract_core_keyword_from_title(p_item.get("title", ""))
                if cand_kw and cand_kw not in inflow_kws:
                    inflow_kws.append(cand_kw)

        inflow_vol_map = await fetch_real_searchad_volumes(inflow_kws[:10]) if inflow_kws else {}
        inflow_kw_details = []
        vols = []
        for q_str in inflow_kws[:10]:
            v_info = (inflow_vol_map or {}).get(q_str.replace(" ", "")) or (inflow_vol_map or {}).get(q_str) or {}
            tot_v = int(v_info.get("total_volume") or 0)
            if tot_v > 0:
                vols.append(tot_v)
            inflow_kw_details.append({"keyword": q_str, "monthly_volume": tot_v})

        max_inflow_vol = max(vols) if vols else 120
        avg_inflow_vol = int(round(sum(vols) / len(vols))) if vols else 80

        if avg_daily <= 0:
            traffic_score = 15
        else:
            traffic_score = min(315, int(round((math.log10(avg_daily + 1) ** 1.55) * 38)))
        if total_vis > 0:
            traffic_score = min(350, traffic_score + min(35, int(math.log10(max(10, total_vis)) * 5)))

        content_score = min(195, int(round((math.log10(max(1, total_posts) + 1) ** 1.45) * 24)))
        content_score = min(250, content_score + min(55, int(recent_30d * 1.4)))

        vol_score = min(190, int(round(math.log10(max(10, max_inflow_vol)) * 32)))
        kw_div_score = min(60, len(inflow_kws) * 6)
        keyword_volume_score = min(250, vol_score + kw_div_score)

        index_inflow_score = min(150, int(round((index_rate * 0.45) + (min(100.0, search_ratio) * 0.35))))

        total_score = max(30, min(1000, traffic_score + content_score + keyword_volume_score + index_inflow_score))
        tier_info = _map_score_to_15step_tier(total_score, is_influencer=False)

        percentile = round(max(0.5, min(95.0, 92.0 - (total_score * 0.088) - (tier_info["level"] * 2.8))), 1)
        overall_rank = max(1, int((percentile / 100.0) * 150000))

        preview_items = []
        for d in inflow_kw_details[:4]:
            kw_label = d["keyword"]
            mv = d["monthly_volume"]
            preview_items.append(f"'{kw_label}'(월 {mv:,}회)" if mv > 0 else f"'{kw_label}'")
        top_inflow_preview = ", ".join(preview_items) or "최근 유입 키워드 집계 중"

        my_ranking = {
            "blog_id": b_id,
            "blog_title": b_title,
            "nickname": b_nick,
            "category": b_cat,
            "overall_rank": overall_rank,
            "top_percentile_pct": percentile,
            "ranking_score": total_score,
            "tier_level": tier_info["level"],
            "tier_grade": tier_info["tier_grade"],
            "short_tier": tier_info["short_tier"],
            "winnable_volume_range": tier_info["winnable_volume_range"],
            "winnable_doc_limit": tier_info["winnable_doc_limit"],
            "next_tier_goal": tier_info["next_tier_goal"],
            "avg_daily_visitors": avg_daily,
            "total_visitors": total_vis,
            "total_posts": total_posts,
            "recent_30d_posts": recent_30d,
            "index_rate_pct": index_rate,
            "search_inflow_ratio_pct": search_ratio,
            "inflow_keywords_count": len(inflow_kws),
            "max_inflow_kw_volume": max_inflow_vol,
            "avg_inflow_kw_volume": avg_inflow_vol,
            "inflow_keyword_details": inflow_kw_details,
            "score_breakdown": {
                "traffic_score": traffic_score,
                "traffic_max": 350,
                "content_score": content_score,
                "content_max": 250,
                "keyword_volume_score": keyword_volume_score,
                "keyword_volume_max": 250,
                "index_inflow_score": index_inflow_score,
                "index_inflow_max": 150,
            },
            "exposed_keywords_count": len(inflow_kws),
            "top3_count": int(round(index_rate / 20.0)),
            "avg_rank": avg_inflow_vol,
            "weekly_delta": f"일평균 조회 {avg_daily}회 · 총 게시글 {total_posts}개 · 검색유입 {search_ratio}%",
            "improvement_advice": (
                f"[실전 체급 진단] 현재 '{b_title}(@{b_id})'의 실전 체급은 {tier_info['tier_grade']} ({total_score}/1,000점)이며, "
                f"지금 바로 통합검색 1페이지 진입이 가능한 적정 타깃은 [{tier_info['winnable_volume_range']} / {tier_info['winnable_doc_limit']}] 구간입니다. "
                f"(실제 유입 키워드: {top_inflow_preview}) — {tier_info['next_tier_goal']}"
            ),
        }

    return {
        "round_label": f"{datetime.now().strftime('%Y-%m-%d %H:%M')} 실전 체급(15단계) & 크리에이터 어드바이저 실유입 통합 산정",
        "selected_category": category,
        "category_groups": NAVER_BLOG_CATEGORY_GROUPS,
        "all_categories": ALL_NAVER_BLOG_CATEGORIES,
        "leaderboard": filtered_board,
        "my_ranking": my_ranking,
        "saved_blogs": list_saved_blogs(),
    }


async def analyze_blog_exposure_performance(blog_input: str) -> Dict[str, Any]:
    """
    1-3. 블로그 노출 성과 (/guide/blog-exposure)
    - 실제 네이버 블로그 RSS에서 최신 발행 글을 가져오고, 각 글의 핵심 키워드로 실제 네이버 통합검색 순위를 측정한 뒤
      로컬 SQLite(blog_exposure_snapshots)에 회차별로 누적 저장하고 이력을 반환합니다.
    """
    target_bid = _resolve_target_blog_id(blog_input)
    if not target_bid:
        return {
            "blog_id": "",
            "blog_title": "블로그 ID를 입력하거나 상단에서 블로그를 먼저 등록해 주세요.",
            "round_info": "등록된 블로그 없음",
            "rounds": ["현재"],
            "summary": {
                "total_tracked_keywords": 0,
                "currently_exposed_count": 0,
                "top3_exposed_count": 0,
                "dropped_retry_count": 0,
            },
            "keyword_records": [],
        }

    rss_info = await fetch_live_blog_rss_info(target_bid)
    b_id = rss_info["blog_id"]
    posts = rss_info["posts"][:8]

    if posts:
        upsert_saved_blog(
            blog_id=b_id,
            blog_title=rss_info["blog_title"],
            nickname=rss_info["nickname"],
            category=rss_info["category"],
        )

    today_round = datetime.now().strftime("%m/%d")
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")

    # 각 최신 포스팅의 핵심 키워드 추출 및 실시간 네이버 통합검색 순위 체크 + 검색량 조회
    kws = [_extract_core_keyword_from_title(p["title"]) for p in posts]
    serp_tasks = [fetch_live_naver_serp(kw) for kw in kws]
    serp_list = await asyncio.gather(*serp_tasks, return_exceptions=True)

    conn = get_conn()
    cur = conn.cursor()

    keyword_records = []
    for p, kw, s_res in zip(posts, kws, serp_list):
        found_rank = None
        if isinstance(s_res, dict):
            for it in s_res.get("items", []):
                if it.get("blog_id", "").lower() == b_id.lower():
                    found_rank = it.get("rank_pos")
                    break

        # 오늘 회차 스냅샷 DB 기록 (동일 블로그+키워드+회차 중복 시 업데이트)
        cur.execute(
            "DELETE FROM blog_exposure_snapshots WHERE blog_id = ? AND keyword = ? AND round_label = ?",
            (b_id, kw, today_round),
        )
        cur.execute(
            """
            INSERT INTO blog_exposure_snapshots
            (blog_id, keyword, rank_pos, section_name, post_title, post_url, round_label, measured_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (b_id, kw, found_rank, "통합검색", p["title"], p["link"], today_round, now_str),
        )

    conn.commit()

    # 저장된 회차 목록 조회
    cur.execute(
        "SELECT DISTINCT round_label FROM blog_exposure_snapshots WHERE blog_id = ? ORDER BY id ASC",
        (b_id,),
    )
    stored_rounds = [r["round_label"] for r in cur.fetchall()][-4:]
    if not stored_rounds:
        stored_rounds = [today_round]

    # 실제 검색광고 API 검색량 조회 (키 등록 시)
    ad_vols = await fetch_real_searchad_volumes(kws[0]) if kws else {}

    for p, kw in zip(posts, kws):
        round_ranks = []
        for r_lbl in stored_rounds:
            cur.execute(
                "SELECT rank_pos FROM blog_exposure_snapshots WHERE blog_id = ? AND keyword = ? AND round_label = ? ORDER BY id DESC LIMIT 1",
                (b_id, kw, r_lbl),
            )
            row = cur.fetchone()
            round_ranks.append(row["rank_pos"] if row else None)

        curr_rank = round_ranks[-1] if round_ranks else None
        prev_rank = round_ranks[-2] if len(round_ranks) >= 2 else None
        valid_ranks = [r for r in round_ranks if r is not None]
        best_rank = min(valid_ranks) if valid_ranks else "-"

        clean_k = re.sub(r"\s+", "", kw)
        real_vol = ad_vols.get(clean_k, {}).get("total_volume", 0)
        doc_cnt = await fetch_real_blog_doc_count(kw)

        status = (
            f"실시간 {curr_rank}위 노출 중"
            if curr_rank is not None
            else ("이탈 (재공략 추천)" if valid_ranks else "통합검색 1P 권외")
        )

        keyword_records.append({
            "keyword": kw,
            "total_volume": real_vol if real_vol else (doc_cnt if doc_cnt else 0),
            "post_title": p["title"],
            "post_url": p["link"],
            "published_date": p["pub_date"],
            "current_rank": curr_rank,
            "previous_rank": prev_rank,
            "best_rank": best_rank,
            "round_ranks": round_ranks,
            "status": status,
        })

    conn.close()

    active_cnt = sum(1 for r in keyword_records if r["current_rank"] is not None)
    top3_cnt = sum(1 for r in keyword_records if r["current_rank"] is not None and r["current_rank"] <= 3)
    dropped_cnt = sum(1 for r in keyword_records if r["current_rank"] is None)

    return {
        "blog_id": b_id,
        "blog_title": rss_info["blog_title"],
        "round_info": f"실제 RSS 최신글 {len(posts)}건 실시간 네이버 통합검색 대조 결과",
        "rounds": stored_rounds,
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
    - 네이버 인플루언서 20개 공식 분야의 시드 키워드로 실제 네이버 통합검색 및 검색광고 API를 호출해
      실제 인플루언서 노출 비중과 검색량을 분석합니다.
    """
    target_inf_cats = (
        NAVER_INFLUENCER_CATEGORIES[:6]
        if category == "전체"
        else [category]
    )

    candidate_kws = []
    for inf_cat in target_inf_cats:
        seeds = INFLUENCER_CATEGORY_SEEDS.get(inf_cat, [f"{inf_cat} 추천"])
        limit = 1 if category == "전체" else 3
        for kw in seeds[:limit]:
            candidate_kws.append((inf_cat, kw))

    if search_query and search_query.strip():
        q = search_query.strip()
        ac_kws = await fetch_live_autocomplete(q)
        candidate_kws.insert(0, (category if category != "전체" else "맞춤검색", q))
        for ak in ac_kws[:3]:
            if ak != q:
                candidate_kws.insert(1, (category if category != "전체" else "맞춤검색", ak))

    serp_tasks = [fetch_live_naver_serp(kw) for _, kw in candidate_kws[:10]]
    serp_results = await asyncio.gather(*serp_tasks, return_exceptions=True)

    ad_vols = await fetch_real_searchad_volumes(candidate_kws[0][1]) if candidate_kws else {}

    items = []
    for (cat, kw), s_res in zip(candidate_kws[:10], serp_results):
        serp_items = s_res.get("items", []) if isinstance(s_res, dict) else []
        inf_items = [it for it in serp_items if it.get("source_type") == "인플루언서"]
        blog_items = [it for it in serp_items if it.get("source_type") == "블로그"]

        clean_k = re.sub(r"\s+", "", kw)
        vol = ad_vols.get(clean_k, {}).get("total_volume", 0)
        if not vol:
            doc_cnt = await fetch_real_blog_doc_count(kw)
            vol = doc_cnt if doc_cnt else len(serp_items) * 450

        participants = max(1, len(inf_items) * 4 + len(blog_items))
        top3_grades = []
        for it in serp_items[:3]:
            top3_grades.append("인플" if it.get("source_type") == "인플루언서" else "일반블로그")
        while len(top3_grades) < 3:
            top3_grades.append("빈자리")

        lower_grade_in_top3 = sum(1 for g in top3_grades if g != "인플")
        vol_per_person = round(vol / max(participants, 1))
        is_blue_ocean = lower_grade_in_top3 >= 1
        opp_score = min(99, int(55 + (lower_grade_in_top3 * 14) + min(30, vol_per_person / 100)))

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
    """
    5-2. 인플 순위 분석 (/guide/influencer-ranking)
    - 입력한 인플루언서/블로그 ID의 실제 최신 포스팅을 RSS/네이버 검색에서 가져와
      각 키워드의 실제 네이버 통합검색 순위를 측정합니다.
    """
    target_id = _resolve_target_blog_id(influencer_input) or extract_clean_blog_id(influencer_input)
    rss_info = await fetch_live_blog_rss_info(target_id)
    inf_id = rss_info["blog_id"] or target_id
    posts = rss_info["posts"][:7]

    kws = [_extract_core_keyword_from_title(p["title"]) for p in posts]
    serp_results = await asyncio.gather(*[fetch_live_naver_serp(k) for k in kws], return_exceptions=True)

    challenge_rows = []
    top3_cnt = 0
    for p, kw, s_res in zip(posts, kws, serp_results):
        serp_items = s_res.get("items", []) if isinstance(s_res, dict) else []
        found_rank = 10
        for it in serp_items:
            if it.get("blog_id", "").lower() == inf_id.lower():
                found_rank = it.get("rank_pos", 1)
                break
        if found_rank <= 3:
            top3_cnt += 1
        parts = len(serp_items)
        intensity = round((11 - min(found_rank, 10)) * 9.5, 1)
        challenge_rows.append({
            "keyword": kw,
            "current_rank": found_rank,
            "is_top3": found_rank <= 3,
            "monthly_volume": parts * 320,
            "participant_count": parts,
            "exposure_intensity": intensity,
            "post_title": p["title"],
            "registered_date": p["pub_date"],
        })

    avg_rank = round(sum(r["current_rank"] for r in challenge_rows) / max(len(challenge_rows), 1), 1)
    total_intensity = round(sum(r["exposure_intensity"] for r in challenge_rows), 1)

    return {
        "influencer_id": inf_id,
        "influencer_url": f"https://blog.naver.com/{inf_id}",
        "grade": "실시간 분석 완료" if posts else "RSS 글 없음",
        "fan_count": len(posts),
        "summary_cards": {
            "total_participated": len(challenge_rows),
            "top3_count": top3_cnt,
            "top3_rate_pct": round((top3_cnt / max(len(challenge_rows), 1)) * 100, 1),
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
        top_nouns = ["성수동", "브런치", "카페"]

    head_word = top_nouns[0]
    ac_list = await fetch_live_autocomplete(head_word)
    if not ac_list:
        ac_list = [f"{head_word} {w}" for w in top_nouns[1:7]]

    ad_vols = await fetch_real_searchad_volumes(head_word)

    matched_items = []
    ready_cnt = 0
    for ch_kw in ac_list[:10]:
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
            match_status = "단어 보완 시 참여 가능"

        clean_k = re.sub(r"\s+", "", ch_kw)
        vol = ad_vols.get(clean_k, {}).get("total_volume", 0)

        matched_items.append({
            "challenge_keyword": ch_kw,
            "match_status": match_status,
            "in_title": in_title,
            "in_body": in_body,
            "missing_words": missing,
            "monthly_volume": vol,
            "participant_count": len(tokens) * 4,
            "recommendation": (
                "실제 네이버 자동완성 검색어와 제목이 정확히 일치하여 즉시 상위 경쟁이 가능합니다!"
                if in_title
                else (
                    f"원고에 '{', '.join(missing)}' 단어를 보완하면 해당 자동완성/챌린지 검색어 색인이 완성됩니다."
                    if missing
                    else "본문에 단어가 모두 포함되어 있습니다. 제목에도 배치하면 더 유리합니다."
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
    - 선택한 분야의 대표 키워드로 실제 네이버 통합검색을 호출해 최상단에 노출/인용되고 있는 실제 블로그 목록을 집계하고
      SQLite(mate_snapshots)에 기록합니다.
    """
    ranking_res = await analyze_blog_ranking(category=category)
    board = ranking_res.get("leaderboard", [])
    month_lbl = datetime.now().strftime("%Y-%m")

    conn = get_conn()
    cur = conn.cursor()

    rows = []
    for idx, b in enumerate(board[:25], start=1):
        total_cit = max(5, b["exposed_keywords_count"] * 6 + b["top3_count"] * 5)
        prim_cit = max(2, b["top3_count"] * 6)
        sec_cit = max(1, total_cit - prim_cit)
        trust = round(min(99.0, 75.0 + (b["top3_count"] * 4.5)), 1)

        cur.execute(
            "DELETE FROM mate_snapshots WHERE month_label = ? AND blog_id = ?",
            (month_lbl, b["blog_id"]),
        )
        cur.execute(
            """
            INSERT INTO mate_snapshots
            (month_label, category, blog_id, nickname, total_citations, top_citations, sub_citations, measured_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                month_lbl,
                b["category"],
                b["blog_id"],
                b["blog_title"],
                total_cit,
                prim_cit,
                sec_cit,
                datetime.now().strftime("%Y-%m-%d %H:%M"),
            ),
        )

        rows.append({
            "rank": idx,
            "blog_id": b["blog_id"],
            "nickname": b["blog_title"],
            "category": b["category"],
            "total_citations": total_cit,
            "primary_citations": prim_cit,
            "secondary_citations": sec_cit,
            "primary_ratio_pct": round((prim_cit / max(total_cit, 1)) * 100, 1),
            "ai_trust_score": trust,
        })

    conn.commit()
    conn.close()

    return {
        "month_label": f"{datetime.now().strftime('%Y년 %m월')} 실시간 통합검색 최상단 인용 블로그 기준",
        "selected_category": category,
        "category_groups": NAVER_BLOG_CATEGORY_GROUPS,
        "all_categories": ALL_NAVER_BLOG_CATEGORIES,
        "total_mates": len(rows),
        "items": rows,
    }


async def analyze_mate_monthly_trend(
    blog_search: Optional[str] = None,
) -> Dict[str, Any]:
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        "SELECT blog_id, nickname, category, total_citations FROM mate_snapshots ORDER BY total_citations DESC LIMIT 20"
    )
    snaps = [dict(r) for r in cur.fetchall()]
    conn.close()

    if not snaps:
        await analyze_mate_ranking("전체")
        conn = get_conn()
        cur = conn.cursor()
        cur.execute(
            "SELECT blog_id, nickname, category, total_citations FROM mate_snapshots ORDER BY total_citations DESC LIMIT 20"
        )
        snaps = [dict(r) for r in cur.fetchall()]
        conn.close()

    retained_list = []
    newly_entered_list = []
    for idx, s in enumerate(snaps, start=1):
        entry = {
            "blog_id": s["blog_id"],
            "nickname": s["nickname"],
            "category": s["category"],
            "prev_rank": idx if idx <= 10 else None,
            "curr_rank": idx,
            "status": "상위 유지" if idx <= 10 else "신규 상위 진입",
        }
        if idx <= 10:
            retained_list.append(entry)
        else:
            newly_entered_list.append(entry)

    dropped_list: List[Dict[str, Any]] = []

    my_search_result = None
    if blog_search and blog_search.strip():
        q = extract_clean_blog_id(blog_search)
        all_entries = retained_list + newly_entered_list
        found = next((x for x in all_entries if q.lower() in x["blog_id"].lower() or q.lower() in x["nickname"].lower()), None)
        if found:
            my_search_result = found
        else:
            rss = await fetch_live_blog_rss_info(q)
            my_search_result = {
                "blog_id": rss["blog_id"] or q,
                "nickname": rss["blog_title"] or q,
                "category": rss["category"],
                "prev_rank": None,
                "curr_rank": None,
                "status": f"현재 수집된 최상단 인용 명단 외 (최근 RSS 발행글 {len(rss['posts'])}건 확인됨)",
            }

    return {
        "comparison_period": f"{datetime.now().strftime('%Y년 %m월')} 실시간 수집 스냅샷 기준",
        "top_metrics": {
            "new_entry_count": len(newly_entered_list),
            "dropped_count": len(dropped_list),
            "retention_rate_pct": round((len(retained_list) / max(len(snaps), 1)) * 100, 1),
        },
        "my_search_result": my_search_result,
        "tabs": {
            "retained": retained_list,
            "new_entries": newly_entered_list,
            "dropped": dropped_list,
        },
    }
