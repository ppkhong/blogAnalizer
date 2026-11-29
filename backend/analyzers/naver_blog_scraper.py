"""
네이버 블로그 기본 지표, 개별 포스팅 구조 파싱 및 네이버 검색 노출(색인) 점검 모듈
"""
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime
from urllib.parse import urlparse, parse_qs, quote
import xml.etree.ElementTree as ET
import asyncio
import json
import re
import httpx
from bs4 import BeautifulSoup

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/125.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "ko-KR,ko;q=0.9,en-US;q=0.8,en;q=0.7",
}



def clean_naver_link_title(raw_text: str) -> str:
    if not raw_text:
        return ""
    txt = re.sub(r"새\s*창\s*열림|Keep에\s*저장|Keep에\s*바로가기|문서\s*저장하기", " ", raw_text)
    txt = re.sub(r"^(?:\d+\s*(?:초|분|시간|일|주|개월|달|년)\s*전|\d{4}\.\s*\d{1,2}\.\s*\d{1,2}\.?|어제|방금\s*전?)\s*", "", txt.strip())
    txt = re.sub(r"\s+", " ", txt).strip()
    if re.fullmatch(r"(?:\d+\s*(?:초|분|시간|일|주|개월|달|년)\s*전|\d{4}\.\s*\d{1,2}\.\s*\d{1,2}\.?|어제|방금\s*전?|이미지|썸네일|동영상|클립)+", txt):
        return ""
    return txt


def parse_naver_blog_input(raw_input: str) -> Tuple[str, Optional[str]]:
    """
    블로그 ID 또는 URL에서 (blog_id, log_no)를 추출합니다.
    """
    s = raw_input.strip()
    if not s:
        raise ValueError("블로그 아이디 또는 URL을 입력해 주세요.")

    # URL 형태가 아닌 순수 ID인 경우
    if "://" not in s and "/" not in s and "." not in s:
        return s, None

    if not s.startswith("http"):
        s = "https://" + s

    parsed = urlparse(s)
    qs = parse_qs(parsed.query)

    blog_id = qs.get("blogId", [None])[0]
    log_no = qs.get("logNo", [None])[0]

    path_parts = [p for p in parsed.path.split("/") if p]
    if not blog_id and path_parts:
        if path_parts[0] not in ("PostView.naver", "PostView.nhn", "PostList.naver", "PostList.nhn"):
            blog_id = path_parts[0]
        if len(path_parts) >= 2 and path_parts[1].isdigit():
            log_no = path_parts[1]

    if not blog_id:
        raise ValueError("올바른 네이버 블로그 ID 또는 포스팅 URL을 인식할 수 없습니다.")

    return blog_id, log_no


async def _fetch_visitors_xml(client: httpx.AsyncClient, blog_id: str) -> List[Dict[str, Any]]:
    """
    NVisitorgp4Ajax.nhn XML을 조회하여 최근 5일간 일별 방문자 추이를 반환합니다.
    """
    url = f"https://blog.naver.com/NVisitorgp4Ajax.nhn?blogId={blog_id}"
    try:
        resp = await client.get(url, timeout=8.0)
        if resp.status_code != 200 or "<visitorcnt" not in resp.text:
            return []
        root = ET.fromstring(resp.text.strip())
        visitors = []
        for elem in root.findall("visitorcnt"):
            raw_date = elem.attrib.get("id", "")
            cnt_str = elem.attrib.get("cnt", "0")
            formatted_date = (
                f"{raw_date[:4]}-{raw_date[4:6]}-{raw_date[6:8]}"
                if len(raw_date) == 8
                else raw_date
            )
            visitors.append({
                "date": formatted_date,
                "count": int(cnt_str) if cnt_str.isdigit() else 0,
            })
        if visitors and any(v.get("count", 0) > 0 for v in visitors):
            return visitors
    except Exception:
        pass
    # 크리에이터 어드바이저 수집 데이터(data/creator_advisor_channel_stats_<blog_id>_*.json) 폴백 연동
    try:
        data_dir = Path(__file__).resolve().parent.parent.parent / "data"
        stat_files = sorted(data_dir.glob(f"creator_advisor_channel_stats_{blog_id}_*.json"))
        if stat_files:
            latest_data = json.loads(stat_files[-1].read_text(encoding="utf-8"))
            vc_series = latest_data.get("view_count_series") or []
            if vc_series:
                return [
                    {"date": item.get("date", ""), "count": int(item.get("metricValue", 0) or 0)}
                    for item in vc_series[-7:]
                ]
    except Exception:
        pass
    return []


