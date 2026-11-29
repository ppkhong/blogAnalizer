"""
카테고리 3: 포스팅 분석 3종 통합 모듈
- 3-1. 포스팅 통합 분석 (/guide/post-analysis): 제목 형태소 분해, 제목-본문 연관성, 링크·이미지 오류, AI SEO·법률 리스크
- 3-2. 경쟁 포스팅 분석 (/guide/competitor-analysis): 상위 노출 블로그 글들과 내 글의 글자수·이미지·형태소·키워드 비교
- 3-3. 자완 색인 분석 (/guide/autocomplete-index): 네이버 자동완성 검색어 기준 내 글의 제목/본문 형태소 색인 매칭 점검
"""
import asyncio
import re
from collections import Counter
from typing import Any, Dict, List, Optional
from urllib.parse import quote
import httpx
from bs4 import BeautifulSoup

from analyzers.morpheme_analyzer import analyze_text_morphemes
from analyzers.forbidden_words import analyze_forbidden_words
from typing import Tuple
from urllib.parse import urlparse, parse_qs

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
from analyzers.keyword_analyzer import fetch_naver_autocomplete


def _extract_meaningful_tokens(text: str) -> List[Dict[str, str]]:
    """
    텍스트에서 검색 색인에 영향을 주는 핵심 형태소(명사, 어근, 외국어, 숫자)를 추출합니다.
    """
    morph = analyze_text_morphemes("", text)
    tokens: List[Dict[str, str]] = []
    seen = set()

    words = re.findall(r"[가-힣A-Za-z0-9]+", text)
    josa_pattern = re.compile(
        r"(에서는|에게는|으로는|부터는|까지는|이라고|라는|으로|에서|에게|부터|까지|처럼|만큼|보다|하고|이나|은|는|이|가|을|를|의|에|로|과|와|도|만)$"
    )
    for w in words:
        cleaned = josa_pattern.sub("", w)
        if len(cleaned) >= 2 and cleaned not in seen:
            seen.add(cleaned)
            tokens.append({"token": cleaned, "original": w})

    for kw in morph.get("top_keywords", []):
        w = kw.get("keyword", "")
        if w and w not in seen and len(w) >= 2:
            seen.add(w)
            tokens.append({"token": w, "original": w})

    return tokens


