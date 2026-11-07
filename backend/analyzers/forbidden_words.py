"""
네이버 블로그 금칙어, 심의 주의어(의료/금융/상업성 어뷰징), 비속어 필터링 모듈
"""
from typing import List, Dict, Any
import re

RISK_CATEGORIES: Dict[str, Dict[str, Any]] = {
    "medical_health": {
        "label": "의료·건강 심의 주의어",
        "severity": "high",
        "description": "의료법·건강기능식품법 위반 오인 소지가 있어 블로그 검색 노출 제한(저품질) 위험이 높은 단어입니다.",
        "words": {
            "완치": "호전, 관리에 도움",
            "특효": "도움이 되는, 긍정적인 역할",
            "치료제": "관리 제품, 케어 용품",
            "질병예방": "건강 유지, 컨디션 관리",
            "항암효과": "건강 관리에 참고",
            "디톡스": "클렌즈, 가벼운 식단 관리",
            "혈관청소": "혈행 개선에 도움",
            "부작용없는": "부담이 적은, 순한 사용감",
            "무조건빠지는": "체중 관리에 도움을 주는",
            "지방분해": "바디 라인 관리",
            "호르몬조절": "밸런스 케어",
            "염증제거": "진정 케어, 컨디션 완화",
            "시술후기": "방문 경험, 상담 기록",
            "전후사진": "비교 모습, 사용 기록",
        },
    },
    "finance_gambling": {
        "label": "금융·투자·사행성 위험어",
        "severity": "high",
        "description": "스팸 문서로 분류되기 쉬운 대출·투자·수익보장 관련 금칙어입니다.",
        "words": {
            "원금보장": "안정성 추구, 리스크 관리",
            "수익보장": "기대 수익률 분석",
            "무직자대출": "소액 금융 상품 정보",
            "당일승인": "빠른 심사 절차",
            "최저금리보장": "금리 비교 안내",
            "급등주": "관심 종목, 변동성 종목",
            "리딩방": "투자 커뮤니티, 스터디",
            "무료카톡방": "정보 공유 채널",
            "작업대출": "(사용 금지 - 불법 금융 키워드)",
            "소액결제현금화": "(사용 금지 - 금융 제한 키워드)",
            "토토": "(사용 금지 - 사행성 키워드)",
            "바카라": "(사용 금지 - 사행성 키워드)",
            "카지노": "리조트 엔터테인먼트 (문맥 주의)",
        },
    },
    "commercial_spam": {
        "label": "과장 광고·상업성 어뷰징 주의어",
        "severity": "medium",
        "description": "과도하게 반복할 경우 홍보성·어뷰징 문서로 판정될 수 있는 표현입니다.",
        "words": {
            "최저가": "합리적인 가격, 가성비",
            "무조건": "대체로, 개인적으로 추천하는",
            "100%만족": "만족스러웠던, 높은 만족도",
            "업계1위": "인지도 높은, 많이 찾는",
            "무료상담": "문의 안내, 상담 신청",
            "선착순마감": "한정 수량 안내",
            "당일발송": "빠른 배송",
            "구매링크": "자세한 정보 확인처",
            "할인코드": "프로모션 혜택",
            "공동구매": "그룹 혜택 이벤트",
            "즉시할인": "추가 혜택",
        },
    },
    "profanity_adult": {
        "label": "비속어·성인·부적절 표현",
        "severity": "high",
        "description": "네이버 세이프서치 및 연령 제한·검색 제외 대상이 되는 표현입니다.",
        "words": {
            "존나": "매우, 정말, 엄청",
            "졸라": "정말, 무척",
            "시발": "(삭제 권장)",
            "씨발": "(삭제 권장)",
            "병신": "(삭제 권장)",
            "미친놈": "(삭제 권장)",
            "개꿀": "정말 좋은, 유용한",
            "개이득": "큰 장점, 알찬 혜택",
            "핵꿀팁": "유용한 팁, 핵심 노하우",
            "성인용품": "(연령 제한 키워드 주의)",
            "유흥": "(검색 제한 키워드 주의)",
        },
    },
}

SPONSORSHIP_KEYWORDS = [
    "소정의 원고료",
    "원고료를 제공",
    "제품을 제공받아",
    "서비스를 제공받아",
    "협찬을 받아",
    "파트너스 활동",
    "수수료를 제공받",
    "내돈내산",
]


def analyze_forbidden_words(text: str) -> Dict[str, Any]:
    """
    본문 텍스트에서 금칙어·주의어를 탐지하고 문맥 스니펫 및 대체어를 반환합니다.
    """
    if not text:
        return {
            "total_flagged_types": 0,
            "total_occurrences": 0,
            "risk_level": "safe",
            "risk_score": 100,
            "findings": [],
            "sponsorship_detected": [],
        }

    normalized_no_space = re.sub(r"\s+", "", text)
    findings: List[Dict[str, Any]] = []
    total_occurrences = 0
    high_severity_count = 0
    medium_severity_count = 0

    for cat_key, cat_info in RISK_CATEGORIES.items():
        for word, suggestion in cat_info["words"].items():
            # 공백 허용 정규식 패턴 생성 (예: "원금 보장" 또는 "원금보장" 모두 탐지)
            pattern_str = r"\s*".join(map(re.escape, list(word)))
            matches = list(re.finditer(pattern_str, text, flags=re.IGNORECASE))
            if matches:
                count = len(matches)
                total_occurrences += count
                if cat_info["severity"] == "high":
                    high_severity_count += count
                else:
                    medium_severity_count += count

                # 최대 3개의 문맥 스니펫 추출
                snippets = []
                for m in matches[:3]:
                    start = max(0, m.start() - 18)
                    end = min(len(text), m.end() + 18)
                    snippet = text[start:end].replace("\n", " ").strip()
                    snippets.append(f"...{snippet}...")

                findings.append({
                    "word": word,
                    "category": cat_key,
                    "category_label": cat_info["label"],
                    "severity": cat_info["severity"],
                    "count": count,
                    "suggestion": suggestion,
                    "snippets": snippets,
                })

    # 공정위/협찬/내돈내산 문구 감지
    sponsorship_detected = []
    for sp in SPONSORSHIP_KEYWORDS:
        if sp.replace(" ", "") in normalized_no_space:
            sponsorship_detected.append(sp)

    # 위험도 점수 계산 (100점 만점 기준 감점)
    penalty = high_severity_count * 15 + medium_severity_count * 6
    risk_score = max(0, 100 - penalty)

    if high_severity_count >= 2 or penalty >= 30:
        risk_level = "danger"
    elif high_severity_count >= 1 or medium_severity_count >= 2:
        risk_level = "warning"
    else:
        risk_level = "safe"

    # 심각도 및 빈도순 정렬
    findings.sort(key=lambda x: (0 if x["severity"] == "high" else 1, -x["count"]))

    return {
        "total_flagged_types": len(findings),
        "total_occurrences": total_occurrences,
        "risk_level": risk_level,
        "risk_score": risk_score,
        "findings": findings,
        "sponsorship_detected": sponsorship_detected,
    }
