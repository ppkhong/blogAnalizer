"""
네이버 공식 API 연동 클라이언트 & 네이버 공식 32개 블로그 분야 / 20개 인플루언서 분야 마스터 데이터
- 네이버 검색광고 API (/keywordstool, /estimate/average-position-bid/keyword)
- 네이버 오픈 API (/v1/search/blog.json)
- 백엔드 .env 영구 설정 저장 및 조회
"""
import asyncio
import base64
import hashlib
import hmac
import json
import os
import re
import time
from typing import Any, Dict, List, Optional
from urllib.parse import quote
import httpx

ENV_FILE_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env")

# =====================================================================
# 1. 네이버 블로그 공식 4대 대분류 · 32개 세부 분야 전체 목록 및 분야별 대표 시드 키워드
# =====================================================================
NAVER_BLOG_CATEGORY_GROUPS: Dict[str, List[str]] = {
    "엔터테인먼트·예술": [
        "문학·책",
        "영화",
        "미술·디자인",
        "공연·전시",
        "음악",
        "드라마",
        "스타·연예인",
        "만화·애니",
        "방송",
    ],
    "생활·노하우·쇼핑": [
        "일상·생각",
        "육아·결혼",
        "반려동물",
        "좋은글·이미지",
        "패션·미용",
        "인테리어·DIY",
        "요리·레시피",
        "상품리뷰",
        "원예·재배",
    ],
    "취미·여가·여행": [
        "게임",
        "스포츠",
        "사진",
        "자동차",
        "취미",
        "국내여행",
        "세계여행",
        "맛집",
    ],
    "지식·동향": [
        "IT·컴퓨터",
        "사회·정치",
        "건강·의학",
        "비즈니스·경제",
        "어학·외국어",
        "교육·학문",
    ],
}

ALL_NAVER_BLOG_CATEGORIES: List[str] = [
    cat for group in NAVER_BLOG_CATEGORY_GROUPS.values() for cat in group
]