async def _fetch_blog_rss(client: httpx.AsyncClient, blog_id: str) -> Dict[str, Any]:
    """
    블로그 RSS 피드(rss.blog.naver.com/{blog_id}.xml)에서 블로그 제목, 설명, 최근 포스트 목록을 추출합니다.
    """
    url = f"https://rss.blog.naver.com/{blog_id}.xml"
    result: Dict[str, Any] = {
        "blog_title": blog_id,
        "nickname": blog_id,
        "description": "",
        "posts": [],
    }
    try:
        resp = await client.get(url, timeout=10.0)
        if resp.status_code != 200:
            return result
        root = ET.fromstring(resp.text.strip())
        channel = root.find("channel")
        if channel is None:
            return result

        title_el = channel.find("title")
        desc_el = channel.find("description")
        managing_el = channel.find("managingEditor")
        if title_el is not None and title_el.text:
            result["blog_title"] = title_el.text.strip()
        if desc_el is not None and desc_el.text:
            result["description"] = desc_el.text.strip()
        if managing_el is not None and managing_el.text:
            result["nickname"] = managing_el.text.strip()

        for item in channel.findall("item")[:20]:
            p_title = (item.findtext("title") or "").strip()
            p_link = (item.findtext("link") or "").strip()
            p_cat = (item.findtext("category") or "일반").strip()
            p_pub = (item.findtext("pubDate") or "").strip()
            p_desc_html = item.findtext("description") or ""
            p_desc_text = BeautifulSoup(p_desc_html, "html.parser").get_text(" ", strip=True)

            log_no = None
            m = re.search(r"/(\d{10,15})", p_link) or re.search(r"logNo=(\d+)", p_link)
            if m:
                log_no = m.group(1)

            pub_iso = p_pub
            pub_dt = None
            for fmt in ("%a, %d %b %Y %H:%M:%S %z", "%a, %d %b %Y %H:%M:%S GMT"):
                try:
                    pub_dt = datetime.strptime(p_pub, fmt)
                    pub_iso = pub_dt.strftime("%Y-%m-%d %H:%M")
                    break
                except ValueError:
                    continue

            result["posts"].append({
                "log_no": log_no,
                "title": p_title,
                "link": f"https://blog.naver.com/{blog_id}/{log_no}" if log_no else p_link,
                "category": p_cat,
                "published_at": pub_iso,
                "timestamp": pub_dt.timestamp() if pub_dt else None,
                "summary": p_desc_text[:140],
            })
        return result
    except Exception:
        return result


