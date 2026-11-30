#!/usr/bin/env python3
"""
네이버 블로그 공식 통계 (https://admin.blog.naver.com/<blog_id>/stat/today -> https://blog.stat.naver.com) 수집기
- 기본 동작: 사람이 실제 브라우저에서 통계 탭을 하나씩 클릭하며 읽는 것과 동일한 시간차(Human Pacing) 적용
  * 실제 프론트엔드(blog.stat.naver.com)와 동일한 캐시 버스터 `&_=<epoch_ms>_<rand5>` 및 탭별 실제 `Referer` 헤더 전송
  * 호출 간 1.5~3.8초 비균일(가우시안 지터) 대기
  * 메뉴/탭 전환 시 3.2~6.4초 화면 확인 휴지기
  * 4~5회 요청마다 3.5~6.8초 차트 독해(Reading Pause) 휴지기
  * 다중 날짜 이동 시 5.0~9.5초 캘린더 조작 대기, 다중 계정 전환 시 12.0~22.0초 휴지기
"""
import argparse
import datetime
import json
import random
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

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

# 각 API가 호출되는 실제 블로그 통계 화면의 탭 경로(Referer) 매핑
ENDPOINT_REFERER_PATHS: Dict[str, str] = {
    "blog/user-info": "/blog/stat/today",
    "blog/daily/visit": "/blog/daily/visit",
    "blog/daily/rankCv": "/blog/daily/rankCv",
    "blog/daily/referer/total": "/blog/daily/referer",
    "blog/daily/demo": "/blog/daily/demo",
    "blog/visit/cv": "/blog/visit/cv",
    "blog/visit/uv": "/blog/visit/uv",
    "blog/visit/averageDuration": "/blog/visit/averageDuration",
    "blog/user/referer/search": "/blog/user/referer/search",
    "blog/user/device/mobile": "/blog/user/device",
    "blog/user/hour/cv": "/blog/user/hour/cv",
    "blog/user/relationDelta": "/blog/user/relationDelta",
    "blog/average/upperGroup": "/blog/average/upperGroup",
    "blog/rank/likePc": "/blog/rank/like",
    "blog/rank/commentPc": "/blog/rank/comment",
}


def human_sleep(
    min_sec: float = 1.5,
    max_sec: float = 3.8,
    reason: str = "",
    enabled: bool = True,
) -> None:
    # 쿠키 기반 수집은 항상 시간차(Human Pacing) 강제 적용
    enabled = True
    mean = (min_sec + max_sec) / 2.0
    sigma = (max_sec - min_sec) / 3.2
    wait_s = random.gauss(mean, sigma)
    wait_s = max(min_sec, min(max_sec * 1.15, wait_s))
    if reason:
        print(f"[PACE] {reason} ({wait_s:.1f}초 대기)...", file=sys.stderr, flush=True)
    time.sleep(wait_s)


def load_cookie_header(blog_id: str = "lifenknow") -> str:
    ch_path = DATA_DIR / f".ca_cookies_{blog_id}.json"
    candidates = [ch_path]
    if blog_id == "lifenknow":
        candidates.append(DATA_DIR / ".ca_cookies.json")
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
    try:
        sys.path.insert(0, str(BASE_DIR / "scripts"))
        from collect_creator_advisor_trends import get_cookie_header
        return get_cookie_header(prefer_cache=True, channel_id=blog_id)
    except Exception as e:
        raise RuntimeError(
            f"블로그 '{blog_id}'의 전용 네이버 로그인 쿠키(.ca_cookies_{blog_id}.json)가 아직 등록되지 않았습니다. "
            f"[날짜별 미수집 · 재수집] 화면의 '블로그별 로그인 쿠키 연동'에서 Chrome 멀티 프로필 동기화 또는 쿠키(NID_AUT / NID_SES) 등록을 진행해 주세요."
        )