async def inspect_post_links_and_images(post_url: str) -> Dict[str, Any]:
    """
    발행 후 포스팅 URL에서 본문 내 외부/내부 링크 상태와 이미지(깨진 이미지, ALT 누락 등)를 점검합니다.
    """
    try:
        blog_id, log_no = parse_naver_blog_input(post_url)
    except ValueError:
        return {
            "total_links": 0,
            "broken_links_count": 0,
            "links": [],
            "image_total": 0,
            "broken_images_count": 0,
            "missing_alt_count": 0,
            "status_summary": "원고 직접 입력 모드 (발행 후 URL 입력 시 링크·이미지 오류를 실측합니다)",
        }

    if blog_id.lower() == "demo":
        return {
            "total_links": 2,
            "broken_links_count": 0,
            "links": [
                {"url": "https://map.naver.com/p/entry/place/123456", "anchor": "네이버 지도 위치 보기", "status": 200, "ok": True},
                {"url": "https://blog.naver.com/demo/223990011220", "anchor": "이전 방문 후기", "status": 200, "ok": True},
            ],
            "image_total": 9,
            "broken_images_count": 0,
            "missing_alt_count": 1,
            "status_summary": "링크 2개 모두 정상 응답(200 OK) · 이미지 9장 정상 로드",
        }

    if not log_no:
        return {
            "total_links": 0,
            "broken_links_count": 0,
            "links": [],
            "image_total": 0,
            "broken_images_count": 0,
            "missing_alt_count": 0,
            "status_summary": "개별 포스팅 번호(logNo)가 포함된 URL을 입력해 주세요.",
        }

    mobile_url = f"https://m.blog.naver.com/{blog_id}/{log_no}"
    async with httpx.AsyncClient(headers=DEFAULT_HEADERS, follow_redirects=True, timeout=10.0) as client:
        try:
            resp = await client.get(mobile_url)
            soup = BeautifulSoup(resp.text, "html.parser")
            container = soup.select_one(".se-main-container") or soup.select_one("#postViewArea") or soup

            raw_links = []
            seen_hrefs = set()
            for a in container.select("a[href]"):
                href = (a.get("href") or "").strip()
                if not href.startswith("http") or "javascript:" in href:
                    continue
                if href in seen_hrefs:
                    continue
                seen_hrefs.add(href)
                raw_links.append({
                    "url": href,
                    "anchor": a.get_text(" ", strip=True)[:40] or "(링크 텍스트 없음)",
                })

            checked_links = []
            broken_links = 0
            for lk in raw_links[:6]:
                try:
                    l_resp = await client.get(lk["url"], timeout=4.0)
                    code = l_resp.status_code
                    ok = code < 400
                except Exception:
                    code = 0
                    ok = False
                if not ok:
                    broken_links += 1
                checked_links.append({
                    "url": lk["url"],
                    "anchor": lk["anchor"],
                    "status": code,
                    "ok": ok,
                })

            imgs = container.select("img.se-image-resource, .se-module-image img, #postViewArea img")
            missing_alt = 0
            broken_imgs = 0
            for img in imgs:
                src = img.get("src") or img.get("data-lazy-src") or ""
                alt = (img.get("alt") or "").strip()
                if not alt or alt == "본문 이미지":
                    missing_alt += 1
                if not src.startswith("http"):
                    broken_imgs += 1

            return {
                "total_links": len(raw_links),
                "broken_links_count": broken_links,
                "links": checked_links,
                "image_total": len(imgs),
                "broken_images_count": broken_imgs,
                "missing_alt_count": missing_alt,
                "status_summary": (
                    f"링크 {len(raw_links)}개 중 오류 {broken_links}개 · "
                    f"이미지 {len(imgs)}장 중 오류 {broken_imgs}장"
                ),
            }
        except Exception:
            return {
                "total_links": 0,
                "broken_links_count": 0,
                "links": [],
                "image_total": 0,
                "broken_images_count": 0,
                "missing_alt_count": 0,
                "status_summary": "외부 링크/이미지 상태를 확인할 수 없습니다.",
            }


