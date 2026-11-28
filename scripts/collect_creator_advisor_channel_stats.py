#!/usr/bin/env python3
"""
네이버 크리에이터 어드바이저 내 채널(블로그) 성과 수집기
===========================================================
로그인 쿠키(.ca_cookies.json 또는 Chrome 9222 원격 디버깅)를 사용하여
내 블로그(기본값: lifenknow)의 아래 항목들을 수집·리포트합니다:
1. 일별 총 조회수(CV) 추이 (최근 15일)
2. 글별 조회수 순위 Top 20 (/api/v6/integrated-analysis/cv-ranks)
3. 유입 경로 비중 (모바일 홈판, 통합검색, 블로그 등 /api/v6/inflow-analysis/referrer-domain)
4. 유입 검색어 순위 Top 30 (/api/v6/inflow-analysis/referrer-query)
5. 상위 인기 글(Top 5) 각각의 상세 유입경로 및 유입검색어 (글별 drill-down)
"""
from __future__ import annotations

import argparse
import datetime
import json
import random
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from collect_creator_advisor_trends import (
    BASE_DIR,
    DATA_DIR,
    CreatorAdvisorClient,
    get_cookie_header,
    get_registered_channels,
    sync_all_chrome_profiles,
)


def resolve_latest_channel_date(client: CreatorAdvisorClient, service: str, channel_id: str, requested_date: str | None) -> str:
    if requested_date:
        d = requested_date.replace(".", "").replace("-", "").strip()
        if len(d) == 8:
            return f"{d[:4]}-{d[4:6]}-{d[6:8]}"
        return requested_date

    today = datetime.date.today()
    for offset in range(1, 5):
        cand = (today - datetime.timedelta(days=offset)).strftime("%Y-%m-%d")
        try:
            res = client.get(
                "/integrated-analysis/cv-ranks",
                {
                    "service": service,
                    "channelId": channel_id,
                    "contentType": "text-and-moment",
                    "interval": "day",
                    "date": cand,
                    "limit": 5,
                },
            )
            if res.get("data"):
                return cand
        except Exception:
            continue
    return (today - datetime.timedelta(days=2)).strftime("%Y-%m-%d")


def safe_get(client: CreatorAdvisorClient, path: str, params: dict) -> dict:
    try:
        return client.get(path, params)
    except Exception as e:
        body = ""
        if hasattr(e, "read"):
            try:
                body = e.read().decode("utf-8", errors="ignore")[:300]
            except Exception:
                pass
        print(f"[WARN] API 호출 실패 ({path}): {e} {body}", file=sys.stderr)
        return {}


