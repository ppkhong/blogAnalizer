"""
한국어 형태소 분석 및 키워드 밀도·반복 과다(어뷰징) 진단 모듈
Kiwi(kiwipiepy) 형태소 분석기를 우선 사용하며, 미설치 환경에서는 정규식+조사 제거 분석기로 폴백합니다.
"""
from typing import Dict, Any, List, Optional
from collections import Counter
import re

_kiwi_instance = None
_kiwi_available: Optional[bool] = None

STOPWORDS = {
    "것", "수", "등", "때", "곳", "점", "중", "더", "안", "못", "잘", "꼭",
    "이", "그", "저", "내", "제", "우리", "저희", "이번", "오늘", "어제", "내일",
    "경우", "부분", "정도", "위해", "통해", "대한", "관련", "사용", "이용", "진행",
    "사진", "모습", "느낌", "생각", "마음", "시간", "방법", "사람", "부분", "가지",
}

KOREAN_PARTICLES = (
    "에서는", "에게는", "으로는", "부터는", "까지는", "이라고", "라는", "으로",
    "에서", "에게", "부터", "까지", "처럼", "만큼", "보다", "하고", "이나",
    "은", "는", "이", "가", "을", "를", "의", "에", "로", "와", "과", "도", "만",
)


def _get_kiwi():
    global _kiwi_instance, _kiwi_available
    if _kiwi_available is False:
        return None
    if _kiwi_instance is not None:
        return _kiwi_instance
    try:
        from kiwipiepy import Kiwi
        _kiwi_instance = Kiwi()
        _kiwi_available = True
        return _kiwi_instance
    except Exception:
        _kiwi_available = False
        return None


def _fallback_extract_tokens(text: str) -> List[Dict[str, str]]:
    """Kiwi 미사용 환경용 한국어 명사/어근 추정 토크나이저"""
    raw_words = re.findall(r"[가-힣A-Za-z0-9]{2,}", text)
    tokens = []
    for w in raw_words:
        stem = w
        for p in KOREAN_PARTICLES:
            if len(stem) > len(p) + 1 and stem.endswith(p):
                stem = stem[: -len(p)]
                break
        if len(stem) >= 2 and stem not in STOPWORDS and not stem.isdigit():
            tokens.append({"form": stem, "tag": "NNG", "category": "명사"})
    return tokens


def analyze_text_morphemes(title: str, body: str) -> Dict[str, Any]:
    """
    제목과 본문의 글자 수, 형태소 분포, 상위 키워드 빈도 및 어뷰징(과다 반복) 여부를 분석합니다.
    """
    clean_body = body.strip()
    clean_title = title.strip()

    char_with_spaces = len(clean_body)
    char_without_spaces = len(re.sub(r"\s+", "", clean_body))
    words = clean_body.split()
    word_count = len(words)
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n|\n", clean_body) if p.strip()]
    paragraph_count = len(paragraphs)
    reading_time_sec = max(10, round(char_without_spaces / 8.5))

    kiwi = _get_kiwi()
    noun_counter: Counter = Counter()
    verb_adj_counter: Counter = Counter()
    pos_distribution: Counter = Counter()
    engine_name = "Kiwi (한국어 형태소 분석기)" if kiwi else "Regex+조사분리 분석기"

    if kiwi:
        tokens = kiwi.tokenize(clean_body)
        for t in tokens:
            form = t.form
            tag = t.tag
            if tag in ("NNG", "NNP", "SL", "SH"):
                pos_distribution["명사(NNG/NNP)"] += 1
                if len(form) >= 2 and form not in STOPWORDS and not form.isdigit():
                    noun_counter[form] += 1
            elif tag in ("VV", "VA"):
                pos_distribution["용언(동사/형용사)"] += 1
                if len(form) >= 2:
                    verb_adj_counter[form + "다"] += 1
            elif tag in ("MAG", "MAJ"):
                pos_distribution["부사(MAG/MAJ)"] += 1
            elif tag.startswith("J"):
                pos_distribution["조사(J)"] += 1
            elif tag.startswith("E"):
                pos_distribution["어미(E)"] += 1
            else:
                pos_distribution["기타"] += 1
    else:
        extracted = _fallback_extract_tokens(clean_body)
        for item in extracted:
            noun_counter[item["form"]] += 1
            pos_distribution["명사(추정)"] += 1

    total_meaningful_nouns = sum(noun_counter.values()) or 1
    first_paragraph = paragraphs[0] if paragraphs else clean_body[:250]

    top_keywords = []
    stuffing_warnings = []

    for rank, (kw, count) in enumerate(noun_counter.most_common(25), start=1):
        density = round((count / total_meaningful_nouns) * 100, 2)
        per_1000_chars = round((count / max(char_without_spaces, 1)) * 1000, 1)
        in_title = kw.lower() in clean_title.lower() if clean_title else False
        in_first_para = kw.lower() in first_paragraph.lower() if first_paragraph else False

        # 과다 반복 판정: 1,000자당 12회 초과 또는 전체 20회 이상 반복 시 주의
        is_stuffed = (char_without_spaces >= 300 and per_1000_chars > 12.0) or count >= 22
        status = "warning" if is_stuffed else ("optimal" if 3 <= count <= 12 else "normal")

        if is_stuffed:
            stuffing_warnings.append(
                f"'{kw}' 키워드가 {count}회(1,000자당 {per_1000_chars}회) 사용되어 반복 과다(어뷰징) 오인 위험이 있습니다."
            )

        top_keywords.append({
            "rank": rank,
            "keyword": kw,
            "count": count,
            "density_pct": density,
            "per_1000_chars": per_1000_chars,
            "in_title": in_title,
            "in_first_paragraph": in_first_para,
            "status": status,
        })

    top_verbs = [
        {"word": w, "count": c}
        for w, c in verb_adj_counter.most_common(10)
    ]

    # 제목-본문 키워드 매칭률 계산 (상위 5개 명사 중 제목에 포함된 비율)
    top5 = top_keywords[:5]
    title_matched_keywords = [k["keyword"] for k in top5 if k["in_title"]]

    # 분량 권장 진단
    if char_without_spaces < 600:
        length_grade = "부족 (600자 미만 - 정보성 문서로 인정받기엔 다소 짧음)"
    elif 1200 <= char_without_spaces <= 2800:
        length_grade = "최적 (1,200~2,800자 - 네이버 스마트블록/VIEW 상위노출 권장 구간)"
    elif char_without_spaces <= 1200:
        length_grade = "양호 (600~1,200자 - 일반 일상/리뷰 적정 분량)"
    else:
        length_grade = "장문 (2,800자 초과 - 심층 정보글에 적합하나 가독성 점검 필요)"

    return {
        "engine": engine_name,
        "char_with_spaces": char_with_spaces,
        "char_without_spaces": char_without_spaces,
        "word_count": word_count,
        "paragraph_count": paragraph_count,
        "reading_time_sec": reading_time_sec,
        "length_grade": length_grade,
        "total_unique_nouns": len(noun_counter),
        "top_keywords": top_keywords,
        "top_verbs": top_verbs,
        "pos_distribution": dict(pos_distribution),
        "title_matched_top5": title_matched_keywords,
        "stuffing_warnings": stuffing_warnings,
    }