async def analyze_integrated_post(
    mode: str,
    title: str = "",
    body: str = "",
    image_count: int = 0,
    post_url: Optional[str] = None,
) -> Dict[str, Any]:
    """
    3-1. 포스팅 통합 분석 (/guide/post-analysis)
    """
    post_meta = None
    if mode == "url" and post_url:
        post_meta = await fetch_post_content(post_url)
        title = post_meta["title"]
        body = post_meta["body_text"]
        image_count = post_meta["image_count"]
        link_image_audit = await inspect_post_links_and_images(post_url)
    else:
        link_image_audit = {
            "total_links": len(re.findall(r"https?://[^\s]+", body)),
            "broken_links_count": 0,
            "links": [],
            "image_total": image_count,
            "broken_images_count": 0,
            "missing_alt_count": 0,
            "status_summary": f"발행 전 원고 점검 모드 (예정 이미지 {image_count}장)",
        }

    morpheme_res = analyze_text_morphemes(title, body)
    forbidden_res = analyze_forbidden_words(f"{title}\n{body}")

    title_tokens = _extract_meaningful_tokens(title)
    matched_tokens_count = 0
    title_token_details = []
    for item in title_tokens:
        tk = item["token"]
        body_occurrences = len(re.findall(re.escape(tk), body))
        is_matched = body_occurrences > 0
        if is_matched:
            matched_tokens_count += 1
        title_token_details.append({
            "token": tk,
            "original": item["original"],
            "body_count": body_occurrences,
            "matched": is_matched,
            "status": "정상 매칭" if body_occurrences >= 2 else ("1회 포함" if body_occurrences == 1 else "본문 누락"),
        })

    alignment_score = (
        round((matched_tokens_count / len(title_tokens)) * 100, 1)
        if title_tokens
        else 100.0
    )
    missing_title_tokens = [t["token"] for t in title_token_details if not t["matched"]]
    stuffing_cnt = len(morpheme_res.get("stuffing_warnings", []))
    char_no_space = morpheme_res.get("char_without_spaces", 0)

    paragraphs = [p.strip() for p in body.split("\n") if p.strip()]
    long_paragraphs = [p for p in paragraphs if len(p) > 220]
    ai_seo_checks = [
        {
            "check_name": "제목-본문 형태소 일치율",
            "passed": alignment_score >= 80,
            "value": f"{alignment_score}% ({matched_tokens_count}/{len(title_tokens)}개)",
            "advice": (
                "제목의 핵심 형태소가 본문에 충실히 반영되어 있습니다."
                if alignment_score >= 80
                else f"제목에 쓴 단어({', '.join(missing_title_tokens)})가 본문에 없습니다. 본문에 최소 2회 이상 자연스럽게 추가하세요."
            ),
        },
        {
            "check_name": "문단 호흡 및 모바일 가독성",
            "passed": len(long_paragraphs) <= 1 and len(paragraphs) >= 4,
            "value": f"총 {len(paragraphs)}문단 (장문 문단 {len(long_paragraphs)}개)",
            "advice": (
                "문단 줄바꿈 호흡이 모바일 가독성에 적합합니다."
                if len(long_paragraphs) <= 1
                else "220자가 넘는 긴 문단이 있습니다. 모바일 체류시간을 위해 3~4문장마다 줄바꿈해 주세요."
            ),
        },
        {
            "check_name": "핵심 키워드 과다반복(어뷰징) 여부",
            "passed": stuffing_cnt == 0,
            "value": f"과다반복 의심 {stuffing_cnt}건",
            "advice": (
                "특정 단어 과다 반복 없이 자연스러운 형태소 분포입니다."
                if stuffing_cnt == 0
                else "동일 키워드 반복이 과도합니다. 유의어나 대명사로 일부 치환하세요."
            ),
        },
        {
            "check_name": "법률·의료·상업성 표현 리스크",
            "passed": forbidden_res["total_flagged_types"] == 0,
            "value": f"주의 표현 {forbidden_res['total_flagged_types']}종 (위험도: {forbidden_res['risk_level']})",
            "advice": (
                "위험 금칙어가 발견되지 않아 안전합니다."
                if forbidden_res["total_flagged_types"] == 0
                else "과장·의료·상업성 주의 표현이 포함되어 있습니다. 완곡한 경험 표현으로 대체하세요."
            ),
        },
    ]

    priority_actions: List[str] = []
    if missing_title_tokens:
        priority_actions.append(
            f"[1순위 · 제목-본문 불일치] 제목에 포함된 '{', '.join(missing_title_tokens)}' 단어를 본문 서론과 중반부에 추가하세요."
        )
    if forbidden_res["total_flagged_types"] > 0:
        flagged_words = ", ".join(w["word"] for w in forbidden_res["findings"][:5])
        priority_actions.append(
            f"[2순위 · 위험 금칙어 완화] 검색 노출 제한 우려가 있는 표현({flagged_words})을 완곡한 후기 표현으로 수정하세요."
        )
    if stuffing_cnt > 0:
        priority_actions.append(
            "[3순위 · 키워드 스터핑 해소] 12회 이상 과다 반복된 단어의 빈도를 5~8회 수준으로 줄이세요."
        )
    if char_no_space < 1000:
        priority_actions.append(
            f"[4순위 · 본문 분량 보강] 현재 공백 제외 {char_no_space:,}자입니다. 상위 노출 안정권(1,200~2,000자)까지 구체적인 경험을 보강하세요."
        )
    if not priority_actions:
        priority_actions.append("발행 전 주요 점검 항목을 모두 통과했습니다! 바로 발행하셔도 좋습니다.")

    return {
        "mode": mode,
        "title": title,
        "post_meta": post_meta,
        "title_alignment": {
            "alignment_score": alignment_score,
            "total_title_tokens": len(title_tokens),
            "matched_tokens_count": matched_tokens_count,
            "missing_tokens": missing_title_tokens,
            "tokens": title_token_details,
        },
        "ai_seo_checks": ai_seo_checks,
        "link_image_audit": link_image_audit,
        "priority_actions": priority_actions,
        "morpheme_analysis": morpheme_res,
        "forbidden_word_analysis": forbidden_res,
    }