def collect_channel_stats(
    channel_id: str = "lifenknow",
    service: str = "naver_blog",
    target_date: str | None = None,
    top_articles_detail: int = 5,
    client: CreatorAdvisorClient | None = None,
) -> tuple[str, Path, dict]:
    if client is None:
        cookie_header = get_cookie_header()
        client = CreatorAdvisorClient(cookie_header)
        try:
            client.init_channel_session(service=service, channel_id=channel_id)
        except Exception as e:
            print(f"[WARN] init_channel_session: {e}", file=sys.stderr)

    date_str = resolve_latest_channel_date(client, service, channel_id, target_date)
    dt_obj = datetime.datetime.strptime(date_str, "%Y-%m-%d").date()
    start_14 = (dt_obj - datetime.timedelta(days=14)).strftime("%Y-%m-%d")
    date_compact = dt_obj.strftime("%Y%m%d")
    collected_at = datetime.datetime.now().strftime("%Y-%m-%d %H:%M KST")

    # 1. 최근 15일 일별 조회수(view-count) 추이
    vc_res = safe_get(
        client,
        "/integrated-analysis/view-count",
        {
            "service": service,
            "channelId": channel_id,
            "contentType": "text-and-moment",
            "interval": "day",
            "startDate": start_14,
            "endDate": date_str,
        },
    )
    vc_list = vc_res.get("data") or []

    # 2. 게시물 조회수 순위 Top 20 (cv-ranks)
    ranks_res = safe_get(
        client,
        "/integrated-analysis/cv-ranks",
        {
            "service": service,
            "channelId": channel_id,
            "contentType": "text-and-moment",
            "interval": "day",
            "date": date_str,
            "limit": 20,
        },
    )
    cv_ranks = ranks_res.get("data") or []

    # 3. 채널 전체 유입경로 (referrer-domain)
    ref_dom_res = safe_get(
        client,
        "/inflow-analysis/referrer-domain",
        {
            "service": service,
            "channelId": channel_id,
            "metric": "cv",
            "interval": "day",
            "date": date_str,
            "limit": 10,
        },
    )
    ref_domains = ref_dom_res.get("data") or []

    # 4. 채널 전체 유입검색어 Top 20 (referrer-query-rank)
    ref_q_res = safe_get(
        client,
        "/inflow-analysis/referrer-query-rank",
        {
            "service": service,
            "channelId": channel_id,
            "metric": "cv",
            "interval": "day",
            "date": date_str,
            "limit": 20,
        },
    )
    ref_queries = ref_q_res.get("data") or []
    if not ref_queries:
        for dom in ref_domains:
            if dom.get("isSearchEngine") and dom.get("referrerDomain"):
                sub_q = safe_get(
                    client,
                    "/inflow-analysis/referrer-query",
                    {
                        "service": service,
                        "channelId": channel_id,
                        "metric": "cv",
                        "interval": "day",
                        "date": date_str,
                        "referrerDomain": dom["referrerDomain"],
                        "limit": 20,
                    },
                )
                if sub_q.get("data"):
                    ref_queries.extend(sub_q["data"])
                    break

    # 5. 상위 N개 인기 글 각각의 유입경로 & 유입검색어 상세
    article_details = []
    for item in cv_ranks[:top_articles_detail]:
        cid = item.get("contentId") or item.get("url") or ""
        if not cid:
            continue
        art_doms = []
        art_queries = []
        r_dom = safe_get(
            client,
            "/inflow-analysis/referrer-domain",
            {
                "service": service,
                "channelId": channel_id,
                "metric": "cv",
                "interval": "day",
                "date": date_str,
                "limit": 5,
                "contentId": cid,
            },
        )
        art_doms = r_dom.get("data") or []

        r_q = safe_get(
            client,
            "/inflow-analysis/referrer-query",
            {
                "service": service,
                "channelId": channel_id,
                "metric": "cv",
                "interval": "day",
                "date": date_str,
                "limit": 10,
                "contentId": cid,
            },
        )
        art_queries = r_q.get("data") or []

        article_details.append({
            "rank": item.get("rank"),
            "title": item.get("title", ""),
            "content_id": cid,
            "cv": item.get("metricValue") or item.get("cv") or 0,
            "domains": art_doms,
            "queries": art_queries,
        })

    if not (vc_list or cv_ranks or ref_domains or ref_queries):
        raise RuntimeError(
            f"채널 '{channel_id}'의 데이터를 조회할 권한이 없거나 집계가 비어 있습니다. "
            f"(현재 Chrome에 '{channel_id}' 블로그 소유 네이버 계정으로 로그인되어 있는지 확인해 주세요.)"
        )

    # 마크다운 생성
    lines: list[str] = []
    lines.append(f"# 네이버 크리에이터 어드바이저 채널 성과·유입 분석 (`{channel_id}`)")
    lines.append("")
    lines.append(f"- **분석 채널**: `{channel_id}` ({service})")
    lines.append(f"- **기준일**: `{date_str}` (일간 기준)")
    lines.append(f"- **수집 시각**: `{collected_at}`")
    lines.append("")
    lines.append("---")
    lines.append("")

    # 1. 일별 조회수 추이
    lines.append(f"## 1. 최근 15일 일별 조회수(CV) 추이 ({start_14} ~ {date_str})")
    lines.append("")
    if vc_list:
        lines.append("| 날짜 | 일간 조회수 (CV) |")
        lines.append("|---|---:|")
        for v in vc_list:
            d = v.get("date", "")
            val = v.get("metricValue", 0) or 0
            bold = "**" if d == date_str else ""
            lines.append(f"| {bold}{d}{bold} | {bold}{val:,}{bold} |")
    else:
        lines.append("- 조회수 추이 데이터가 없습니다.")
    lines.append("")
    lines.append("---")
    lines.append("")

    # 2. 전체 유입 경로 비중
    lines.append("## 2. 채널 전체 유입 경로 (Referrer Domain)")
    lines.append("")
    if ref_domains:
        lines.append("| 순위 | 유입 경로 | 비중 (%) | 검색엔진 여부 |")
        lines.append("|---:|---|---:|---|")
        for idx, dom in enumerate(ref_domains, 1):
            r_name = dom.get("referrerDomain", "기타")
            ratio_pct = (dom.get("ratio", 0.0) or 0.0) * 100.0
            is_se = "⭕ 검색유입" if dom.get("isSearchEngine") else "-"
            lines.append(f"| {idx} | **{r_name}** | `{ratio_pct:.2f}%` | {is_se} |")
    else:
        lines.append("- 유입 경로 데이터가 없습니다.")
    lines.append("")
    lines.append("---")
    lines.append("")

    # 3. 채널 유입 검색어 순위
    lines.append("## 3. 채널 유입 검색어 순위 Top 30")
    lines.append("")
    flat_ref_queries: list[dict] = []
    for rq_item in ref_queries:
        if isinstance(rq_item, dict) and isinstance(rq_item.get("topN"), list):
            flat_ref_queries.extend(rq_item["topN"])
        elif isinstance(rq_item, dict):
            flat_ref_queries.append(rq_item)
    if flat_ref_queries:
        lines.append("| 순위 | 유입 검색어 | 유입수 / 비중 | 순위 변동 |")
        lines.append("|---:|---|---:|---|")
        for idx, q in enumerate(flat_ref_queries, 1):
            rank = q.get("rank") or idx
            kw = q.get("searchQuery") or q.get("query") or q.get("referrerQuery") or ""
            val = q.get("metricValue")
            ratio = q.get("ratio")
            if val is not None:
                val_str = f"{val:,}회" + (f" ({ratio*100:.1f}%)" if ratio else "")
            elif ratio is not None:
                val_str = f"{ratio*100:.2f}%"
            else:
                val_str = "-"
            rc = q.get("rankChange")
            rc_str = "-" if rc is None else ("-" if rc == 0 else (f"+{rc}" if rc > 0 else str(rc)))
            lines.append(f"| {rank} | `{kw}` | {val_str} | {rc_str} |")
    else:
        lines.append("- 유입 검색어 데이터가 없습니다.")
    lines.append("")
    lines.append("---")
    lines.append("")

    # 4. 글별 조회수 순위 Top 20
    lines.append("## 4. 글별 조회수 순위 Top 20")
    lines.append("")
    if cv_ranks:
        lines.append("| 순위 | 게시글 제목 | 조회수 (CV) | 비고 / URL |")
        lines.append("|---:|---|---:|---|")
        for idx, item in enumerate(cv_ranks, 1):
            rank = item.get("rank") or idx
            title = (item.get("title") or "").replace("|", "\\|").strip()
            cv = item.get("metricValue") or item.get("cv") or 0
            cid = item.get("contentId") or item.get("url") or ""
            lines.append(f"| **{rank}위** | {title} | **{cv:,}** | `{cid}` |")
    else:
        lines.append("- 게시글 조회수 순위 데이터가 없습니다.")
    lines.append("")
    lines.append("---")
    lines.append("")

    # 5. 상위 인기 글별 상세 유입경로 & 유입검색어
    lines.append(f"## 5. 상위 인기 글(Top {len(article_details)}) 상세 유입 경로 및 유입 검색어")
    lines.append("")
    for art in article_details:
        lines.append(f"### ▸ [{art['rank']}위] {art['title']} (조회수: {art['cv']:,})")
        lines.append(f"- **문서 URL**: `{art['content_id']}`")
        if art["domains"]:
            dom_strs = [
                f"{d.get('referrerDomain', '')} (`{(d.get('ratio', 0)*100):.1f}%`)"
                for d in art["domains"][:5]
            ]
            lines.append(f"- **주요 유입 경로**: " + " → ".join(dom_strs))
        if art["queries"]:
            q_strs = []
            for q in art["queries"][:10]:
                kw = q.get("searchQuery") or q.get("referrerQuery") or q.get("query") or ""
                r_pct = (q.get("ratio", 0) or 0) * 100
                q_strs.append(f"`{kw}` ({r_pct:.1f}%)")
            lines.append(f"- **주요 유입 검색어**: " + " | ".join(q_strs))
        lines.append("")

    md_text = "\n".join(lines) + "\n"
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    out_path = DATA_DIR / f"creator_advisor_channel_stats_{channel_id}_{date_compact}.md"
    out_path.write_text(md_text, encoding="utf-8")

    raw_payload = {
        "channel_id": channel_id,
        "service": service,
        "date": date_str,
        "collected_at": collected_at,
        "view_count_series": vc_list,
        "cv_ranks": cv_ranks,
        "referrer_domains": ref_domains,
        "referrer_queries": ref_queries,
        "article_details": article_details,
    }
    json_default_path = DATA_DIR / f"creator_advisor_channel_stats_{channel_id}_{date_compact}.json"
    json_default_path.write_text(json.dumps(raw_payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return md_text, out_path, raw_payload


def find_missing_channel_dates(channel_id: str, max_lookback_days: int = 7) -> list[str]:
    """최근 max_lookback_days 일(어제 D-1 기준) 중 해당 채널에서 아직 수집되지 않은 날짜(YYYY-MM-DD) 목록 반환."""
    today = datetime.date.today()
    missing: list[str] = []
    for offset in range(max_lookback_days, 0, -1):
        d_obj = today - datetime.timedelta(days=offset)
        d_compact = d_obj.strftime("%Y%m%d")
        md_file = DATA_DIR / f"creator_advisor_channel_stats_{channel_id}_{d_compact}.md"
        json_file = DATA_DIR / f"creator_advisor_channel_stats_{channel_id}_{d_compact}.json"
        if not (md_file.exists() and json_file.exists()):
            missing.append(d_obj.strftime("%Y-%m-%d"))
    return missing


def main() -> int:
    parser = argparse.ArgumentParser(description="크리에이터 어드바이저 글별 조회수·유입경로 수집기 (멀티 계정/프로필 지원)")
    parser.add_argument(
        "--channel-id",
        default="lifenknow",
        help="블로그 채널 ID (쉼표로 복수 지정 가능, 'all' 지정 시 등록된 전체 채널 수집. 기본값: lifenknow)",
    )
    parser.add_argument("--date", default=None, help="조회 기준일 (YYYY-MM-DD, 쉼표 구분 가능). 생략 시 최신 일간 데이터")
    parser.add_argument("--backfill", action="store_true", help="최근 누락된 날짜들을 자동으로 찾아서 순차 수집 (기본 최근 7일)")
    parser.add_argument("--backfill-days", type=int, default=7, help="--backfill 시 확인할 최근 일수 (기본 7일)")
    parser.add_argument("--sync-profiles", action="store_true", help="Chrome의 모든 프로필에서 로그인된 네이버 계정/블로그 쿠키를 스캔·동기화")
    parser.add_argument("--fast", action="store_true", help="Human Pacing(사람 속도의 랜덤 대기)을 끄고 빠르게 수집 (기본값: 켜짐)")
    parser.add_argument("--delay-min", type=float, default=1.8, help="요청 간 최소 대기 시간(초, 기본 1.8)")
    parser.add_argument("--delay-max", type=float, default=4.2, help="요청 간 최대 대기 시간(초, 기본 4.2)")
    parser.add_argument("--json-out", default=None, help="JSON 저장 경로")
    args = parser.parse_args()

    try:
        if args.sync_profiles:
            discovered = sync_all_chrome_profiles()
            print(f"[INFO] Chrome 멀티 프로필 스캔 완료 — 발견된 채널({len(discovered)}개): {json.dumps(discovered, ensure_ascii=False)}")

        reg = get_registered_channels()
        if args.channel_id.strip().lower() == "all":
            if not reg:
                reg = sync_all_chrome_profiles()
            channel_list = [
                ch_id for ch_id, meta in reg.items()
                if meta.get("service", "naver_blog") == "naver_blog"
            ] or list(reg.keys())
            if not channel_list:
                # 캐시된 .ca_cookies_<channel>.json 파일에서 채널 자동 탐지 (폴백: lifenknow)
                cached_ch = [
                    p.stem.replace(".ca_cookies_", "")
                    for p in sorted(DATA_DIR.glob(".ca_cookies_*.json"))
                    if p.stem.replace(".ca_cookies_", "")
                ]
                channel_list = cached_ch if cached_ch else ["lifenknow"]
        else:
            channel_list = [c.strip() for c in args.channel_id.split(",") if c.strip()]

        if not channel_list:
            print("[ERROR] 수집할 채널 ID가 없습니다.", file=sys.stderr)
            return 1

        exit_code = 0

        for ch_idx, ch_id in enumerate(channel_list):
            if ch_idx > 0 and not args.fast:
                acct_pause = random.uniform(12.0, 22.0)
                print(f"[PACE] 계정/채널 전환 휴지기 ({channel_list[ch_idx-1]} -> {ch_id}, {acct_pause:.1f}초 대기)...", file=sys.stderr)
                time.sleep(acct_pause)
            shared_client: CreatorAdvisorClient | None = None
            try:
                cookie_header = get_cookie_header(prefer_cache=not args.sync_profiles, channel_id=ch_id)
                shared_client = CreatorAdvisorClient(
                    cookie_header,
                    human_pace=not args.fast,
                    delay_range=(args.delay_min, args.delay_max),
                    service="naver_blog",
                    channel_id=ch_id,
                )
                ch_info = shared_client.init_channel_session(service="naver_blog", channel_id=ch_id)
                print(
                    f"[INFO] [{ch_id}] 채널 세션 초기화 완료 (쿠키 수: {len(shared_client.cookie_map)}, "
                    f"owner: {shared_client.owner_user_id}, channels: {json.dumps(ch_info, ensure_ascii=False)[:800]})"
                )
                if args.date:
                    date_list: list[str | None] = [d.strip() for d in args.date.split(",") if d.strip()]
                elif args.backfill:
                    missing_dates = find_missing_channel_dates(ch_id, max_lookback_days=args.backfill_days)
                    date_list = missing_dates if missing_dates else [None]
                else:
                    date_list = [None]

                for d_idx, d_item in enumerate(date_list):
                    if d_idx > 0 and not args.fast:
                        shared_client.human_pause(4.0, 8.0, reason=f"캘린더 날짜 변경 ({d_item})")
                    try:
                        md_text, out_path, payload = collect_channel_stats(
                            channel_id=ch_id,
                            target_date=d_item,
                            client=shared_client,
                        )
                        print(f"[SAVED MARKDOWN] {out_path}")
                        print(f"[SAVED JSON] {out_path.with_suffix('.json')}")
                        if len(date_list) == 1 and len(channel_list) == 1:
                            print(md_text)
                    except Exception as sub_e:
                        if args.backfill and len(date_list) > 1:
                            print(f"[WARN] [{ch_id}] 기준일 {d_item} 수집 건너뜀: {sub_e}", file=sys.stderr)
                            continue
                        raise
                if args.json_out and len(date_list) == 1 and len(channel_list) == 1:
                    jp = Path(args.json_out)
                    jp.parent.mkdir(parents=True, exist_ok=True)
                    jp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
                    print(f"[SAVED JSON] {jp}")
            except Exception as e:
                print(f"[ERROR] [{ch_id}] 채널 성과 수집 실패: {e}", file=sys.stderr)
                exit_code = 1
            finally:
                if shared_client and shared_client.cdp_tab:
                    shared_client.cdp_tab.close()
        return exit_code
    except Exception as e:
        print(f"[ERROR] 채널 성과 수집 실패: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