async def _fetch_mobile_blog_info(client: httpx.AsyncClient, blog_id: str) -> Dict[str, Any]:
    """
    모바일 블로그 API 및 PostTitleListAsync를 통해 이웃 수, 총 게시글 수, 누적 방문자 수를 조회합니다.
    """
    info = {
        "subscriber_count": None,
        "total_visitor_count": None,
        "today_visitor_count": None,
        "total_post_count": None,
        "blog_directory_name": None,
    }

    # 1. PostTitleListAsync.nhn 에서 전체 게시글 수(totalCount) 조회
    try:
        list_url = (
            f"https://blog.naver.com/PostTitleListAsync.nhn"
            f"?blogId={blog_id}&viewdate=&currentPage=1&categoryNo=0&parentCategoryNo=0&countPerPage=5"
        )
        resp = await client.get(
            list_url,
            headers={**DEFAULT_HEADERS, "Referer": f"https://blog.naver.com/PostList.naver?blogId={blog_id}"},
            timeout=8.0,
        )
        if resp.status_code == 200:
            raw = resp.text.replace("\\'", "'")
            m_total = re.search(r'"totalCount"\s*:\s*"(\d+)"', raw)
            if m_total:
                info["total_post_count"] = int(m_total.group(1))
    except Exception:
        pass

    # 2. 모바일 블로그 메타 정보 조회
    try:
        reg_url = f"https://m.blog.naver.com/rego/BlogInfo.naver?blogId={blog_id}"
        resp = await client.get(
            reg_url,
            headers={**DEFAULT_HEADERS, "Referer": f"https://m.blog.naver.com/{blog_id}"},
            timeout=8.0,
        )
        if resp.status_code == 200:
            text = resp.text
            if text.startswith(")]}',"):
                text = text.split("\n", 1)[-1]
            data = json.loads(text)
            res = data.get("result", {})
            if res:
                info["subscriber_count"] = res.get("subscriberCount") or res.get("buddyCount")
                info["total_visitor_count"] = res.get("totalVisitorCount")
                info["today_visitor_count"] = res.get("dayVisitorCount")
                info["blog_directory_name"] = res.get("blogDirectoryName")
    except Exception:
        pass

    return info


async def check_post_exposure(
    title: str,
    blog_id: Optional[str] = None,
    log_no: Optional[str] = None,
    keyword: Optional[str] = None,
    client: Optional[httpx.AsyncClient] = None,
) -> Dict[str, Any]:
    """
    포스팅 제목 또는 타겟 키워드로 네이버 검색 시 해당 블로그/포스팅이 정상 노출(색인)되는지 확인합니다.
    """
    clean_title = re.sub(r"\s+", " ", title).strip()
    search_query = keyword.strip() if keyword and keyword.strip() else clean_title
    if not search_query:
        return {
            "checked": False,
            "query": "",
            "is_indexed": False,
            "rank_in_blog_tab": None,
            "status_label": "검색어 없음",
        }

    own_client = False
    if client is None:
        client = httpx.AsyncClient(headers=DEFAULT_HEADERS, follow_redirects=True)
        own_client = True

    try:
        encoded = quote(search_query)
        search_url = f"https://search.naver.com/search.naver?ssc=tab.blog.all&sm=tab_jum&query={encoded}"
        resp = await client.get(search_url, timeout=8.0)
        html = resp.text
        soup = BeautifulSoup(html, "html.parser")

        # 블로그 탭 내 포스트 링크 추출
        blog_links: List[Dict[str, Any]] = []
        seen_urls = set()

        for a_tag in soup.find_all("a", href=True):
            href = a_tag["href"]
            m = re.match(r"https?://(?:m\.)?blog\.naver\.com/([A-Za-z0-9_-]+)/(\d{10,15})", href)
            if m:
                b_id, l_no = m.group(1), m.group(2)
                key = f"{b_id}/{l_no}"
                if key not in seen_urls:
                    seen_urls.add(key)
                    link_text = clean_naver_link_title(a_tag.get_text(" ", strip=True))
                    blog_links.append({
                        "rank": len(blog_links) + 1,
                        "blog_id": b_id,
                        "log_no": l_no,
                        "url": f"https://blog.naver.com/{b_id}/{l_no}",
                        "title_snippet": link_text[:80] if link_text else "",
                    })

        matched_rank = None
        matched_url = None
        exact_log_matched = False

        for item in blog_links[:30]:
            if blog_id and item["blog_id"].lower() == blog_id.lower():
                if log_no and item["log_no"] == str(log_no):
                    matched_rank = item["rank"]
                    matched_url = item["url"]
                    exact_log_matched = True
                    break
                elif matched_rank is None:
                    matched_rank = item["rank"]
                    matched_url = item["url"]

        is_indexed = matched_rank is not None
        if exact_log_matched:
            status_label = f"정상 노출 (검색 {matched_rank}위)"
        elif is_indexed:
            status_label = f"블로그 노출 확인 (검색 {matched_rank}위)"
        else:
            status_label = "미노출 / 색인 누락 의심 (30위 내 없음)"

        return {
            "checked": True,
            "query": search_query,
            "is_indexed": is_indexed,
            "exact_post_matched": exact_log_matched,
            "rank_in_blog_tab": matched_rank,
            "matched_url": matched_url,
            "status_label": status_label,
            "top_competitors": blog_links[:5],
        }
    except Exception as e:
        return {
            "checked": False,
            "query": search_query,
            "is_indexed": False,
            "rank_in_blog_tab": None,
            "status_label": f"조회 실패 ({type(e).__name__})",
            "top_competitors": [],
        }
    finally:
        if own_client:
            await client.aclose()