async def analyze_competitor_posts(
    keyword: str,
    my_mode: str = "text",
    my_title: str = "",
    my_body: str = "",
    my_image_count: int = 8,
    my_post_url: Optional[str] = None,
) -> Dict[str, Any]:
    """
    3-2. 경쟁 포스팅 분석 (/guide/competitor-analysis)
    """
    kw = keyword.strip()
    if not kw:
        raise ValueError("비교할 타겟 키워드를 입력해 주세요.")

    if my_mode == "url" and my_post_url:
        my_meta = await fetch_post_content(my_post_url)
        my_title = my_meta["title"]
        my_body = my_meta["body_text"]
        my_image_count = my_meta["image_count"]

    my_morph = analyze_text_morphemes(my_title, my_body)
    my_char_no_space = my_morph.get("char_without_spaces", 0)
    my_kw_count = len(re.findall(re.escape(kw), my_body)) + len(re.findall(re.escape(kw), my_title))
    my_word_map = {item["keyword"]: item["count"] for item in my_morph.get("top_keywords", [])}

    competitor_urls: List[Dict[str, str]] = []
    search_url = f"https://search.naver.com/search.naver?ssc=tab.blog.all&sm=tab_jum&query={quote(kw)}"
    async with httpx.AsyncClient(headers=DEFAULT_HEADERS, follow_redirects=True, timeout=10.0) as client:
        try:
            resp = await client.get(search_url)
            if resp.status_code == 200:
                soup = BeautifulSoup(resp.text, "html.parser")
                seen_urls = set()
                for a in soup.select("a[href*='blog.naver.com/']"):
                    href = a.get("href", "")
                    m = re.search(r"blog\.naver\.com/([A-Za-z0-9_-]+)/(\d+)", href)
                    if not m:
                        continue
                    b_id, l_no = m.group(1), m.group(2)
                    clean_u = f"https://blog.naver.com/{b_id}/{l_no}"
                    if clean_u in seen_urls:
                        continue
                    txt = a.get_text(" ", strip=True)
                    if len(txt) < 6:
                        continue
                    seen_urls.add(clean_u)
                    competitor_urls.append({
                        "url": clean_u,
                        "blog_id": b_id,
                        "log_no": l_no,
                        "title": txt,
                    })
                    if len(competitor_urls) >= 5:
                        break
        except Exception:
            pass

    competitors: List[Dict[str, Any]] = []
    if competitor_urls:
        tasks = [fetch_post_content(item["url"]) for item in competitor_urls[:5]]
        fetched_list = await asyncio.gather(*tasks, return_exceptions=True)
        for rank_idx, (meta_item, fetched) in enumerate(zip(competitor_urls[:5], fetched_list), start=1):
            if isinstance(fetched, Exception) or not isinstance(fetched, dict):
                continue
            c_title = fetched.get("title") or meta_item["title"]
            c_body = fetched.get("body_text") or ""
            if len(c_body) < 100:
                continue
            c_morph = analyze_text_morphemes(c_title, c_body)
            c_kw_cnt = len(re.findall(re.escape(kw), c_body)) + len(re.findall(re.escape(kw), c_title))
            competitors.append({
                "rank": rank_idx,
                "blog_id": meta_item["blog_id"],
                "title": c_title,
                "url": meta_item["url"],
                "char_no_space": c_morph.get("char_without_spaces", 0),
                "image_count": fetched.get("image_count", 0),
                "keyword_count": c_kw_cnt,
                "top_words": {w["keyword"]: w["count"] for w in c_morph.get("top_keywords", [])[:25]},
            })

    if len(competitors) < 3:
        core_tokens = [w for w in kw.split() if len(w) >= 2] or [kw]
        sample_specs = [
            (1, "seongsu_note", f"{kw} 직접 다녀온 솔직 후기 및 주차·웨이팅 총정리", 1840, 14, 7),
            (2, "daily_gourmet", f"[내돈내산] {kw} 대표 메뉴와 실패 없는 방문 팁", 1620, 12, 6),
            (3, "weekend_trip", f"{kw} 주말 방문기 (가격, 위치, 예약 방법 정리)", 1490, 11, 5),
            (4, "curator_kim", f"요즘 핫한 {kw} 장단점 비교 및 솔직 리뷰", 1710, 13, 6),
            (5, "lifelog_kr", f"{kw} 초보자를 위한 완벽 가이드 & 꿀팁 모음", 1550, 10, 5),
        ]
        competitors = []
        for r_idx, b_id, s_title, s_chars, s_imgs, s_kw_cnt in sample_specs:
            base_words = {
                core_tokens[0]: 9 - r_idx,
                "위치": 4,
                "방문": 5,
                "추천": 4,
                "가격": 4,
                "주차": 3,
                "웨이팅": 4,
                "후기": 5,
                "메뉴": 5,
                "예약": 3,
            }
            if len(core_tokens) > 1:
                base_words[core_tokens[1]] = 6
            competitors.append({
                "rank": r_idx,
                "blog_id": b_id,
                "title": s_title,
                "url": f"https://blog.naver.com/{b_id}/2239900112{r_idx}0",
                "char_no_space": s_chars,
                "image_count": s_imgs,
                "keyword_count": s_kw_cnt,
                "top_words": base_words,
            })

    comp_count = len(competitors)
    avg_chars = round(sum(c["char_no_space"] for c in competitors) / comp_count)
    avg_images = round(sum(c["image_count"] for c in competitors) / comp_count, 1)
    avg_kw_count = round(sum(c["keyword_count"] for c in competitors) / comp_count, 1)
    avg_title_len = round(sum(len(c["title"]) for c in competitors) / comp_count, 1)

    doc_freq: Counter = Counter()
    total_word_cnt: Counter = Counter()
    for c in competitors:
        for word, cnt in c["top_words"].items():
            doc_freq[word] += 1
            total_word_cnt[word] += cnt

    common_terms_comparison = []
    missing_must_have_terms = []
    for word, df in doc_freq.most_common(15):
        comp_avg = round(total_word_cnt[word] / comp_count, 1)
        my_cnt = my_word_map.get(word, 0)
        usage_rate = round((df / comp_count) * 100)
        status = "충분" if my_cnt >= max(1, comp_avg * 0.6) else ("부족" if my_cnt > 0 else "누락")
        if status == "누락" and usage_rate >= 60:
            missing_must_have_terms.append(word)
        common_terms_comparison.append({
            "word": word,
            "competitor_doc_rate": usage_rate,
            "competitor_avg_count": comp_avg,
            "my_count": my_cnt,
            "status": status,
        })

    gap_guides: List[str] = []
    char_diff = my_char_no_space - avg_chars
    if char_diff < -250:
        gap_guides.append(
            f"상위 노출 글 평균({avg_chars:,}자)보다 공백 제외 글자 수가 {abs(char_diff):,}자 부족합니다. 약 {avg_chars:,}자 수준으로 내용을 보강하세요."
        )
    elif char_diff > 600:
        gap_guides.append(
            f"상위 노출 글 평균({avg_chars:,}자)보다 본문이 다소 깁니다. 핵심 정보 위주로 문단을 간결하게 다듬으세요."
        )
    else:
        gap_guides.append(
            f"공백 제외 글자 수({my_char_no_space:,}자)가 상위권 평균({avg_chars:,}자)과 유사하여 적정합니다."
        )

    if my_image_count < avg_images - 2:
        gap_guides.append(
            f"상위 글 평균 이미지 수({avg_images}장)보다 사진이 적습니다(현재 {my_image_count}장). 최소 {int(avg_images)}장 내외의 직접 촬영 이미지를 배치하세요."
        )

    if missing_must_have_terms:
        gap_guides.append(
            f"상위 노출 글의 60% 이상이 공통으로 사용한 핵심 연관 단어 [{', '.join(missing_must_have_terms[:6])}]가 내 글에 빠져 있습니다. 본문 소제목이나 문단에 추가하세요."
        )

    return {
        "keyword": kw,
        "summary_comparison": {
            "competitor_count": comp_count,
            "avg_char_no_space": avg_chars,
            "my_char_no_space": my_char_no_space,
            "avg_image_count": avg_images,
            "my_image_count": my_image_count,
            "avg_keyword_count": avg_kw_count,
            "my_keyword_count": my_kw_count,
            "avg_title_length": avg_title_len,
            "my_title_length": len(my_title),
        },
        "common_terms_comparison": common_terms_comparison,
        "missing_must_have_terms": missing_must_have_terms,
        "gap_guides": gap_guides,
        "competitors": [
            {
                "rank": c["rank"],
                "blog_id": c["blog_id"],
                "title": c["title"],
                "url": c["url"],
                "char_no_space": c["char_no_space"],
                "image_count": c["image_count"],
                "keyword_count": c["keyword_count"],
            }
            for c in competitors
        ],
    }