BLOG_CATEGORY_SEEDS: Dict[str, List[str]] = {
    "문학·책": ["베스트셀러 소설 추천", "독서노트 작성법", "전자책 리더기 비교"],
    "영화": ["주말 볼만한 영화 추천", "아이맥스 명당 좌석", "넷플릭스 신작 영화 후기"],
    "미술·디자인": ["아이패드 드로잉 브러쉬", "컬러팔레트 조합 사이트", "전시회 도슨트 예약"],
    "공연·전시": ["서울 주말 무료 전시회", "뮤지컬 예매 취소표 팁", "예술의전당 주차 요금"],
    "음악": ["작업할때 듣기좋은 플레이리스트", "바이닐 LP 턴테이블 입문", "내한공연 티켓팅 팁"],
    "드라마": ["주말드라마 등장인물 관계도", "OTT 오리지널 드라마 추천", "드라마 촬영지 카페"],
    "스타·연예인": ["콘서트 응원봉 배터리 준비물", "팬미팅 시야 후기", "아이돌 공항패션 정보"],
    "만화·애니": ["주말 정주행 웹툰 추천", "애니메이션 극장판 특전", "피규어 장식장 조명"],
    "방송": ["예능 촬영지 맛집 정리", "교양 프로그램 다시보기", "라디오 사연 당첨 후기"],
    "일상·생각": ["미라클모닝 루틴 후기", "직장인 노션 템플릿 정리", "다이어리 꾸미기 스티커"],
    "육아·결혼": ["신생아 밤수유 끊기 시기", "돌잔치 답례품 내돈내산", "웨딩홀 투어 체크리스트"],
    "반려동물": ["강아지 슬개골탈구 예방 매트", "고양이 자동화장실 모래 추천", "애견동반 식당 예약"],
    "좋은글·이미지": ["아침 긍정 명언 모음", "생일축하 인사말 문구", "스마트폰 감성 배경화면"],
    "패션·미용": ["봄웜라이트 데일리 립 추천", "퍼스널컬러 진단 후기", "남자 여름 린넨셔츠 코디"],
    "인테리어·DIY": ["원룸 공간분리 가벽 설치", "셀프 줄눈시공 준비물", "거실 간접조명 전구색"],
    "요리·레시피": ["스테이크 굽기 시간 온도", "오트밀 다이어트 레시피", "에어프라이어 통삼겹 시간"],
    "상품리뷰": ["로봇청소기 직배수 설치 단점", "식기세척기 고체세제 비교", "모션데스크 내돈내산 후기"],
    "원예·재배": ["몬스테라 분갈이 흙 배합", "베란다 상추 키우기 물주기", "실내 공기정화식물 추천"],
    "게임": ["스팀 협동게임 2인용 추천", "닌텐도 스위치 가족게임", "게이밍 마우스 그립감 비교"],
    "스포츠": ["러닝화 입문자 쿠션화 추천", "배드민턴 라켓 무게 선택", "실내 클라이밍 일일체험"],
    "사진": ["미러리스 카메라 입문 추천", "필름카메라 현상소 스캔", "인물사진 보정 라이트룸"],
    "자동차": ["장기렌트카 무보증 견적 비교", "전기차 보조금 신청방법", "타이어 교체주기 확인법"],
    "취미": ["도자기 원데이클래스 후기", "가죽공예 카드지갑 만들기", "뜨개질 코바늘 기초 도안"],
    "국내여행": ["강릉 오션뷰 독채 펜션", "경주 황리단길 한옥스테이 주차", "제주 서귀포 아이와 갈만한곳"],
    "세계여행": ["후쿠오카 2박3일 자유여행 경비", "오사카 유니버설 익스프레스", "트래블로그 카드 환전 팁"],
    "맛집": ["성수동 브런치 카페 주차", "망원동 소금빵 디저트 맛집", "광화문 직장인 점심 혼밥"],
    "IT·컴퓨터": ["맥북 프로 M4 개발자 세팅", "아이패드 에어 필기감 비교", "모니터암 듀얼 설치 방법"],
    "사회·정치": ["청년월세 특별지원 신청자격", "실업급여 수급조건 계산기", "주민등록등본 인터넷발급"],
    "건강·의학": ["임플란트 가격 비교 주의사항", "종합건강검진 대장내시경 준비", "루테인 오메가3 복용시간"],
    "비즈니스·경제": ["청년도약계좌 중도해지 이자", "미국 배당주 ETF 월배당 세금", "ISA 계좌 만기 연장 방법"],
    "어학·외국어": ["토익스피킹 독학 2주 공부법", "오픽 AL 만능 템플릿 정리", "일본어 JLPT N2 단어장"],
    "교육·학문": ["사회복지사 2급 자격증 취득방법", "컴퓨터활용능력 1급 실기 기출", "초등 화상영어 비교 후기"],
}

# =====================================================================
# 2. 네이버 인플루언서 공식 20개 분야 전체 목록 (`in.naver.com`)
# =====================================================================
NAVER_INFLUENCER_CATEGORIES: List[str] = [
    "여행",
    "푸드",
    "뷰티",
    "리빙",
    "육아",
    "패션",
    "경제/비즈니스",
    "운동/레저",
    "동물/펫",
    "IT테크",
    "공연/전시/예술",
    "어학/교육",
    "도서",
    "게임",
    "생활건강",
    "자동차",
    "프로스포츠",
    "영화",
    "방송/연예",
    "대중음악",
]