def _build_demo_blog_overview(blog_id: str) -> Dict[str, Any]:
    """데모/오프라인 테스트용 샘플 블로그 진단 데이터"""
    return {
        "blog_id": blog_id,
        "blog_url": f"https://blog.naver.com/{blog_id}",
        "blog_title": f"{blog_id}의 인사이트 & 테크 리뷰 로그 (데모 데이터)",
        "nickname": "블라이메이커",
        "description": "IT·맛집·트렌드 데이터 분석과 솔직한 리뷰를 기록하는 블로그입니다.",
        "category_topic": "IT·컴퓨터",
        "is_demo": True,
        "metrics": {
            "avg_daily_visitors": 1480,
            "max_daily_visitors": 1890,
            "min_daily_visitors": 1210,
            "today_visitors": 1340,
            "total_visitors": 482910,
            "subscriber_count": 2150,
            "total_posts": 184,
            "recent_7d_posts": 4,
            "recent_30d_posts": 15,
            "avg_posting_interval_days": 1.9,
            "index_Check_rate_pct": 100.0,
        },
        "visitor_trend": [
            {"date": "2026-11-03", "count": 1210},
            {"date": "2026-11-04", "count": 1450},
            {"date": "2026-11-05", "count": 1890},
            {"date": "2026-11-06", "count": 1510},
            {"date": "2026-11-07", "count": 1340},
        ],
        "diagnosis": {
            "estimated_tier": "준최적화 5.5 ~ 최적 1단계 (우량)",
            "health_score": 88,
            "activity_grade": "매우 활발 (평균 1.9일 주기로 발행)",
            "index_health": "정상 (최근 포스트 100% 검색 색인 확인)",
            "recommendations": [
                "일평균 방문자(1,480명)와 발행 주기(1.9일)가 매우 안정적입니다.",
                "주력 카테고리(IT·컴퓨터) 비중을 70% 이상 유지하면 스마트블록 상위 노출력이 더욱 강화됩니다.",
                "최근 포스트 제목의 핵심 키워드를 본문 첫 문단에 자연스럽게 배치하는 습관이 잘 유지되고 있습니다.",
            ],
        },
        "recent_posts": [
            {
                "log_no": "223990011223",
                "title": "맥북 프로 M4 3개월 실사용 장단점 및 개발자 세팅 총정리",
                "link": f"https://blog.naver.com/{blog_id}/223990011223",
                "category": "IT·하드웨어 리뷰",
                "published_at": "2026-11-06 21:15",
                "summary": "맥북 프로 M4 모델을 3개월 동안 실사용하면서 느낀 발열, 배터리 타임, 디스플레이 품질과 개발 환경 세팅 팁을 상세히 정리했습니다.",
                "is_indexed": True,
                "rank_in_blog_tab": 1,
                "exposure_status": "정상 노출 (검색 1위)",
            },
            {
                "log_no": "223988102938",
                "title": "성수동 브런치 카페 추천 주말 웨이팅 없이 다녀온 내돈내산 후기",
                "link": f"https://blog.naver.com/{blog_id}/223988102938",
                "category": "맛집·카페",
                "published_at": "2026-11-04 14:30",
                "summary": "성수역 3번 출구 도보 5분 거리에 위치한 분위기 좋은 브런치 카페 방문기입니다. 주차 정보와 대표 메뉴 가격을 함께 확인해 보세요.",
                "is_indexed": True,
                "rank_in_blog_tab": 2,
                "exposure_status": "정상 노출 (검색 2위)",
            },
            {
                "log_no": "223985001920",
                "title": "네이버 블로그 상위노출 키워드 선정과 형태소 분석 실전 가이드",
                "link": f"https://blog.naver.com/{blog_id}/223985001920",
                "category": "블로그 팁",
                "published_at": "2026-11-02 10:05",
                "summary": "검색량만 높은 키워드 대신 실제 내 블로그 지수에 맞는 세부 키워드를 발굴하고 본문 형태소 밀도를 최적화하는 방법을 다룹니다.",
                "is_indexed": True,
                "rank_in_blog_tab": 1,
                "exposure_status": "정상 노출 (검색 1위)",
            },
        ],
    }