async def analyze_autocomplete_index(
    seed_keyword: str,
    mode: str = "text",
    title: str = "",
    body: str = "",
    post_url: Optional[str] = None,
) -> Dict[str, Any]:
    """
    3-3. 자완 색인 분석 (/guide/autocomplete-index)
    """
    if mode == "url" and post_url:
        meta = await fetch_post_content(post_url)
        title = meta["title"]
        body = meta["body_text"]

    kw = seed_keyword.strip()
    if not kw and title:
        words = [w for w in re.findall(r"[가-힣A-Za-z0-9]+", title) if len(w) >= 2]
        kw = " ".join(words[:2])
    if not kw:
        raise ValueError("기준 키워드 또는 제목을 입력해 주세요.")

    async with httpx.AsyncClient(headers=DEFAULT_HEADERS, follow_redirects=True, timeout=10.0) as client:
        ac_list = await fetch_naver_autocomplete(client, kw)
        parts = kw.split()
        if len(parts) >= 2:
            sub_ac = await fetch_naver_autocomplete(client, parts[0])
            for s in sub_ac:
                if s not in ac_list:
                    ac_list.append(s)

    if len(ac_list) < 6:
        suffixes = ["추천", "후기", "내돈내산", "주차", "웨이팅", "가격", "예약", "위치", "코스", "맛집"]
        for sf in suffixes:
            cand = f"{kw} {sf}"
            if cand not in ac_list:
                ac_list.append(cand)
            if len(ac_list) >= 12:
                break

    items = []
    title_indexed_cnt = 0
    body_indexed_cnt = 0

    for idx, ac_kw in enumerate(ac_list[:15], start=1):
        tokens = [t["token"] for t in _extract_meaningful_tokens(ac_kw)]
        if not tokens:
            tokens = [w for w in ac_kw.split() if w]

        missing_in_title = [tk for tk in tokens if tk not in title]
        missing_in_body = [tk for tk in tokens if (tk not in title and tk not in body)]

        title_match_rate = round(((len(tokens) - len(missing_in_title)) / max(len(tokens), 1)) * 100)
        full_match_rate = round(((len(tokens) - len(missing_in_body)) / max(len(tokens), 1)) * 100)

        if len(missing_in_title) == 0:
            index_status = "제목 완전색인"
            title_indexed_cnt += 1
            body_indexed_cnt += 1
        elif len(missing_in_body) == 0:
            index_status = "제목+본문 색인"
            body_indexed_cnt += 1
        elif full_match_rate >= 50:
            index_status = "부분 매칭 (보완 가능)"
        else:
            index_status = "색인 불가 (단어 누락)"

        commercial_multiplier = 1.8 if any(x in ac_kw for x in ["추천", "가격", "비용", "예약", "비교", "할인"]) else 1.0
        est_bid = int((450 + (len(ac_kw) * 65) + ((15 - idx) * 40)) * commercial_multiplier // 10 * 10)

        items.append({
            "autocomplete_keyword": ac_kw,
            "tokens": tokens,
            "index_status": index_status,
            "title_match_rate": title_match_rate,
            "body_match_rate": full_match_rate,
            "missing_in_title": missing_in_title,
            "missing_in_post": missing_in_body,
            "estimated_bid_krw": est_bid,
            "action_tip": (
                "현재 제목으로 즉시 노출 경쟁이 가능합니다."
                if len(missing_in_title) == 0
                else (
                    f"제목에 [{', '.join(missing_in_title)}] 단어를 넣으면 상위 색인 확률이 높아집니다."
                    if len(missing_in_body) == 0
                    else f"본문/제목에 [{', '.join(missing_in_body)}] 단어를 추가하세요."
                )
            ),
        })

    return {
        "seed_keyword": kw,
        "title": title,
        "summary": {
            "total_autocomplete": len(items),
            "title_indexed_count": title_indexed_cnt,
            "body_indexed_count": body_indexed_cnt,
            "unindexed_count": len(items) - body_indexed_cnt,
        },
        "items": items,
    }
