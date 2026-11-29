#!/usr/bin/env python3
"""
네이버 블로그 공식 통계 (https://admin.blog.naver.com/<blog_id>/stat/today -> https://blog.stat.naver.com) 수집기
- 일간 현황 (오늘 실시간 + 선택한 날짜): 조회수(CV), 방문횟수(Visit), 순방문자수(UV), 평균 사용시간(초)
- 이웃/피이웃/기타 방문 분포, 시간대별(00시~23시) 조회수 분포 (당일 vs 전일 vs 월평균)
- 성별·연령별(0~12세 ~ 60세+) 조회 분포, 모바일/PC 기기별 분포
- 유입 경로(도메인) 및 유입 검색어 상세, 게시물 조회수·공감·댓글 순위
- 네이버 블로그 전체 평균 및 상위 그룹(TOP) 비교 벤치마크
"""
import argparse
import datetime
import json
import random
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"

AGE_CODE_LABELS: Dict[str, str] = {
    "total": "전체",
    "01": "0-12세",
    "02": "13-18세",
    "03": "19-24세",
    "04": "25-29세",
    "05": "30-34세",
    "06": "35-39세",
    "07": "40-44세",
    "08": "45-49세",
    "09": "50-54세",
    "10": "55-59세",
    "11": "60세 이상",
}


def load_cookie_header(blog_id: str = "lifenknow") -> str:
    candidates = [
        DATA_DIR / f".ca_cookies_{blog_id}.json",
        DATA_DIR / ".ca_cookies_lifenknow.json",
        DATA_DIR / ".ca_cookies.json",
    ]
    for cpath in candidates:
        if cpath.is_file():
            try:
                raw = json.loads(cpath.read_text(encoding="utf-8"))
                if isinstance(raw, list):
                    hdr = "; ".join(
                        f"{c['name']}={c['value']}"
                        for c in raw
                        if isinstance(c, dict) and c.get("name") and c.get("value")
                    )
                    if hdr:
                        return hdr
                elif isinstance(raw, dict) and raw.get("cookie_header"):
                    return str(raw["cookie_header"])
            except Exception:
                pass
    # Fallback to get_cookie_header from collect_creator_advisor_trends
    try:
        sys.path.insert(0, str(BASE_DIR / "scripts"))
        from collect_creator_advisor_trends import get_cookie_header
        return get_cookie_header(prefer_cache=True, channel_id=blog_id)
    except Exception as e:
        raise RuntimeError(f"네이버 로그인 쿠키를 찾을 수 없습니다 ({blog_id}): {e}")