INFLUENCER_CATEGORY_SEEDS: Dict[str, List[str]] = {
    "여행": ["강릉 독채 펜션", "경주 한옥스테이 추천", "후쿠오카 료칸 가성비"],
    "푸드": ["성수동 브런치", "잠실 오마카세 런치", "망원동 소금빵 맛집"],
    "뷰티": ["올리브영 선크림 추천", "민감성 수분크림 성분", "봄웜 데일리 립"],
    "리빙": ["로봇청소기 직배수", "모션데스크 내돈내산", "식기세척기 세제 비교"],
    "육아": ["신생아 카시트 추천", "아기 이유식 큐브 용기", "휴대용 유모차 기내반입"],
    "패션": ["여름 린넨 셔츠 코디", "하객룩 원피스 브랜드", "데일리 가죽 토트백"],
    "경제/비즈니스": ["미국 배당주 ETF 추천", "ISA 계좌 절세 방법", "개인사업자 종합소득세"],
    "운동/레저": ["초보 러닝화 추천", "캠핑 왜건 폴딩카트", "실내 자전거 층간소음"],
    "동물/펫": ["강아지 관절 영양제", "고양이 정수기 필터", "애견동반 독채 펜션"],
    "IT테크": ["맥북 프로 M4", "아이패드 미니7 후기", "로지텍 버티컬 마우스"],
    "공연/전시/예술": ["서울 주말 전시회 추천", "뮤지컬 좌석 시야", "국립현대미술관 예약"],
    "어학/교육": ["오픽 독학 공부법", "초등 화상영어 추천", "아이패드 영어원서 필기"],
    "도서": ["자기계발 베스트셀러", "경제경영 필독서 추천", "독서모임 발제문 예시"],
    "게임": ["스팀 멀티게임 추천", "닌텐도 스위치 신작", "게이밍 키보드 타건감"],
    "생활건강": ["루테인 지아잔틴 추천", "손목터널증후군 보호대", "수면 안대 암막 후기"],
    "자동차": ["신차 장기렌트 비교", "전기차 충전카드 혜택", "셀프세차 초보 순서"],
    "프로스포츠": ["프로야구 직관 명당 좌석", "잠실야구장 먹거리 추천", "유니폼 마킹 세탁법"],
    "영화": ["주말 개봉 영화 후기", "돌비시네마 상영관 비교", "넷플릭스 스릴러 추천"],
    "방송/연예": ["화제의 예능 촬영지", "주말드라마 줄거리 요약", "콘서트 티켓팅 준비물"],
    "대중음악": ["인디밴드 페스티벌 일정", "블루투스 스피커 음질", "입문용 통기타 추천"],
}