async def fetch_blog_overview(blog_input: str) -> Dict[str, Any]:
    """
    블로그 ID 또는 URL을 입력받아 기본 지표, 방문자 추이, 최근 글 노출 현황 및 최적화 등급을 진단합니다.
    """
    blog_id, _ = parse_naver_blog_input(blog_input)
    if blog_id.lower() in ("demo", "sample", "blai_demo"):
        return _build_demo_blog_overview(blog_id)

    async with httpx.AsyncClient(headers=DEFAULT_HEADERS, follow_redirects=True) as client:
        visitors_task = _fetch_visitors_xml(client, blog_id)
        rss_task = _fetch_blog_rss(client, blog_id)
        info_task = _fetch_mobile_blog_info(client, blog_id)

        visitor_trend, rss_data, mobile_info = await asyncio.gather(
            visitors_task, rss_task, info_task
        )

        posts = rss_data.get("posts", [])
        if not visitor_trend and not posts and mobile_info.get("total_post_count") is None:
            # 네트워크 차단 또는 존재하지 않는 블로그일 경우 안내와 함께 데모 폴백 여부 표시
            demo = _build_demo_blog_overview(blog_id)
            demo["fallback_reason"] = (
                "실시간 네이버 블로그 응답을 가져오지 못했거나 비공개/초기 블로그여서 시뮬레이션 지표로 표시됩니다."
            )
            return demo

        # 최근 5개 포스팅에 대해 제목 검색 색인 여부 병렬 점검
        posts_to_check = posts[:5]
        exposure_tasks = [
            check_post_exposure(
                title=p["title"],
                blog_id=blog_id,
                log_no=p.get("log_no"),
                client=client,
            )
            for p in posts_to_check
        ]
        exposure_results = await asyncio.gather(*exposure_tasks) if exposure_tasks else []

        indexed_count = 0
        for idx, p in enumerate(posts):
            if idx < len(exposure_results):
                exp = exposure_results[idx]
                p["is_indexed"] = exp["is_indexed"]
                p["rank_in_blog_tab"] = exp["rank_in_blog_tab"]
                p["exposure_status"] = exp["status_label"]
                if exp["is_indexed"]:
                    indexed_count += 1
            else:
                p["is_indexed"] = None
                p["rank_in_blog_tab"] = None
                p["exposure_status"] = "미점검 (상위 5개 외)"

        index_rate = (
            round((indexed_count / len(posts_to_check)) * 100, 1)
            if posts_to_check
            else 0.0
        )

        # 방문자 통계
        v_counts = [v["count"] for v in visitor_trend]
        avg_visitors = round(sum(v_counts) / len(v_counts)) if v_counts else 0
        max_visitors = max(v_counts) if v_counts else 0
        min_visitors = min(v_counts) if v_counts else 0
        today_visitors = mobile_info.get("today_visitor_count") or (v_counts[-1] if v_counts else 0)
        total_posts = mobile_info.get("total_post_count") or len(posts)

        # 발행 주기 계산
        timestamps = [p["timestamp"] for p in posts if p.get("timestamp")]
        now_ts = datetime.now().timestamp()
        recent_7d = sum(1 for ts in timestamps if (now_ts - ts) <= 7 * 86400)
        recent_30d = sum(1 for ts in timestamps if (now_ts - ts) <= 30 * 86400)

        if len(timestamps) >= 2:
            diffs = [
                abs(timestamps[i] - timestamps[i + 1]) / 86400.0
                for i in range(len(timestamps) - 1)
            ]
            avg_interval_days = round(sum(diffs) / len(diffs), 1)
        else:
            avg_interval_days = 0.0

        # 종합 건강 점수 및 추정 지수 산출
        score = 40
        if avg_visitors >= 1500:
            score += 25
        elif avg_visitors >= 500:
            score += 18
        elif avg_visitors >= 150:
            score += 12
        elif avg_visitors >= 30:
            score += 6

        if total_posts >= 200:
            score += 15
        elif total_posts >= 50:
            score += 10
        elif total_posts >= 15:
            score += 5

        if 0 < avg_interval_days <= 2.5:
            score += 10
        elif 0 < avg_interval_days <= 5.0:
            score += 6

        score += round((index_rate / 100.0) * 10)
        score = min(100, max(15, score))

        if score >= 85 and avg_visitors >= 1000:
            estimated_tier = "최적 1~2단계 또는 준최적 6단계 (최상위권)"
        elif score >= 72:
            estimated_tier = "준최적 4~5단계 (우수)"
        elif score >= 58:
            estimated_tier = "준최적 2~3단계 (성장기)"
        else:
            estimated_tier = "일반 ~ 준최적 1단계 (기초 육성 필요)"

        recommendations = []
        if index_rate < 80 and posts_to_check:
            recommendations.append(
                f"최근 {len(posts_to_check)}개 포스팅 중 일부가 제목 검색에서 누락되었습니다. 금칙어 사용 여부나 유사문서 판정을 점검해 보세요."
            )
        else:
            recommendations.append("최근 발행한 포스트들의 검색 색인 상태가 양호합니다.")

        if avg_interval_days > 4.0 or recent_7d == 0:
            recommendations.append("최근 포스팅 발행 주기가 다소 깁니다. 주 3~4회 이상 규칙적인 발행을 권장합니다.")
        else:
            recommendations.append(f"평균 {avg_interval_days}일 간격으로 꾸준히 포스팅이 올라오고 있어 활동성 지수에 긍정적입니다.")

        if avg_visitors < 200:
            recommendations.append("초기 트래픽 확보를 위해 대형 키워드보다 월간 검색량 300~1,500 사이의 세부 롱테일 키워드를 공략해 보세요.")

        return {
            "blog_id": blog_id,
            "blog_url": f"https://blog.naver.com/{blog_id}",
            "blog_title": rss_data.get("blog_title", blog_id),
            "nickname": rss_data.get("nickname", blog_id),
            "description": rss_data.get("description", ""),
            "category_topic": mobile_info.get("blog_directory_name") or (posts[0]["category"] if posts else "미분류"),
            "is_demo": False,
            "metrics": {
                "avg_daily_visitors": avg_visitors,
                "max_daily_visitors": max_visitors,
                "min_daily_visitors": min_visitors,
                "today_visitors": today_visitors,
                "total_visitors": mobile_info.get("total_visitor_count"),
                "subscriber_count": mobile_info.get("subscriber_count"),
                "total_posts": total_posts,
                "recent_7d_posts": recent_7d,
                "recent_30d_posts": recent_30d,
                "avg_posting_interval_days": avg_interval_days,
                "index_check_rate_pct": index_rate,
            },
            "visitor_trend": visitor_trend,
            "diagnosis": {
                "estimated_tier": estimated_tier,
                "health_score": score,
                "activity_grade": (
                    f"매우 활발 (평균 {avg_interval_days}일 주기)"
                    if 0 < avg_interval_days <= 2.5
                    else (f"보통 (평균 {avg_interval_days}일 주기)" if avg_interval_days > 0 else "데이터 부족")
                ),
                "index_health": f"최근 {len(posts_to_check)}개 글 중 {indexed_count}개 정상 노출 ({index_rate}%)",
                "recommendations": recommendations,
            },
            "recent_posts": posts[:10],
        }