def fetch_stat_json(path: str, cookie_hdr: str, blog_id: str, params: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    url = f"https://blog.stat.naver.com/api/{path.lstrip('/')}"
    if params:
        qs = "&".join(f"{k}={v}" for k, v in params.items())
        url = f"{url}?{qs}&exclude="
    req = urllib.request.Request(
        url,
        headers={
            "Cookie": cookie_hdr,
            "User-Agent": (
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
            ),
            "Referer": f"https://blog.stat.naver.com/blog/stat/today?blogId={blog_id}",
            "Accept": "application/json, text/plain, */*",
        },
    )
    with urllib.request.urlopen(req, timeout=12) as resp:
        body = resp.read().decode("utf-8", errors="ignore")
        return json.loads(body)


def _extract_stat_item(resp: Dict[str, Any], data_id: str) -> Dict[str, Any]:
    items = (resp.get("result") or {}).get("statDataList") or []
    for it in items:
        if it.get("dataId") == data_id:
            return it.get("data") or {}
    return items[0].get("data") or {} if items else {}


def collect_naver_blog_stats(
    blog_id: str = "lifenknow",
    target_date: Optional[str] = None,
    human_pace: bool = False,
) -> Dict[str, Any]:
    if not target_date:
        target_date = datetime.date.today().strftime("%Y-%m-%d")
    elif len(target_date) == 8 and target_date.isdigit():
        target_date = f"{target_date[:4]}-{target_date[4:6]}-{target_date[6:8]}"

    cookie_hdr = load_cookie_header(blog_id)
    user_info = fetch_stat_json("blog/user-info", cookie_hdr, blog_id)
    actual_blog_id = user_info.get("blogId") or blog_id

    base_params = {"timeDimension": "DATE", "startDate": target_date}

    def _call(ep: str) -> Dict[str, Any]:
        if human_pace:
            time.sleep(random.uniform(0.6, 1.4))
        try:
            return fetch_stat_json(ep, cookie_hdr, actual_blog_id, base_params)
        except Exception as e:
            print(f"[WARN] {ep} 호출 실패: {e}", file=sys.stderr)
            return {}

    raw_visit_cv = _call("blog/visit/cv")
    raw_visit_uv = _call("blog/visit/uv")
    raw_daily_visit = _call("blog/daily/visit")
    raw_avg_dur = _call("blog/visit/averageDuration")
    raw_rank_cv = _call("blog/daily/rankCv")
    raw_ref_total = _call("blog/daily/referer/total")
    raw_ref_search = _call("blog/user/referer/search")
    raw_demo = _call("blog/daily/demo")
    raw_device_mo = _call("blog/user/device/mobile")
    raw_hour_cv = _call("blog/user/hour/cv")
    raw_upper = _call("blog/average/upperGroup")
    raw_rel_delta = _call("blog/user/relationDelta")
    raw_like = _call("blog/rank/likePc")
    raw_comment = _call("blog/rank/commentPc")

    # 1. 15-day series (CV, UV, Visit, Avg Duration, Relation Delta)
    cv_rows = _extract_stat_item(raw_visit_cv, "cv").get("rows") or {}
    uv_rows = _extract_stat_item(raw_visit_uv, "uv").get("rows") or {}
    visit_rows = _extract_stat_item(raw_daily_visit, "visit").get("rows") or {}
    dur_rows = _extract_stat_item(raw_avg_dur, "averageDuration").get("rows") or {}
    rel_rows = _extract_stat_item(raw_rel_delta, "relationDelta").get("rows") or {}

    dates_list: List[str] = cv_rows.get("date") or visit_rows.get("date") or []
    daily_series: List[Dict[str, Any]] = []
    for idx, d_str in enumerate(dates_list):
        cv_total = (cv_rows.get("total") or [])[idx] if idx < len(cv_rows.get("total") or []) else 0
        cv_friend = (cv_rows.get("friend") or [])[idx] if idx < len(cv_rows.get("friend") or []) else 0
        cv_follow = (cv_rows.get("follow") or [])[idx] if idx < len(cv_rows.get("follow") or []) else 0
        cv_etc = (cv_rows.get("etc") or [])[idx] if idx < len(cv_rows.get("etc") or []) else 0

        uv_total = (uv_rows.get("total") or [])[idx] if idx < len(uv_rows.get("total") or []) else 0
        v_cnt = (visit_rows.get("visit") or [])[idx] if idx < len(visit_rows.get("visit") or []) else 0
        dur_sec = (dur_rows.get("total") or [])[idx] if idx < len(dur_rows.get("total") or []) else 0.0
        n_add = (rel_rows.get("add") or [])[idx] if idx < len(rel_rows.get("add") or []) else 0
        n_del = (rel_rows.get("delete") or [])[idx] if idx < len(rel_rows.get("delete") or []) else 0

        daily_series.append({
            "date": d_str,
            "cv": int(cv_total or 0),
            "uv": int(uv_total or 0),
            "visit": int(v_cnt or 0),
            "avg_duration_sec": round(float(dur_sec or 0.0), 1),
            "cv_friend": int(cv_friend or 0),
            "cv_follow": int(cv_follow or 0),
            "cv_etc": int(cv_etc or 0),
            "neighbor_add": int(n_add or 0),
            "neighbor_delete": int(n_del or 0),
        })

    # 2. Target day summary & delta vs previous day
    today_summary = daily_series[0] if daily_series else {
        "date": target_date,
        "cv": 0,
        "uv": 0,
        "visit": 0,
        "avg_duration_sec": 0.0,
        "cv_friend": 0,
        "cv_follow": 0,
        "cv_etc": 0,
    }
    prev_summary = daily_series[1] if len(daily_series) > 1 else None
    sum_15d_cv = sum(item["cv"] for item in daily_series)
    sum_15d_uv = sum(item["uv"] for item in daily_series)
    sum_15d_visit = sum(item["visit"] for item in daily_series)
    avg_15d_dur = round(
        sum(item["avg_duration_sec"] for item in daily_series) / max(len(daily_series), 1), 1
    )

    # 3. Hourly CV distribution (00~23h)
    hour_rows = _extract_stat_item(raw_hour_cv, "hour").get("rows") or {}
    hours_list = hour_rows.get("date") or []
    hourly_series: List[Dict[str, Any]] = []
    for idx, h_str in enumerate(hours_list):
        h_cv = (hour_rows.get("cv") or [])[idx] if idx < len(hour_rows.get("cv") or []) else 0
        h_yest = (hour_rows.get("cv_yesterday") or [])[idx] if idx < len(hour_rows.get("cv_yesterday") or []) else 0
        hourly_series.append({
            "hour": f"{h_str}시",
            "cv": int(h_cv or 0),
            "cv_yesterday": int(h_yest or 0),
        })

    # 4. Post CV rankings (rankCv)
    rank_rows = _extract_stat_item(raw_rank_cv, "rankCv").get("rows") or {}
    r_titles = rank_rows.get("title") or []
    post_ranks: List[Dict[str, Any]] = []
    for idx, t_str in enumerate(r_titles):
        uri = (rank_rows.get("uri") or [])[idx] if idx < len(rank_rows.get("uri") or []) else ""
        if uri and not uri.startswith("http"):
            uri = f"https://blog.naver.com{uri}" if uri.startswith("/") else f"https://blog.naver.com/{uri}"
        post_ranks.append({
            "rank": int((rank_rows.get("rank") or [])[idx] if idx < len(rank_rows.get("rank") or []) else idx + 1),
            "title": t_str,
            "cv": int((rank_rows.get("cv") or [])[idx] if idx < len(rank_rows.get("cv") or []) else 0),
            "uri": uri,
            "created_at": (rank_rows.get("createDate") or [])[idx] if idx < len(rank_rows.get("createDate") or []) else "",
        })

    # 5. Referrer domains & search queries
    ref_rows = _extract_stat_item(raw_ref_total, "refererTotal").get("rows") or {}
    ref_domains: List[Dict[str, Any]] = []
    for idx, dom in enumerate(ref_rows.get("referrerDomain") or []):
        ref_domains.append({
            "domain": dom,
            "cv": int((ref_rows.get("cv") or [])[idx] if idx < len(ref_rows.get("cv") or []) else 0),
            "ratio_pct": round(float((ref_rows.get("cv_p") or [])[idx] if idx < len(ref_rows.get("cv_p") or []) else 0.0), 1),
            "is_search": ((ref_rows.get("referrerSearchEngine") or [])[idx] == "1") if idx < len(ref_rows.get("referrerSearchEngine") or []) else False,
        })

    sq_rows = _extract_stat_item(raw_ref_search, "refererSearch").get("rows") or {}
    search_queries: List[Dict[str, Any]] = []
    for idx, q_str in enumerate(sq_rows.get("searchQuery") or []):
        search_queries.append({
            "query": q_str,
            "cv": int((sq_rows.get("cv") or [])[idx] if idx < len(sq_rows.get("cv") or []) else 0),
            "ratio_pct": round(float((sq_rows.get("cv_p") or [])[idx] if idx < len(sq_rows.get("cv_p") or []) else 0.0), 1),
        })

    # 6. Demographic breakdown (Gender & Age)
    demo_rows = _extract_stat_item(raw_demo, "demo").get("rows") or {}
    ages = demo_rows.get("age") or []
    demographics: List[Dict[str, Any]] = []
    gender_summary = {"female_cv": 0, "female_pct": 0.0, "male_cv": 0, "male_pct": 0.0}
    for idx, a_code in enumerate(ages):
        f_cnt = int((demo_rows.get("f") or [])[idx] if idx < len(demo_rows.get("f") or []) else 0)
        m_cnt = int((demo_rows.get("m") or [])[idx] if idx < len(demo_rows.get("m") or []) else 0)
        f_pct = round(float((demo_rows.get("f_p") or [])[idx] if idx < len(demo_rows.get("f_p") or []) else 0.0), 1)
        m_pct = round(float((demo_rows.get("m_p") or [])[idx] if idx < len(demo_rows.get("m_p") or []) else 0.0), 1)
        if a_code == "total":
            gender_summary = {
                "female_cv": f_cnt,
                "female_pct": f_pct,
                "male_cv": m_cnt,
                "male_pct": m_pct,
            }
        else:
            demographics.append({
                "age_code": a_code,
                "age_group": AGE_CODE_LABELS.get(a_code, a_code),
                "female_cv": f_cnt,
                "female_pct": f_pct,
                "male_cv": m_cnt,
                "male_pct": m_pct,
                "total_cv": f_cnt + m_cnt,
                "total_pct": round(f_pct + m_pct, 1),
            })

    # 7. Device breakdown (Mobile vs PC)
    dev_rows = _extract_stat_item(raw_device_mo, "device").get("rows") or {}
    mo_cnt = int((dev_rows.get("mobile") or [0])[0]) if (dev_rows.get("mobile")) else 0
    pc_cnt = int((dev_rows.get("pc") or [0])[0]) if (dev_rows.get("pc")) else 0
    mo_pct = round(float((dev_rows.get("mobile_p") or [0.0])[0]), 1) if (dev_rows.get("mobile_p")) else 0.0
    pc_pct = round(float((dev_rows.get("pc_p") or [0.0])[0]), 1) if (dev_rows.get("pc_p")) else 0.0

    # 8. Upper group benchmark
    upper_val = (_extract_stat_item(raw_upper, "upperGroup").get("value")) or {}

    payload = {
        "blog_id": actual_blog_id,
        "target_date": target_date,
        "collected_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "today_summary": today_summary,
        "prev_day_summary": prev_summary,
        "period_15d_summary": {
            "days": len(daily_series),
            "total_cv": sum_15d_cv,
            "total_uv": sum_15d_uv,
            "total_visit": sum_15d_visit,
            "avg_duration_sec": avg_15d_dur,
        },
        "device_summary": {
            "mobile_cv": mo_cnt,
            "mobile_pct": mo_pct,
            "pc_cv": pc_cnt,
            "pc_pct": pc_pct,
        },
        "gender_summary": gender_summary,
        "demographics": demographics,
        "daily_series": daily_series,
        "hourly_series": hourly_series,
        "post_ranks": post_ranks,
        "referrer_domains": ref_domains,
        "search_queries": search_queries,
        "benchmark_upper_group": upper_val,
    }

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    d_compact = target_date.replace("-", "")
    out_json = DATA_DIR / f"naver_blog_stats_{actual_blog_id}_{d_compact}.json"
    out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[SAVED JSON] {out_json}")
    return payload


def main() -> int:
    parser = argparse.ArgumentParser(description="네이버 블로그 공식 통계(blog.stat.naver.com) 수집기")
    parser.add_argument("--blog-id", default="lifenknow", help="대상 블로그 ID (기본: lifenknow)")
    parser.add_argument("--date", default=None, help="조회 기준일 (YYYY-MM-DD 또는 콤마 구분 다중 날짜, 생략 시 오늘 실시간)")
    parser.add_argument("--fast", action="store_true", help="빠른 수집 모드")
    args = parser.parse_args()

    dates = [d.strip() for d in args.date.split(",") if d.strip()] if args.date else [None]
    for d in dates:
        collect_naver_blog_stats(blog_id=args.blog_id, target_date=d, human_pace=not args.fast)
    return 0


if __name__ == "__main__":
    sys.exit(main())