# =====================================================================
# 3. 전역 API 키 관리 (.env 파일 읽기 / 쓰기)
# =====================================================================
def load_env_config() -> Dict[str, str]:
    cfg = {
        "NAVER_AD_API_KEY": os.getenv("NAVER_AD_API_KEY", ""),
        "NAVER_AD_SECRET_KEY": os.getenv("NAVER_AD_SECRET_KEY", ""),
        "NAVER_AD_CUSTOMER_ID": os.getenv("NAVER_AD_CUSTOMER_ID", ""),
        "NAVER_CLIENT_ID": os.getenv("NAVER_CLIENT_ID", ""),
        "NAVER_CLIENT_SECRET": os.getenv("NAVER_CLIENT_SECRET", ""),
        "GEMINI_API_KEY": os.getenv("GEMINI_API_KEY", ""),
    }
    if os.path.exists(ENV_FILE_PATH):
        try:
            with open(ENV_FILE_PATH, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line or line.startswith("#") or "=" not in line:
                        continue
                    k, v = line.split("=", 1)
                    k = k.strip()
                    v = v.strip().strip('"').strip("'")
                    if k in cfg and v:
                        cfg[k] = v
                        os.environ[k] = v
        except Exception:
            pass
    return cfg


def save_env_config(updates: Dict[str, Optional[str]]) -> Dict[str, Any]:
    cfg = load_env_config()
    for k, v in updates.items():
        if v is not None and k in cfg:
            cfg[k] = v.strip()
            os.environ[k] = cfg[k]

    lines = [f'{k}="{v}"' for k, v in cfg.items()]
    with open(ENV_FILE_PATH, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    return get_api_status()


def clear_env_config(group: str = "all") -> Dict[str, Any]:
    cfg = load_env_config()
    target_keys = []
    if group == "searchad":
        target_keys = ["NAVER_AD_API_KEY", "NAVER_AD_SECRET_KEY", "NAVER_AD_CUSTOMER_ID"]
    elif group == "openapi":
        target_keys = ["NAVER_CLIENT_ID", "NAVER_CLIENT_SECRET"]
    elif group == "gemini":
        target_keys = ["GEMINI_API_KEY"]
    else:
        target_keys = list(cfg.keys())

    for k in target_keys:
        cfg[k] = ""
        os.environ[k] = ""

    lines = [f'{k}="{v}"' for k, v in cfg.items()]
    with open(ENV_FILE_PATH, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    return get_api_status()


def get_api_status() -> Dict[str, Any]:
    """
    보안 정책: 저장된 API 키의 원문이나 마스킹 문자열을 화면/응답에 절대 노출하지 않으며,
    오직 등록 여부(True/False)만 반환합니다.
    """
    cfg = load_env_config()
    has_searchad = bool(
        cfg["NAVER_AD_API_KEY"] and cfg["NAVER_AD_SECRET_KEY"] and cfg["NAVER_AD_CUSTOMER_ID"]
    )
    has_openapi = bool(cfg["NAVER_CLIENT_ID"] and cfg["NAVER_CLIENT_SECRET"])
    has_gemini = bool(cfg["GEMINI_API_KEY"])
    return {
        "searchad_configured": has_searchad,
        "openapi_configured": has_openapi,
        "gemini_configured": has_gemini,
        "registered_fields": {
            "NAVER_AD_API_KEY": bool(cfg["NAVER_AD_API_KEY"]),
            "NAVER_AD_SECRET_KEY": bool(cfg["NAVER_AD_SECRET_KEY"]),
            "NAVER_AD_CUSTOMER_ID": bool(cfg["NAVER_AD_CUSTOMER_ID"]),
            "NAVER_CLIENT_ID": bool(cfg["NAVER_CLIENT_ID"]),
            "NAVER_CLIENT_SECRET": bool(cfg["NAVER_CLIENT_SECRET"]),
            "GEMINI_API_KEY": bool(cfg["GEMINI_API_KEY"]),
        },
    }


# =====================================================================
# 4. 네이버 검색광고 API & 오픈 API 실제 호출기
# =====================================================================
def _make_searchad_headers(method: str, uri: str, api_key: str, secret_key: str, customer_id: str) -> Dict[str, str]:
    timestamp = str(int(time.time() * 1000))
    message = f"{timestamp}.{method}.{uri}"
    sig = hmac.new(secret_key.encode("utf-8"), message.encode("utf-8"), hashlib.sha256).digest()
    return {
        "X-Timestamp": timestamp,
        "X-API-KEY": api_key,
        "X-Customer": str(customer_id),
        "X-Signature": base64.b64encode(sig).decode("utf-8"),
        "Content-Type": "application/json; charset=UTF-8",
    }


def _parse_qc_cnt(val: Any) -> int:
    if isinstance(val, int):
        return val
    if isinstance(val, str):
        if "<" in val:
            return 5
        d = re.sub(r"[^\d]", "", val)
        return int(d) if d else 0
    return 0


async def fetch_real_searchad_volumes(hint_keyword: str) -> Dict[str, Dict[str, Any]]:
    """
    네이버 검색광고 API (/keywordstool)를 호출하여 연관 키워드들의 실제 월간 PC/모바일 검색량을 반환합니다.
    """
    cfg = load_env_config()
    if not (cfg["NAVER_AD_API_KEY"] and cfg["NAVER_AD_SECRET_KEY"] and cfg["NAVER_AD_CUSTOMER_ID"]):
        return {}

    uri = "/keywordstool"
    headers = _make_searchad_headers(
        "GET",
        uri,
        cfg["NAVER_AD_API_KEY"],
        cfg["NAVER_AD_SECRET_KEY"],
        cfg["NAVER_AD_CUSTOMER_ID"],
    )
    if isinstance(hint_keyword, (list, tuple)):
        cleaned_items = [re.sub(r"\s+", "", str(k)) for k in hint_keyword if str(k).strip()]
        clean_hint = ",".join(cleaned_items[:5])
    else:
        clean_hint = re.sub(r"\s+", "", str(hint_keyword or ""))
    if not clean_hint:
        return {}
    url = f"https://api.searchad.naver.com{uri}?hintKeywords={quote(clean_hint)}&showDetail=1"
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.get(url, headers=headers)
            if resp.status_code != 200:
                return {}
            data = resp.json()
            out: Dict[str, Dict[str, Any]] = {}
            for item in data.get("keywordList", []):
                rel = item.get("relKeyword", "")
                if not rel:
                    continue
                pc = _parse_qc_cnt(item.get("monthlyPcQcCnt", 0))
                mo = _parse_qc_cnt(item.get("monthlyMobileQcCnt", 0))
                out[rel] = {
                    "keyword": rel,
                    "pc_volume": pc,
                    "mobile_volume": mo,
                    "total_volume": pc + mo,
                    "comp_idx": item.get("compIdx", "중간"),
                }
            return out
    except Exception:
        return {}


async def fetch_real_searchad_bids(keyword: str) -> Optional[Dict[str, List[int]]]:
    """
    네이버 검색광고 API (/estimate/average-position-bid/keyword)를 호출하여
    특정 키워드의 PC·모바일 1~5순위 실제 파워링크 입찰가를 조회합니다.
    """
    cfg = load_env_config()
    if not (cfg["NAVER_AD_API_KEY"] and cfg["NAVER_AD_SECRET_KEY"] and cfg["NAVER_AD_CUSTOMER_ID"]):
        return None

    uri = "/estimate/average-position-bid/keyword"
    clean_kw = re.sub(r"\s+", "", keyword)
    result = {"pc": [0, 0, 0, 0, 0], "mobile": [0, 0, 0, 0, 0]}

    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            for dev_key, dev_param in [("pc", "PC"), ("mobile", "MOBILE")]:
                headers = _make_searchad_headers(
                    "POST",
                    uri,
                    cfg["NAVER_AD_API_KEY"],
                    cfg["NAVER_AD_SECRET_KEY"],
                    cfg["NAVER_AD_CUSTOMER_ID"],
                )
                payload = {
                    "device": dev_param,
                    "items": [{"key": clean_kw, "position": pos} for pos in range(1, 6)],
                }
                resp = await client.post(
                    f"https://api.searchad.naver.com{uri}",
                    headers=headers,
                    content=json.dumps(payload),
                )
                if resp.status_code == 200:
                    estimates = resp.json().get("estimate", [])
                    bids = [int(e.get("bid", 70)) for e in estimates[:5]]
                    if len(bids) == 5:
                        result[dev_key] = bids
        if any(result["pc"]) or any(result["mobile"]):
            return result
        return None
    except Exception:
        return None


async def fetch_real_blog_doc_count(keyword: str) -> Optional[int]:
    """
    네이버 개발자 오픈 API (/v1/search/blog.json)를 호출하여 정확한 블로그 총 문서수를 반환합니다.
    """
    cfg = load_env_config()
    if not (cfg["NAVER_CLIENT_ID"] and cfg["NAVER_CLIENT_SECRET"]):
        return None

    url = f"https://openapi.naver.com/v1/search/blog.json?query={quote(keyword)}&display=1"
    headers = {
        "X-Naver-Client-Id": cfg["NAVER_CLIENT_ID"],
        "X-Naver-Client-Secret": cfg["NAVER_CLIENT_SECRET"],
    }
    try:
        async with httpx.AsyncClient(timeout=6.0) as client:
            resp = await client.get(url, headers=headers)
            if resp.status_code == 200:
                return int(resp.json().get("total", 0))
    except Exception:
        pass
    return None


# =====================================================================
# 5. 실시간 네이버 통합검색 · 블로그탭 · 자동완성 · RSS 라이브 크롤러
# =====================================================================
BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "ko-KR,ko;q=0.9,en-US;q=0.8",
}


def extract_clean_blog_id(blog_input: str) -> str:
    raw = (blog_input or "").strip()
    if not raw:
        return ""
    m = re.search(r"blog\.naver\.com/([A-Za-z0-9_-]+)", raw)
    if m:
        return m.group(1)
    m2 = re.search(r"in\.naver\.com/([A-Za-z0-9_-]+)", raw)
    if m2:
        return m2.group(1)
    return re.sub(r"[^A-Za-z0-9_-]", "", raw)


async def fetch_live_blog_rss_info(blog_input: str) -> Dict[str, Any]:
    """
    실제 네이버 블로그 RSS (https://rss.blog.naver.com/{blog_id}.xml)를 호출하여
    실제 블로그명, 닉네임, 주력 카테고리, 최신 발행 글 목록(제목, 링크, 카테고리, 발행일)을 가져옵니다.
    """
    from bs4 import BeautifulSoup

    bid = extract_clean_blog_id(blog_input)
    if not bid:
        return {"blog_id": "", "blog_title": "", "nickname": "", "category": "미분류", "posts": []}

    rss_url = f"https://rss.blog.naver.com/{bid}.xml"
    try:
        async with httpx.AsyncClient(timeout=7.0, headers=BROWSER_HEADERS, follow_redirects=True) as client:
            resp = await client.get(rss_url)
            if resp.status_code == 200 and "<rss" in resp.text:
                soup = BeautifulSoup(resp.text, "xml")
                channel = soup.find("channel")
                blog_title = (
                    channel.find("title").get_text(strip=True)
                    if channel and channel.find("title")
                    else f"{bid}님의 블로그"
                )
                managing = (
                    channel.find("managingEditor").get_text(strip=True)
                    if channel and channel.find("managingEditor")
                    else bid
                )
                items = soup.find_all("item")
                posts = []
                cat_counts: Dict[str, int] = {}
                for it in items[:25]:
                    title_el = it.find("title")
                    link_el = it.find("link")
                    cat_el = it.find("category")
                    pub_el = it.find("pubDate")
                    desc_el = it.find("description")
                    pt = title_el.get_text(strip=True) if title_el else ""
                    pl = link_el.get_text(strip=True) if link_el else ""
                    pc = cat_el.get_text(strip=True) if cat_el else "일상·생각"
                    pp = pub_el.get_text(strip=True)[:16] if pub_el else ""
                    pd = desc_el.get_text(" ", strip=True) if desc_el else ""
                    if pc:
                        cat_counts[pc] = cat_counts.get(pc, 0) + 1
                    if pt:
                        posts.append(
                            {
                                "title": pt,
                                "link": pl or f"https://blog.naver.com/{bid}",
                                "category": pc,
                                "pub_date": pp,
                                "description": pd[:250],
                            }
                        )
                top_cat = max(cat_counts.items(), key=lambda x: x[1])[0] if cat_counts else "일상·생각"
                return {
                    "blog_id": bid,
                    "blog_title": blog_title,
                    "nickname": managing or bid,
                    "category": top_cat,
                    "posts": posts,
                }
    except Exception:
        pass
    return {
        "blog_id": bid,
        "blog_title": f"{bid}님의 블로그",
        "nickname": bid,
        "category": "미분류",
        "posts": [],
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


async def fetch_live_naver_serp(keyword: str) -> Dict[str, Any]:
    """
    실제 네이버 통합검색(where=nexearch) 및 블로그탭(ssc=tab.blog.all)을 실시간 호출하여:
    1) 실제 노출 중인 상위 문서 목록 (blog_id, author_name, post_title, post_url, source_type, rank_pos)
    2) 실제 통합검색 상단->하단 영역 배치 순서 띠 (section_strip)
    를 파싱해 반환합니다.
    """
    from bs4 import BeautifulSoup

    q = quote(keyword.strip())
    nexearch_url = f"https://search.naver.com/search.naver?where=nexearch&sm=top_hty&fbm=0&ie=utf8&query={q}"
    blog_tab_url = f"https://search.naver.com/search.naver?ssc=tab.blog.all&sm=tab_jum&query={q}"

    items: List[Dict[str, Any]] = []
    section_strip: List[str] = []

    try:
        async with httpx.AsyncClient(timeout=8.0, headers=BROWSER_HEADERS, follow_redirects=True) as client:
            resp_main, resp_blog = await client.get(nexearch_url), await client.get(blog_tab_url)

            # 1) 통합검색 HTML에서 실제 영역 배치 순서(section_strip)와 노출 문서 파싱
            if resp_main.status_code == 200:
                html_main = resp_main.text
                soup_main = BeautifulSoup(html_main, "lxml")

                # 영역 배치 순서 탐지 (HTML 내 등장 오프셋 순서 기준)
                section_markers = [
                    ("AI 브리핑", ["ai_briefing", "생성형 AI", "AI 브리핑"]),
                    ("인플루언서", ["in.naver.com", "인플루언서 콘텐츠", "influencer"]),
                    ("스마트플레이스", ["place.naver.com", "플레이스", "loc_main"]),
                    ("인기글·블로그", ["blog.naver.com", "인기글", "스마트블록"]),
                    ("클립(숏폼)", ["m.naver.com/shorts", "naver.me/clip", "클립"]),
                    ("카페·커뮤니티", ["cafe.naver.com"]),
                    ("지식iN", ["kin.naver.com"]),
                ]
                pos_list = []
                for sec_label, markers in section_markers:
                    first_idx = -1
                    for mk in markers:
                        idx = html_main.find(mk)
                        if idx != -1 and (first_idx == -1 or idx < first_idx):
                            first_idx = idx
                    if first_idx != -1:
                        pos_list.append((first_idx, sec_label))
                pos_list.sort(key=lambda x: x[0])
                section_strip = [label for _, label in pos_list]

                # 통합검색 내 실제 노출 링크(블로그/인플루언서/카페) 추출
                seen_urls = set()
                for a_tag in soup_main.find_all("a", href=True):
                    href = a_tag["href"]
                    txt = clean_naver_link_title(a_tag.get_text(" ", strip=True))
                    if len(txt) < 8:
                        continue
                    m_blog = re.search(r"blog\.naver\.com/([A-Za-z0-9_-]+)/(\d+)", href)
                    m_inf = re.search(r"in\.naver\.com/([A-Za-z0-9_-]+)/contents/internal/(\d+)", href)
                    m_cafe = re.search(r"cafe\.naver\.com/([A-Za-z0-9_-]+)/(\d+)", href)
                    if m_blog and href not in seen_urls:
                        seen_urls.add(href)
                        bid = m_blog.group(1)
                        items.append(
                            {
                                "rank_pos": len(items) + 1,
                                "source_type": "블로그",
                                "blog_id": bid,
                                "author_name": bid,
                                "post_title": txt[:90],
                                "post_url": href,
                            }
                        )
                    elif m_inf and href not in seen_urls:
                        seen_urls.add(href)
                        inf_id = m_inf.group(1)
                        items.append(
                            {
                                "rank_pos": len(items) + 1,
                                "source_type": "인플루언서",
                                "blog_id": inf_id,
                                "author_name": f"{inf_id} (인플)",
                                "post_title": txt[:90],
                                "post_url": href,
                            }
                        )
                    elif m_cafe and href not in seen_urls:
                        seen_urls.add(href)
                        cafe_id = m_cafe.group(1)
                        items.append(
                            {
                                "rank_pos": len(items) + 1,
                                "source_type": "카페",
                                "blog_id": cafe_id,
                                "author_name": f"카페({cafe_id})",
                                "post_title": txt[:90],
                                "post_url": href,
                            }
                        )
                    if len(items) >= 12:
                        break

            # 2) 블로그탭 결과로 부족한 문서 및 작성자명 보강
            if resp_blog.status_code == 200 and len(items) < 10:
                soup_blog = BeautifulSoup(resp_blog.text, "lxml")
                seen_urls = {it["post_url"] for it in items}
                for a_tag in soup_blog.find_all("a", href=True):
                    href = a_tag["href"]
                    txt = clean_naver_link_title(a_tag.get_text(" ", strip=True))
                    if len(txt) < 8:
                        continue
                    m_blog = re.search(r"blog\.naver\.com/([A-Za-z0-9_-]+)/(\d+)", href)
                    if m_blog and href not in seen_urls:
                        seen_urls.add(href)
                        bid = m_blog.group(1)
                        items.append(
                            {
                                "rank_pos": len(items) + 1,
                                "source_type": "블로그",
                                "blog_id": bid,
                                "author_name": bid,
                                "post_title": txt[:90],
                                "post_url": href,
                            }
                        )
                    if len(items) >= 12:
                        break
    except Exception:
        pass

    if not section_strip:
        section_strip = ["인기글·블로그", "카페·커뮤니티"]

    return {
        "keyword": keyword,
        "section_strip": section_strip,
        "items": items,
        "is_live": len(items) > 0,
    }


async def fetch_live_autocomplete(seed_keyword: str) -> List[str]:
    """
    실제 네이버 자동완성 API (ac.search.naver.com)를 실시간 호출하여 자동완성 검색어 목록을 반환합니다.
    """
    ac_url = (
        f"https://ac.search.naver.com/nx/ac?q={quote(seed_keyword.strip())}"
        "&con=1&frm=nv&ans=2&r_format=json&r_enc=UTF-8&r_unicode=0&t_koreng=1&run=2&rev=4&q_enc=UTF-8&st=100"
    )
    results: List[str] = []
    try:
        async with httpx.AsyncClient(timeout=5.0, headers=BROWSER_HEADERS) as client:
            resp = await client.get(ac_url)
            if resp.status_code == 200:
                data = resp.json()
                for group in data.get("items", []):
                    for row in group:
                        if row and isinstance(row[0], str):
                            kw = row[0].strip()
                            if kw and kw not in results:
                                results.append(kw)
    except Exception:
        pass
    return results