def fetch_stat_json(
    path: str,
    cookie_hdr: str,
    blog_id: str,
    params: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    clean_path = path.lstrip("/")
    url = f"https://blog.stat.naver.com/api/{clean_path}"
    if params:
        qs = "&".join(f"{k}={v}" for k, v in params.items())
        # 실제 blog.stat.naver.com JS 번들(app.81aee6347f6846ae271a.js)과 동일한 쿼리 포맷:
        # ?timeDimension=...&startDate=...&exclude=&_=<epoch_ms>_<Math.ceil(1e5*Math.random())>
        ts_ms = int(time.time() * 1000)
        rand_num = random.randint(10000, 99999)
        url = f"{url}?{qs}&exclude=&_={ts_ms}_{rand_num}"

    ref_subpath = ENDPOINT_REFERER_PATHS.get(clean_path, "/blog/stat/today")
    referer_url = f"https://blog.stat.naver.com{ref_subpath}?blogId={blog_id}"

    req = urllib.request.Request(
        url,
        headers={
            "Cookie": cookie_hdr,
            "User-Agent": (
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
            ),
            "Referer": referer_url,
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "ko-KR,ko;q=0.9,en-US;q=0.8,en;q=0.7",
            "Sec-Fetch-Dest": "empty",
            "Sec-Fetch-Mode": "cors",
            "Sec-Fetch-Site": "same-origin",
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


def find_missing_blog_stat_dates(blog_id: str = "lifenknow", max_lookback_days: int = 7) -> List[str]:
    today = datetime.date.today()
    missing: List[str] = []
    for offset in range(max_lookback_days, 0, -1):
        d_obj = today - datetime.timedelta(days=offset)
        d_compact = d_obj.strftime("%Y%m%d")
        json_file = DATA_DIR / f"naver_blog_stats_{blog_id}_{d_compact}.json"
        if not json_file.exists():
            missing.append(d_obj.strftime("%Y-%m-%d"))
    return missing


def collect_naver_blog_stats(
    blog_id: str = "lifenknow",
    target_date: Optional[str] = None,
    human_pace: bool = True,
    delay_range: Tuple[float, float] = (1.5, 3.6),
) -> Dict[str, Any]:
    yesterday_str = (datetime.date.today() - datetime.timedelta(days=1)).strftime("%Y-%m-%d")
    today_str = datetime.date.today().strftime("%Y-%m-%d")
    if not target_date:
        target_date = yesterday_str
    elif len(target_date) == 8 and target_date.isdigit():
        target_date = f"{target_date[:4]}-{target_date[4:6]}-{target_date[6:8]}"

    if target_date >= today_str:
        print(
            f"[INFO] 오늘({today_str}) 통계는 내일 오전에 집계·생성되므로 최신 마감일인 어제({yesterday_str}) 기준으로 수집합니다.",
            file=sys.stderr,
            flush=True,
        )
        target_date = yesterday_str

    cookie_hdr = load_cookie_header(blog_id)
    print(f"[INFO] [{blog_id}] 네이버 블로그 통계 페이지 진입 중 (기준일: {target_date})...", file=sys.stderr, flush=True)
    user_info = fetch_stat_json("blog/user-info", cookie_hdr, blog_id)
    actual_blog_id = user_info.get("blogId") or blog_id
    human_sleep(1.8, 3.4, reason="통계 초기 화면 로딩 및 요약 확인", enabled=human_pace)

    base_params = {"timeDimension": "DATE", "startDate": target_date}
    call_counter = 0

    def _call(ep: str, label: str = "", menu_transition: bool = False) -> Dict[str, Any]:
        nonlocal call_counter
        call_counter += 1
        if menu_transition:
            human_sleep(3.0, 5.6, reason=f"메뉴 탭 이동 ({label or ep})", enabled=human_pace)
        elif call_counter % 4 == 0:
            human_sleep(3.2, 6.0, reason=f"통계 차트 및 수치 확인 ({label or ep})", enabled=human_pace)
        else:
            human_sleep(delay_range[0], delay_range[1], reason=f"{label or ep} 탭 조회", enabled=human_pace)
        try:
            return fetch_stat_json(ep, cookie_hdr, actual_blog_id, base_params)
        except Exception as e:
            print(f"[WARN] {ep} 호출 실패: {e}", file=sys.stderr, flush=True)
            return {}

    # 1) 일간 현황 탭 (방문횟수, 게시물 조회 순위, 유입경로, 성별·연령)
    raw_daily_visit = _call("blog/daily/visit", label="일간 현황 > 방문 분석")
    raw_rank_cv = _call("blog/daily/rankCv", label="일간 현황 > 조회수 순위")
    raw_ref_total = _call("blog/daily/referer/total", label="일간 현황 > 유입경로")
    raw_demo = _call("blog/daily/demo", label="일간 현황 > 성별·연령 분포")

    # 2) 방문 분석 탭 (조회수 CV, 순방문자수 UV, 평균 사용시간)
    raw_visit_cv = _call("blog/visit/cv", label="방문 분석 > 조회수(CV)", menu_transition=True)
    raw_visit_uv = _call("blog/visit/uv", label="방문 분석 > 순방문자수(UV)")
    raw_avg_dur = _call("blog/visit/averageDuration", label="방문 분석 > 평균 사용시간")

    # 3) 사용자 분석 탭 (검색어 유입 상세, 기기별 분포, 시간대별 조회수, 이웃 증감)
    raw_ref_search = _call("blog/user/referer/search", label="사용자 분석 > 검색 유입어", menu_transition=True)
    raw_device_mo = _call("blog/user/device/mobile", label="사용자 분석 > 모바일/PC 기기 분포")
    raw_hour_cv = _call("blog/user/hour/cv", label="사용자 분석 > 시간대별(0~23시) 조회수")
    raw_rel_delta = _call("blog/user/relationDelta", label="사용자 분석 > 이웃 증감 추이")

    # 4) 순위 & 블로그 평균 비교 탭
    raw_upper = _call("blog/average/upperGroup", label="블로그 평균 > 상위 그룹 비교", menu_transition=True)
    raw_like = _call("blog/rank/likePc", label="순위 > 공감 순위")
    raw_comment = _call("blog/rank/commentPc", label="순위 > 댓글 순위")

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
        "human_paced": human_pace,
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
    print(f"[SAVED JSON] {out_json}", flush=True)
    return payload


def main() -> int:
    parser = argparse.ArgumentParser(description="네이버 블로그 공식 통계(blog.stat.naver.com) 수집기 (Human Pacing 기본 적용)")
    parser.add_argument("--blog-id", default="lifenknow", help="대상 블로그 ID 또는 all (기본: lifenknow)")
    parser.add_argument("--date", default=None, help="조회 기준일 (YYYY-MM-DD 또는 콤마 구분 다중 날짜, 생략 시 오늘 실시간)")
    parser.add_argument("--backfill", action="store_true", help="최근 누락된 날짜들을 자동으로 찾아서 순차 수집 (기본 최근 7일)")
    parser.add_argument("--backfill-days", type=int, default=7, help="--backfill 시 확인할 최근 일수 (기본 7일)")
    parser.add_argument("--fast", action="store_true", help="Human Pacing을 끄고 빠르게 수집 (기본값: 꺼짐 — 사람 속도 유지)")
    parser.add_argument("--delay-min", type=float, default=1.5, help="요청 간 최소 대기 시간(초, 기본 1.5)")
    parser.add_argument("--delay-max", type=float, default=3.6, help="요청 간 최대 대기 시간(초, 기본 3.6)")
    args = parser.parse_args()

    human_pace = True  # 쿠키 기반 수집은 항상 사람 속도(Human Pacing) 시간차 강제 적용

    if args.blog_id.strip().lower() == "all":
        cached_ch = [
            p.stem.replace(".ca_cookies_", "")
            for p in sorted(DATA_DIR.glob(".ca_cookies_*.json"))
            if p.stem.replace(".ca_cookies_", "")
        ]
        blog_list = cached_ch if cached_ch else ["lifenknow"]
    else:
        blog_list = [b.strip() for b in args.blog_id.split(",") if b.strip()]

    exit_code = 0
    success_count = 0
    for b_idx, b_id in enumerate(blog_list):
        if b_idx > 0 and human_pace:
            human_sleep(12.0, 22.0, reason=f"블로그 계정 전환 휴지기 ({blog_list[b_idx - 1]} -> {b_id})", enabled=True)

        if args.date:
            dates: List[Optional[str]] = [d.strip() for d in args.date.split(",") if d.strip()]
        elif args.backfill:
            missing = find_missing_blog_stat_dates(b_id, max_lookback_days=args.backfill_days)
            dates = missing if missing else [(datetime.date.today() - datetime.timedelta(days=1)).strftime("%Y-%m-%d")]
        else:
            dates = [None]

        for d_idx, d in enumerate(dates):
            if d_idx > 0 and human_pace:
                human_sleep(5.0, 9.5, reason=f"캘린더 기준일 변경 ({d})", enabled=True)
            try:
                collect_naver_blog_stats(
                    blog_id=b_id,
                    target_date=d,
                    human_pace=human_pace,
                    delay_range=(args.delay_min, args.delay_max),
                )
                success_count += 1
            except Exception as e:
                print(f"[ERROR] [{b_id}] 기준일 {d or 'D-1'} 블로그 공식 통계 수집 실패 (다음 작업 계속 진행): {e}", file=sys.stderr, flush=True)
                exit_code = 1
                continue
    return 0 if success_count > 0 else exit_code


if __name__ == "__main__":
    sys.exit(main())
