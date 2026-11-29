"""
blogAnalizer — 네이버 블로그 데이터 수집 & 통계 통합 백엔드 (FastAPI)
- 네이버 블로그 공식 통계 (blog.stat.naver.com) 수집 및 조회
- 네이버 크리에이터 어드바이저 (내 채널 성과 & 전체 32개 주제 유입 트렌드) 수집 및 조회
- 다중 블로그(3개+) 계정 등록 및 블로그별 네이버 로그인 쿠키 연동/동기화
- 발행 콘텐츠(posts/) 레지스트리 및 수집 원본 파일(data/*.json, *.md) 탐색
"""
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse, parse_qs
import xml.etree.ElementTree as ET
import re
import httpx
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from database import (
    init_db,
    upsert_saved_blog,
    list_saved_blogs,
    delete_saved_blog,
    set_primary_saved_blog,
)

app = FastAPI(
    title="blogAnalizer Data Collection API",
    version="6.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

init_db()


def extract_clean_blog_id(blog_input: str) -> str:
    raw = (blog_input or "").strip()
    if not raw:
        return ""
    if "://" in raw or "/" in raw or "." in raw:
        if not raw.startswith("http"):
            raw = "https://" + raw
        parsed = urlparse(raw)
        qs = parse_qs(parsed.query)
        if qs.get("blogId"):
            return qs["blogId"][0].strip()
        parts = [p for p in parsed.path.split("/") if p]
        if parts and parts[0] not in ("PostView.naver", "PostList.naver"):
            return parts[0].strip()
    return re.sub(r"[^A-Za-z0-9_-]", "", raw)


async def fetch_live_blog_rss_info(blog_input: str) -> Dict[str, Any]:
    bid = extract_clean_blog_id(blog_input)
    rss_url = f"https://rss.blog.naver.com/{bid}.xml"
    blog_title = f"{bid}의 블로그"
    nickname = bid
    category = "네이버 블로그"
    try:
        async with httpx.AsyncClient(timeout=6.0, follow_redirects=True) as client:
            resp = await client.get(rss_url)
            if resp.status_code == 200 and "<rss" in resp.text:
                root = ET.fromstring(resp.text)
                ch = root.find("channel")
                if ch is not None:
                    t_el = ch.find("title")
                    if t_el is not None and t_el.text:
                        blog_title = t_el.text.strip()
                    item_el = ch.find("item")
                    if item_el is not None:
                        auth_el = item_el.find("author")
                        if auth_el is not None and auth_el.text:
                            nickname = auth_el.text.strip()
                        cat_el = item_el.find("category")
                        if cat_el is not None and cat_el.text:
                            category = cat_el.text.strip()
    except Exception:
        pass
    return {
        "blog_id": bid,
        "blog_title": blog_title,
        "nickname": nickname,
        "category": category,
    }


@app.get("/api/health")
async def health():
    return {"status": "ok", "service": "blogAnalizer Data Collection Backend"}


class SavedBlogAddRequest(BaseModel):
    blog_input: str
    memo: Optional[str] = ""
    is_primary: bool = True


class SavedBlogIdRequest(BaseModel):
    blog_id: str


@app.post("/api/blogs/list")
async def api_blogs_list():
    return {"blogs": list_saved_blogs()}


@app.post("/api/blogs/save")
async def api_blogs_save(req: SavedBlogAddRequest):
    bid = extract_clean_blog_id(req.blog_input)
    if not bid:
        raise HTTPException(status_code=400, detail="유효한 네이버 블로그 ID 또는 주소를 입력해 주세요.")
    rss_info = await fetch_live_blog_rss_info(bid)
    blogs = upsert_saved_blog(
        blog_id=rss_info["blog_id"] or bid,
        blog_title=rss_info["blog_title"],
        nickname=rss_info["nickname"],
        category=rss_info["category"],
        is_primary=req.is_primary,
        memo=req.memo or "",
    )
    return {"blogs": blogs, "saved_blog_id": rss_info["blog_id"] or bid}


@app.post("/api/blogs/delete")
async def api_blogs_delete(req: SavedBlogIdRequest):
    return {"blogs": delete_saved_blog(req.blog_id)}


@app.post("/api/blogs/primary")
async def api_blogs_primary(req: SavedBlogIdRequest):
    return {"blogs": set_primary_saved_blog(req.blog_id)}


# =====================================================================
# 통합 데이터 수집 & 발행 콘텐츠 포털 API (구 8001번 web-dashboard 통합)
# =====================================================================
from pathlib import Path
from datetime import date, datetime, timedelta
import json
import re
import subprocess
import sys
import threading

PROJECT_ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_REPO_DIR = PROJECT_ROOT_DIR / "data"
POSTS_DASHBOARD_JSON = DATA_REPO_DIR / "posts_dashboard.json"

_COLLECTION_LOCK = threading.Lock()
_COLLECTION_STATE: Dict[str, Any] = {
    "running": False,
    "target": "",
    "dates": [],
    "channel_id": "",
    "started_at": None,
    "finished_at": None,
    "status": "idle",
    "logs": [],
    "saved_files": [],
    "error": None,
}


class AnalyticsFileRequest(BaseModel):
    name: str


class AnalyticsCollectRequest(BaseModel):
    target: str = "both"  # "channel_stats" | "trends" | "both"
    dates: List[str] = Field(default_factory=list)  # ["2026-11-28", "2026-11-26"]
    channel_id: str = "lifenknow"
    fast: bool = False  # 기본값 False: AI/봇처럼 보이지 않도록 항상 사람 속도(Human Pacing)로 시간차를 두고 수집


def _normalize_trends_obj(raw_t: Dict[str, Any], file_name: str) -> Dict[str, Any]:
    raw_demo = raw_t.get("demo_queries") or raw_t.get("demographic_queries") or {}
    norm_demo = {}
    for dk, dv in raw_demo.items():
        if isinstance(dv, dict):
            lbl = dv.get("label") or dk
            norm_demo[f"{lbl} ({dk})"] = dv.get("queries") or []
        elif isinstance(dv, list):
            norm_demo[dk] = dv

    comp_list = raw_t.get("category_comparison") or []
    inflow_ranks = list(raw_t.get("category_inflow_ranks") or [])
    rank_source = "category-inflow-ranks (검색유입 순위 API)"
    if not inflow_ranks and comp_list:
        sorted_comp = sorted(comp_list, key=lambda r: -(r.get("cv_index") or 0))
        inflow_ranks = [r.get("category") for r in sorted_comp if r.get("category")]
        rank_source = "category-comparison (조회수 지수 순위 복원)"

    raw_date = str(raw_t.get("target_date") or "")
    m_date = re.search(r"(\d{4})\D+(\d{1,2})\D+(\d{1,2})", raw_date)
    clean_date = (
        f"{int(m_date.group(1)):04d}-{int(m_date.group(2)):02d}-{int(m_date.group(3)):02d}"
        if m_date
        else raw_date
    )

    return {
        "file_name": file_name,
        "target_date": clean_date,
        "channel_id": raw_t.get("channel_id"),
        "collected_at": raw_t.get("collected_at"),
        "interest_categories": raw_t.get("interest_categories", []),
        "category_inflow_ranks": inflow_ranks,
        "category_rank_source": rank_source,
        "category_comparison": comp_list,
        "main_inflow_referrer_domains": raw_t.get("main_inflow_referrer_domains") or [],
        "main_inflow_contents": (raw_t.get("main_inflow_contents") or [])[:20],
        "category_queries": raw_t.get("category_queries") or {},
        "demographic_queries": norm_demo,
    }


def _compute_date_coverage(
    collected_channel_dates: Dict[str, List[str]],
    collected_trend_dates: List[str],
    lookback_days: int = 30,
) -> Dict[str, Any]:
    today_d = date.today()
    recent_dates: List[str] = [
        (today_d - timedelta(days=offset)).strftime("%Y-%m-%d")
        for offset in range(1, lookback_days + 1)
    ]
    trend_set = set(collected_trend_dates)
    missing_trends = [d for d in recent_dates if d not in trend_set]

    missing_by_channel: Dict[str, List[str]] = {}
    saved_blog_rows = list_saved_blogs()
    saved_ids = [r["blog_id"] for r in saved_blog_rows if r.get("blog_id")]
    post_dir_ids = [
        p.name for p in (PROJECT_ROOT_DIR / "posts").iterdir()
        if p.is_dir() and not p.name.startswith(".")
    ] if (PROJECT_ROOT_DIR / "posts").is_dir() else []
    ordered_channels: List[str] = []
    for cid in saved_ids + post_dir_ids + list(collected_channel_dates.keys()) + ["lifenknow"]:
        if cid and cid not in ordered_channels:
            ordered_channels.append(cid)
    all_channels = ordered_channels
    for ch in all_channels:
        c_set = set(collected_channel_dates.get(ch, []))
        missing_by_channel[ch] = [d for d in recent_dates if d not in c_set]

    calendar_rows: List[Dict[str, Any]] = []
    for d in recent_dates:
        ch_status = {
            ch: (d in set(collected_channel_dates.get(ch, [])))
            for ch in all_channels
        }
        calendar_rows.append({
            "date": d,
            "trends_collected": d in trend_set,
            "channels_collected": ch_status,
        })

    return {
        "lookback_days": lookback_days,
        "latest_target_date": recent_dates[0] if recent_dates else "",
        "recent_dates": recent_dates,
        "available_channels": all_channels,
        "collected_trend_dates": sorted(trend_set, reverse=True),
        "missing_trend_dates": missing_trends,
        "collected_channel_dates": {
            ch: sorted(set(dts), reverse=True)
            for ch, dts in collected_channel_dates.items()
        },
        "missing_channel_dates": missing_by_channel,
        "calendar_rows": calendar_rows,
    }


def _build_unified_analytics_payload() -> Dict[str, Any]:
    files: List[Dict[str, Any]] = []
    channel_stats_by_channel: Dict[str, Any] = {}
    channel_stats_list: List[Dict[str, Any]] = []
    blog_stats_list: List[Dict[str, Any]] = []
    trends_list: List[Dict[str, Any]] = []
    collected_channel_dates: Dict[str, List[str]] = {}
    collected_blog_stat_dates: Dict[str, List[str]] = {}
    collected_trend_dates: List[str] = []
    latest_channel_stats = None
    latest_blog_stats = None
    latest_trends = None
    latest_serp = None
    latest_mate = None

    if DATA_REPO_DIR.is_dir():
        # Detect cached cookie channels as well
        for cp in DATA_REPO_DIR.glob(".ca_cookies_*.json"):
            ch_name = cp.stem.replace(".ca_cookies_", "").strip()
            if ch_name:
                collected_channel_dates.setdefault(ch_name, [])

        for p in sorted(DATA_REPO_DIR.iterdir(), reverse=True):
            if (
                not p.is_file()
                or p.name.startswith(".")
                or p.name == "posts_dashboard.json"
                or not p.name.endswith((".json", ".md"))
            ):
                continue
            category = "other"
            if p.name.startswith("creator_advisor_channel_stats_"):
                category = "channel_stats"
            elif p.name.startswith("naver_blog_stats_"):
                category = "blog_stats"
            elif p.name.startswith("creator_advisor_trends_"):
                category = "trends"
            elif p.name.startswith("serp_analysis_"):
                category = "serp"
            elif p.name.startswith("naver_mate_"):
                category = "mate"
            elif p.name == "DATA_GUIDE_AND_SCHEMA.md":
                category = "guide"

            files.append({
                "name": p.name,
                "category": category,
                "format": "json" if p.name.endswith(".json") else "md",
                "size": p.stat().st_size,
            })

            if category == "channel_stats" and p.name.endswith(".json"):
                try:
                    cs_obj = json.loads(p.read_text(encoding="utf-8"))
                    cs_obj["_file_name"] = p.name
                    cid = cs_obj.get("channel_id") or "lifenknow"
                    d_str = cs_obj.get("date") or ""
                    if d_str:
                        collected_channel_dates.setdefault(cid, []).append(d_str)
                    channel_stats_list.append({
                        "file_name": p.name,
                        "channel_id": cid,
                        "date": d_str,
                        "data": cs_obj,
                    })
                    if cid not in channel_stats_by_channel:
                        channel_stats_by_channel[cid] = cs_obj
                    if latest_channel_stats is None:
                        latest_channel_stats = cs_obj
                except Exception:
                    pass

            elif category == "blog_stats" and p.name.endswith(".json"):
                try:
                    bs_obj = json.loads(p.read_text(encoding="utf-8"))
                    bs_obj["_file_name"] = p.name
                    bid = bs_obj.get("blog_id") or "lifenknow"
                    d_str = bs_obj.get("target_date") or ""
                    if d_str:
                        collected_blog_stat_dates.setdefault(bid, []).append(d_str)
                    blog_stats_list.append({
                        "file_name": p.name,
                        "blog_id": bid,
                        "target_date": d_str,
                        "data": bs_obj,
                    })
                    if latest_blog_stats is None:
                        latest_blog_stats = bs_obj
                except Exception:
                    pass

            elif category == "trends" and p.name.endswith(".json"):
                try:
                    raw_t = json.loads(p.read_text(encoding="utf-8"))
                    t_summary = _normalize_trends_obj(raw_t, p.name)
                    t_date = t_summary.get("target_date") or ""
                    if t_date:
                        collected_trend_dates.append(t_date)
                    trends_list.append({
                        "file_name": p.name,
                        "target_date": t_date,
                        "channel_id": raw_t.get("channel_id"),
                        "data": t_summary,
                    })
                    if latest_trends is None:
                        latest_trends = t_summary
                except Exception:
                    pass

            elif category == "serp" and p.name.endswith(".json") and latest_serp is None:
                try:
                    latest_serp = json.loads(p.read_text(encoding="utf-8"))
                    latest_serp["_file_name"] = p.name
                except Exception:
                    pass

            elif category == "mate" and p.name.endswith(".json") and latest_mate is None:
                try:
                    latest_mate = json.loads(p.read_text(encoding="utf-8"))
                    latest_mate["_file_name"] = p.name
                except Exception:
                    pass

    # Compute rank change vs previous available trend snapshot for each date
    for idx, t_entry in enumerate(trends_list):
        curr_data = t_entry.get("data") or {}
        curr_ranks: List[str] = curr_data.get("category_inflow_ranks") or []
        prev_ranks: List[str] = (
            (trends_list[idx + 1].get("data") or {}).get("category_inflow_ranks") or []
            if idx + 1 < len(trends_list)
            else []
        )
        prev_date = (
            trends_list[idx + 1].get("target_date")
            if idx + 1 < len(trends_list)
            else None
        )
        prev_pos_map = {c: p_i + 1 for p_i, c in enumerate(prev_ranks)}
        comp_map = {
            r.get("category"): r
            for r in (curr_data.get("category_comparison") or [])
            if r.get("category")
        }
        prev_comp_list = (
            (trends_list[idx + 1].get("data") or {}).get("category_comparison") or []
            if idx + 1 < len(trends_list)
            else []
        )
        prev_comp_map = {
            r.get("category"): r
            for r in prev_comp_list
            if r.get("category")
        }
        detailed_ranks = []
        changed_cnt = 0
        for r_i, c_name in enumerate(curr_ranks):
            curr_pos = r_i + 1
            prev_pos = prev_pos_map.get(c_name)
            rank_diff = (prev_pos - curr_pos) if prev_pos is not None else 0
            if rank_diff != 0:
                changed_cnt += 1
            c_comp = comp_map.get(c_name) or {}
            p_comp = prev_comp_map.get(c_name) or {}
            cv_idx = c_comp.get("cv_index")
            prev_cv_idx = p_comp.get("cv_index")
            cv_diff = (cv_idx - prev_cv_idx) if (cv_idx is not None and prev_cv_idx is not None) else None
            dur_ms = c_comp.get("duration_ms") or 0
            detailed_ranks.append({
                "rank": curr_pos,
                "category": c_name,
                "group": c_comp.get("group") or "",
                "prev_rank": prev_pos,
                "rank_change": rank_diff,
                "cv_index": cv_idx,
                "cv_index_change": cv_diff,
                "avg_duration_sec": round(dur_ms / 1000.0, 1) if dur_ms else None,
            })
        curr_data["category_ranks_detail"] = detailed_ranks
        curr_data["compared_prev_date"] = prev_date
        curr_data["changed_category_count"] = changed_cnt

    coverage = _compute_date_coverage(collected_channel_dates, collected_trend_dates, lookback_days=30)

    today_str = date.today().strftime("%Y-%m-%d")
    d1_recent_dates: List[str] = coverage["recent_dates"]  # D-1 (yesterday) down to D-30
    missing_blog_stats_by_blog: Dict[str, List[str]] = {}
    for ch in coverage["available_channels"]:
        b_set = set(collected_blog_stat_dates.get(ch, []))
        missing_blog_stats_by_blog[ch] = [d for d in d1_recent_dates if d not in b_set]
    coverage["collected_blog_stat_dates"] = {
        ch: sorted(set(dts), reverse=True)
        for ch, dts in collected_blog_stat_dates.items()
    }
    coverage["missing_blog_stat_dates"] = missing_blog_stats_by_blog
    coverage["today_date"] = today_str

    all_chs = coverage["available_channels"]
    trend_set = set(collected_trend_dates)
    full_matrix: List[Dict[str, Any]] = []
    for d in d1_recent_dates:
        full_matrix.append({
            "date": d,
            "is_today": False,
            "trends_collected": (d in trend_set),
            "channels_collected": {
                ch: (d in set(collected_channel_dates.get(ch, [])))
                for ch in all_chs
            },
            "blog_stats_collected": {
                ch: (d in set(collected_blog_stat_dates.get(ch, [])))
                for ch in all_chs
            },
        })
    coverage["calendar_rows"] = full_matrix

    cookie_status: Dict[str, Any] = {}
    for ch in coverage["available_channels"]:
        c_file = DATA_REPO_DIR / f".ca_cookies_{ch}.json"
        has_cookie = False
        updated_at = None
        if c_file.is_file():
            try:
                raw_c = json.loads(c_file.read_text(encoding="utf-8"))
                if isinstance(raw_c, list) and any(c.get("name") == "NID_AUT" and c.get("value") for c in raw_c):
                    has_cookie = True
                elif isinstance(raw_c, dict) and "NID_AUT=" in str(raw_c.get("cookie_header", "")):
                    has_cookie = True
                updated_at = datetime.fromtimestamp(c_file.stat().st_mtime).strftime("%Y-%m-%d %H:%M")
            except Exception:
                pass
        cookie_status[ch] = {
            "has_cookie": has_cookie,
            "cookie_file": c_file.name if has_cookie else None,
            "updated_at": updated_at,
        }
    coverage["cookie_status"] = cookie_status

    return {
        "files": files,
        "saved_blogs": list_saved_blogs(),
        "cookie_status": cookie_status,
        "latest_channel_stats": latest_channel_stats,
        "channel_stats_by_channel": channel_stats_by_channel,
        "channel_stats_snapshots": channel_stats_list,
        "latest_blog_stats": latest_blog_stats,
        "blog_stats_snapshots": blog_stats_list,
        "latest_trends": latest_trends,
        "trends_snapshots": trends_list,
        "latest_serp": latest_serp,
        "latest_mate": latest_mate,
        "date_coverage": coverage,
        "collection_state": _COLLECTION_STATE,
    }


def _run_collection_worker(target: str, clean_dates: List[str], channel_id: str, fast: bool) -> None:
    global _COLLECTION_STATE
    date_arg = ",".join(clean_dates)
    scripts_to_run = []
    if target in ("blog_stats", "all"):
        cmd = [
            sys.executable,
            str(PROJECT_ROOT_DIR / "scripts" / "collect_naver_blog_stats.py"),
            "--blog-id",
            channel_id,
            "--date",
            date_arg,
        ]
        if fast:
            cmd.append("--fast")
        scripts_to_run.append(("네이버 블로그 공식 통계 (stat/today)", cmd))

    if target in ("channel_stats", "both", "all"):
        cmd = [
            sys.executable,
            str(PROJECT_ROOT_DIR / "scripts" / "collect_creator_advisor_channel_stats.py"),
            "--channel-id",
            channel_id,
            "--date",
            date_arg,
        ]
        if fast:
            cmd.append("--fast")
        scripts_to_run.append(("내 채널 유입·조회 성과", cmd))

    if target in ("trends", "both", "all"):
        cmd = [
            sys.executable,
            str(PROJECT_ROOT_DIR / "scripts" / "collect_creator_advisor_trends.py"),
            "--date",
            date_arg,
        ]
        if fast:
            cmd.append("--fast")
        scripts_to_run.append(("네이버 전체 유입 트렌드", cmd))

    saved_files: List[str] = []
    logs: List[str] = []
    has_error = False
    success_services = 0
    err_msg = None
    service_results: List[Dict[str, Any]] = [
        {"service": label, "status": "pending", "message": "대기 중"}
        for label, _ in scripts_to_run
    ]
    _COLLECTION_STATE["service_results"] = list(service_results)

    import random, time
    for s_idx, (label, cmd) in enumerate(scripts_to_run):
        if s_idx > 0 and not fast:
            pause_s = random.uniform(4.5, 8.5)
            logs.append(f"[PACE] 앞선 작업 완료 후 다음 서비스({label})로 독립 이동하기 전 {pause_s:.1f}초 자연 대기...")
            _COLLECTION_STATE["logs"] = list(logs)
            time.sleep(pause_s)
        pace_label = "사람 속도(Human Pacing · 비균일 시간차)" if not fast else "빠른 수집(--fast)"
        service_results[s_idx] = {"service": label, "status": "running", "message": "수집 진행 중"}
        _COLLECTION_STATE["service_results"] = list(service_results)
        logs.append(f"▶ [{s_idx + 1}/{len(scripts_to_run)}] [{label}] 독립 수집 시작 (기준일: {date_arg} · 모드: {pace_label})...")
        _COLLECTION_STATE["logs"] = list(logs)
        try:
            proc = subprocess.Popen(
                cmd,
                cwd=str(PROJECT_ROOT_DIR),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
            )
            assert proc.stdout is not None
            for raw_line in proc.stdout:
                line_s = raw_line.strip()
                if not line_s:
                    continue
                if "[SAVED JSON]" in line_s or "[SAVED MARKDOWN]" in line_s:
                    saved_files.append(line_s)
                    logs.append(line_s)
                    _COLLECTION_STATE["saved_files"] = list(saved_files)
                    _COLLECTION_STATE["logs"] = list(logs)
                elif any(tag in line_s for tag in ("[INFO]", "[WARN]", "[ERROR]", "[PACE]")):
                    logs.append(line_s)
                    _COLLECTION_STATE["logs"] = list(logs)
            ret = proc.wait(timeout=1800)
            if ret != 0:
                has_error = True
                err_msg = f"{label} 수집 실패 (코드 {ret})"
                service_results[s_idx] = {"service": label, "status": "failed", "message": f"실패 (다음 서비스 계속 진행)"}
                logs.append(f"⚠️ [{label}] 실패 (코드 {ret}) — 중단하지 않고 다음 수집 서비스를 계속 실행합니다.")
            else:
                success_services += 1
                service_results[s_idx] = {"service": label, "status": "completed", "message": "수집 완료"}
                logs.append(f"✅ [{label}] 수집 완료 ({date_arg})")
        except Exception as e:
            has_error = True
            err_msg = str(e)
            service_results[s_idx] = {"service": label, "status": "failed", "message": f"오류: {e}"}
            logs.append(f"⚠️ [{label}] 실행 오류 ({e}) — 중단하지 않고 다음 수집 서비스를 계속 실행합니다.")
        _COLLECTION_STATE["service_results"] = list(service_results)
        _COLLECTION_STATE["logs"] = list(logs)
        _COLLECTION_STATE["saved_files"] = list(saved_files)

    _COLLECTION_STATE["running"] = False
    _COLLECTION_STATE["finished_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    if not has_error:
        _COLLECTION_STATE["status"] = "completed"
    elif success_services > 0:
        _COLLECTION_STATE["status"] = "partial"
    else:
        _COLLECTION_STATE["status"] = "error"
    _COLLECTION_STATE["error"] = err_msg


@app.post("/api/analytics/collect")
async def api_trigger_analytics_collect(req: AnalyticsCollectRequest):
    global _COLLECTION_STATE
    clean_dates = []
    for d in req.dates:
        ds = (d or "").strip()
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", ds):
            clean_dates.append(ds)
        elif re.fullmatch(r"\d{8}", ds):
            clean_dates.append(f"{ds[:4]}-{ds[4:6]}-{ds[6:8]}")
    today_str = date.today().strftime("%Y-%m-%d")
    clean_dates = [d for d in clean_dates if d < today_str]
    if not clean_dates:
        raise HTTPException(
            status_code=400,
            detail=f"오늘({today_str}) 통계는 내일 오전에 생성됩니다. 어제(D-1) 이전의 날짜를 선택해 주세요.",
        )

    target = req.target if req.target in ("blog_stats", "channel_stats", "trends", "both", "all") else "both"
    channel_id = (req.channel_id or "lifenknow").strip() or "lifenknow"

    with _COLLECTION_LOCK:
        if _COLLECTION_STATE.get("running"):
            return {
                "started": False,
                "message": "이미 크리에이터 어드바이저 데이터 수집이 진행 중입니다.",
                "collection_state": _COLLECTION_STATE,
            }
        _COLLECTION_STATE = {
            "running": True,
            "target": target,
            "dates": clean_dates,
            "channel_id": channel_id,
            "started_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "finished_at": None,
            "status": "running",
            "logs": [f"⏳ 크리에이터 어드바이저 재수집 준비 중 ({', '.join(clean_dates)})..."],
            "saved_files": [],
            "error": None,
        }

    # 날짜가 1~2개이고 fast 모드일 때는 즉시 실행 후 결과를 바로 반환하거나, 백그라운드 스레드로 실행
    worker = threading.Thread(
        target=_run_collection_worker,
        args=(target, clean_dates, channel_id, req.fast),
        daemon=True,
    )
    worker.start()
    return {
        "started": True,
        "message": f"선택한 {len(clean_dates)}개 날짜({', '.join(clean_dates)}) 재수집을 시작했습니다.",
        "collection_state": _COLLECTION_STATE,
    }


@app.get("/api/analytics/collect/status")
@app.post("/api/analytics/collect/status")
async def api_get_analytics_collect_status():
    return _COLLECTION_STATE


@app.get("/api/analytics")
@app.post("/api/analytics")
async def api_get_analytics():
    return _build_unified_analytics_payload()


@app.get("/api/analytics/file")
async def api_get_analytics_file_get(name: str = ""):
    return _read_analytics_file(name)


@app.post("/api/analytics/file")
async def api_get_analytics_file_post(req: AnalyticsFileRequest):
    return _read_analytics_file(req.name)


def _read_analytics_file(fname: str) -> Dict[str, Any]:
    fname = (fname or "").strip()
    if (
        not fname
        or "/" in fname
        or "\\" in fname
        or fname.startswith(".")
        or not fname.endswith((".json", ".md"))
    ):
        raise HTTPException(status_code=400, detail="유효하지 않은 파일명입니다.")
    fpath = DATA_REPO_DIR / fname
    if not fpath.is_file():
        raise HTTPException(status_code=404, detail="요청한 수집 파일을 찾을 수 없습니다.")
    raw_text = fpath.read_text(encoding="utf-8", errors="ignore")
    parsed = None
    if fname.endswith(".json"):
        try:
            parsed = json.loads(raw_text)
        except Exception:
            parsed = None
    return {"name": fname, "content": raw_text, "parsed": parsed}


def _load_or_generate_posts() -> List[Dict[str, Any]]:
    if not POSTS_DASHBOARD_JSON.is_file():
        try:
            gen_script = PROJECT_ROOT_DIR / "scripts" / "generate_posts.py"
            if gen_script.is_file():
                subprocess.run([sys.executable, str(gen_script)], check=False, timeout=15)
        except Exception:
            pass
    if POSTS_DASHBOARD_JSON.is_file():
        try:
            payload = json.loads(POSTS_DASHBOARD_JSON.read_text(encoding="utf-8"))
            if isinstance(payload.get("posts"), list):
                return payload["posts"]
        except Exception:
            pass
    return []


@app.get("/api/posts")
@app.post("/api/posts")
async def api_get_posts():
    posts = _load_or_generate_posts()
    return {"posts": posts, "total": len(posts)}


@app.post("/api/posts/refresh")
async def api_refresh_posts():
    gen_script = PROJECT_ROOT_DIR / "scripts" / "generate_posts.py"
    if gen_script.is_file():
        subprocess.run([sys.executable, str(gen_script)], check=False, timeout=20)
    posts = _load_or_generate_posts()
    return {"posts": posts, "total": len(posts)}



class BlogCookieSaveRequest(BaseModel):
    blog_id: str
    cookie_input: str = ""
    nid_aut: Optional[str] = None
    nid_ses: Optional[str] = None


@app.post("/api/analytics/cookies/save")
async def api_save_blog_cookie(req: BlogCookieSaveRequest):
    bid = extract_clean_blog_id(req.blog_id)
    if not bid:
        raise HTTPException(status_code=400, detail="유효한 블로그 ID를 입력해 주세요.")

    cookies_list: List[Dict[str, str]] = []
    raw_in = (req.cookie_input or "").strip()

    if req.nid_aut and req.nid_ses:
        cookies_list.append({"name": "NID_AUT", "value": req.nid_aut.strip(), "domain": ".naver.com"})
        cookies_list.append({"name": "NID_SES", "value": req.nid_ses.strip(), "domain": ".naver.com"})
    elif raw_in.startswith("["):
        try:
            parsed = json.loads(raw_in)
            if isinstance(parsed, list):
                for item in parsed:
                    if isinstance(item, dict) and item.get("name") and item.get("value"):
                        cookies_list.append({
                            "name": str(item["name"]).strip(),
                            "value": str(item["value"]).strip(),
                            "domain": item.get("domain") or ".naver.com",
                        })
        except Exception:
            pass
    elif raw_in:
        if raw_in.lower().startswith("cookie:"):
            raw_in = raw_in[7:].strip()
        for pair in raw_in.replace("\n", ";").split(";"):
            if "=" in pair:
                k, v = pair.split("=", 1)
                k_s, v_s = k.strip(), v.strip()
                if k_s and v_s:
                    cookies_list.append({"name": k_s, "value": v_s, "domain": ".naver.com"})

    names_map = {c["name"]: c["value"] for c in cookies_list}
    if not names_map.get("NID_AUT") or not names_map.get("NID_SES"):
        raise HTTPException(
            status_code=400,
            detail="쿠키 데이터에 NID_AUT 및 NID_SES 값이 모두 포함되어야 합니다. (브라우저 개발자도구 Network 탭의 Cookie 헤더 또는 Application > Cookies의 NID_AUT, NID_SES 값을 입력해 주세요.)",
        )

    DATA_REPO_DIR.mkdir(parents=True, exist_ok=True)
    c_file = DATA_REPO_DIR / f".ca_cookies_{bid}.json"
    c_file.write_text(json.dumps(cookies_list, ensure_ascii=False, indent=2), encoding="utf-8")

    # Ensure blog is also registered in saved_blogs
    saved_ids = [b["blog_id"] for b in list_saved_blogs()]
    if bid not in saved_ids:
        try:
            rss_info = await fetch_live_blog_rss_info(bid)
            upsert_saved_blog(
                blog_id=rss_info["blog_id"] or bid,
                blog_title=rss_info["blog_title"],
                nickname=rss_info["nickname"],
                category=rss_info["category"],
                is_primary=False,
            )
        except Exception:
            upsert_saved_blog(blog_id=bid, blog_title=bid, nickname=bid, is_primary=False)

    return {
        "saved": True,
        "blog_id": bid,
        "cookie_file": c_file.name,
        "cookie_count": len(cookies_list),
        "message": f"@{bid} 블로그 전용 로그인 쿠키({c_file.name})가 저장되었습니다.",
    }


@app.post("/api/analytics/cookies/sync-chrome")
async def api_sync_chrome_profile_cookies():
    try:
        sys.path.insert(0, str(PROJECT_ROOT_DIR / "scripts"))
        from collect_creator_advisor_trends import sync_all_chrome_profiles
        discovered = sync_all_chrome_profiles() or {}
        for cid, meta in discovered.items():
            if meta.get("service", "naver_blog") == "naver_blog":
                upsert_saved_blog(
                    blog_id=cid,
                    blog_title=meta.get("channelName") or cid,
                    nickname=meta.get("userId") or cid,
                    category="네이버 블로그",
                    is_primary=(cid == "lifenknow"),
                )
        return {
            "synced": True,
            "discovered_channels": discovered,
            "count": len(discovered),
            "message": (
                f"Chrome 멀티 프로필에서 {len(discovered)}개 채널 쿠키를 동기화했습니다: {', '.join(discovered.keys())}"
                if discovered
                else "열려 있는 Chrome 원격 디버깅 포트(9222 / DevToolsActivePort)를 찾지 못했거나 로그인된 크리에이터 어드바이저 세션을 발견하지 못했습니다. 아래 수동 쿠키(NID_AUT / NID_SES) 등록을 이용해 주세요."
            ),
        }
    except Exception as e:
        return {
            "synced": False,
            "discovered_channels": {},
            "count": 0,
            "message": f"Chrome 프로필 동기화 중 오류: {e}",
        }