async def fetch_post_content(post_url: str) -> Dict[str, Any]:
    """
    네이버 블로그 개별 포스팅 URL에서 제목, 본문 텍스트, 이미지/스티커/동영상/링크/인용구 개수를 정밀 추출합니다.
    """
    blog_id, log_no = parse_naver_blog_input(post_url)
    if not log_no:
        raise ValueError("개별 포스팅 URL(글 번호 logNo 포함)을 입력해 주세요. 예: https://blog.naver.com/아이디/223...")

    mobile_url = f"https://m.blog.naver.com/{blog_id}/{log_no}"
    async with httpx.AsyncClient(headers=DEFAULT_HEADERS, follow_redirects=True) as client:
        resp = await client.get(mobile_url, timeout=10.0)
        if resp.status_code != 200:
            raise ValueError(f"포스팅 페이지를 불러올 수 없습니다 (HTTP {resp.status_code}).")

        soup = BeautifulSoup(resp.text, "html.parser")

        # 제목 추출
        title_el = (
            soup.select_one(".se-title-text")
            or soup.select_one(".tit_h3")
            or soup.find("meta", property="og:title")
        )
        if title_el:
            title = (
                title_el.get("content", "").strip()
                if title_el.name == "meta"
                else title_el.get_text(" ", strip=True)
            )
        else:
            title = ""

        # 카테고리 및 작성일 추출
        cat_el = soup.select_one(".blog_author .ell") or soup.select_one(".se_category")
        category = cat_el.get_text(" ", strip=True) if cat_el else ""
        date_el = soup.select_one(".se_publishDate") or soup.select_one(".blog_date")
        published_at = date_el.get_text(" ", strip=True) if date_el else ""

        # 본문 컨테이너 탐색 (SmartEditor ONE .se-main-container 또는 구 에디터 #viewTypeSelector / #postViewArea)
        container = (
            soup.select_one(".se-main-container")
            or soup.select_one("#viewTypeSelector")
            or soup.select_one("#postViewArea")
            or soup.select_one(".post_ct")
        )

        if not container:
            raise ValueError("포스팅 본문 영역을 찾을 수 없습니다 (비공개 글이거나 삭제된 글일 수 있습니다).")

        # 미디어 및 구성요소 카운트
        content_images = container.select("img.se-image-resource, .se-module-image img")
        sticker_images = container.select("img.se-sticker-image, .se-module-sticker img")
        if not content_images and not sticker_images:
            all_imgs = container.find_all("img")
            content_images = [img for img in all_imgs if "sticker" not in (img.get("src") or "").lower()]

        video_count = len(container.select(".se-module-video, .se-video, iframe[src*=' video'], video"))
        map_count = len(container.select(".se-module-map, .se-map, .se-placesMap"))
        quote_count = len(container.select(".se-quotation, blockquote"))
        subheading_count = len(container.select(".se-sectionTitle, h2, h3, h4"))

        links = []
        for a in container.find_all("a", href=True):
            href = a["href"].strip()
            if href and not href.startswith("#") and not href.startswith("javascript"):
                links.append(href)
        unique_links = list(dict.fromkeys(links))

        # 문단별 텍스트 추출
        text_modules = container.select(".se-text-paragraph")
        if text_modules:
            paragraphs = [
                p.get_text(" ", strip=True)
                for p in text_modules
                if p.get_text(" ", strip=True)
            ]
            body_text = "\n\n".join(paragraphs)
        else:
            body_text = container.get_text("\n", strip=True)

        return {
            "blog_id": blog_id,
            "log_no": log_no,
            "post_url": f"https://blog.naver.com/{blog_id}/{log_no}",
            "title": title,
            "category": category,
            "published_at": published_at,
            "body_text": body_text,
            "structure": {
                "image_count": len(content_images),
                "sticker_count": len(sticker_images),
                "video_count": video_count,
                "map_count": map_count,
                "quote_count": quote_count,
                "subheading_count": subheading_count,
                "link_count": len(unique_links),
                "links": unique_links[:10],
            },
        }
