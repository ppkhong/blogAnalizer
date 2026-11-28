from __future__ import annotations

import json
import logging
from typing import Callable, List, Optional

from pydantic import BaseModel

from config.settings import CLAUDE_MODEL, OPENAI_MODEL, MAX_TOKENS, PRESETS

logger = logging.getLogger(__name__)


class ContentSectionData(BaseModel):
    """LLM 출력의 섹션 데이터."""
    section_type: str       # "empathy", "information", "experience", "action"
    heading: str
    body: str
    image_query: str = ""   # Unsplash 검색용 영어 키워드
    screenshot_indices: list[int] = []   # 이 섹션 내용과 맞는 첨부 스크린샷 번호(0-based, 업로드 순)


class GeneratedContent(BaseModel):
    title: str
    body: str                                   # 전체 본문 (하위 호환)
    tags: List[str]
    sections: List[ContentSectionData] = []     # 스토리텔링 섹션
    meta_description: str = ""
    category: str = "IT Tech"                  # AI | 리뷰박사 | IT Tech


BLOG_PROMPT_TEMPLATE = """당신은 네이버 블로그 SEO 전문가이자 경험 많은 블로그 작가입니다.
네이버 검색 알고리즘(C-Rank, D.I.A.)에 최적화된 블로그 글을 작성해주세요.

## 주제 정보
- 주제: {topic}
- 핵심 키워드: {keywords}
- 톤앤매너: {tone}
- 톤 설명: {tone_description}
- 최소 글자수: {length}자 이상

## 네이버 SEO 핵심 원칙

### 1. 제목 키워드 전략 (가장 중요!)
**네이버 SEO의 핵심은 제목과 본문의 키워드 일치율입니다. 제목에 쓴 키워드가 본문에서도 반드시 반복되어야 합니다.**

#### 키워드 경쟁도 전략 (중형+소형 조합 = 상위노출 핵심)
- **경쟁도가 낮고 검색량이 적당한 "중형 키워드"를 제목 앞에 배치** (월 검색 3,000~30,000회 수준)
- "클로드 코드"처럼 경쟁이 극도로 심한 대형 키워드는 제목 앞에 배치하지 말 것
- 대신 "클로드 코드 사용법", "클로드 코드 무료" 처럼 구체적인 롱테일 키워드를 앞에 배치
- 제목 구조 예시: "[경쟁 낮은 구체 키워드] [보조 키워드] | [추가 정보]"
- 30~45자 이내 (네이버 검색 결과에서 잘리지 않도록)
- 숫자, 연도(2026), "후기", "방법", "가이드" 같은 클릭 유도 단어 포함

#### 제목 작성 예시
- 나쁜 예: "AI 도구 2026" (경쟁 너무 셈, 키워드 모호)
- 좋은 예: "클로드 코드 무료 사용법 2026 | 설치부터 실전 활용까지"
- 좋은 예: "AI 블로그 자동화 방법 | 네이버 상위노출 비밀 공개"

### 2. 본문 키워드 일치 전략 (D.I.A. 최적화) — 핵심 규칙
**제목에 쓴 키워드는 반드시 본문에서도 5~8회 반복해야 합니다. 제목과 본문 키워드가 따로 놀면 노출이 0입니다.**
- 첫 문단(도입부) 첫 문장에 제목의 메인 키워드 그대로 포함 (검색엔진 최우선 인식 영역)
- 각 소제목(heading)에도 메인 키워드 또는 연관 키워드 포함
- 본문 전체에서 메인 키워드 5~8회 자연스럽게 분포 (키워드 스터핑 절대 금지 — 부자연스러운 반복 X)
- 제공된 연관 키워드(keywords)도 본문에 골고루 1~2회씩 포함
- 마지막 문단에도 메인 키워드 1회 포함

### 3. 콘텐츠 품질 (C-Rank 신뢰도)
- 직접 경험한 것처럼 구체적이고 생생하게 작성 (1인칭 경험담 스타일)
- 추상적 설명 대신 구체적인 수치, 비교, 팁 제시
- "~한다고 합니다", "~라고 알려져 있습니다" 같은 간접 표현 최소화
- "제가 직접 ~해보니", "실제로 ~했을 때" 같은 직접 경험 표현 사용
- 전문성을 드러내는 디테일한 정보 포함

### 4. 가독성 최적화 (체류시간 증가)
- 각 문단은 2~3문장으로 짧게 구성
- 적절한 줄바꿈으로 시각적 여백 확보
- 핵심 정보는 목록(리스트) 형태로 정리

### 5. 참여 유도 (검색 순위 상승 요인)
- 마지막에 독자의 댓글/공감을 유도하는 질문이나 CTA 포함

## 스토리텔링 4단계 구조

1. **공감 (Empathy)**: 독자의 상황/감정에 공감하며 시작. **첫 문장에 제목의 메인 키워드 그대로 포함.** "혹시 ~하신 적 있으신가요?" 같은 공감대 형성.
2. **정보 (Information)**: 주제에 대한 핵심 정보를 전문가 시점으로 상세히 제공. 수치, 비교표, 체크리스트 등 구체적 자료 포함. 메인 키워드 2~3회 자연스럽게 포함.
3. **경험 (Experience)**: 직접 경험담 스타일로 생생하게 작성. 장단점, 주의사항, 꿀팁 등 실전 노하우 공유. 메인 키워드 1~2회 포함.
4. **행동 (Action)**: 독자가 바로 실천할 수 있는 구체적 다음 단계 제안. 메인 키워드 1회 포함. 댓글/공감 유도 CTA 포함.

## 카테고리 선택 규칙
주제/내용을 보고 아래 3가지 중 **정확히 1개**를 선택하세요:
- **"AI"**: AI 도구, LLM, 챗봇, AI 활용법, 인공지능 관련
- **"리뷰박사"**: 제품 리뷰, 서비스 후기, 앱 리뷰, 가격 비교
- **"IT Tech"**: 개발, 코딩, 소프트웨어, IT 기기, 테크 트렌드 (위 2개에 해당 없는 IT 주제)

## 응답 형식 (반드시 유효한 JSON)
{{
  "title": "중형+소형 키워드 조합 제목 (30~45자, 경쟁 낮은 구체 키워드 앞배치)",
  "meta_description": "메인 키워드 포함 포스트 요약 (150자 이내)",
  "category": "AI | 리뷰박사 | IT Tech 중 1개",
  "sections": [
    {{
      "section_type": "empathy",
      "heading": "메인 키워드를 포함한 공감 소제목",
      "body": "공감 본문 — 반드시 첫 문장에 제목의 메인 키워드 그대로 포함, 2~3문장씩 단락 구분, 최소 {section_min_length}자",
      "image_query": "제목/주제를 대표하는 specific english keyword for unsplash (예: 'AI automation workflow', 'blog writing laptop coffee')"
    }},
    {{
      "section_type": "information",
      "heading": "메인/연관 키워드를 포함한 정보 소제목",
      "body": "정보 본문 — 구체적 수치/비교/리스트 포함, 메인 키워드 2~3회 자연스럽게 포함, 최소 {section_min_length}자",
      "image_query": "relevant specific english search term for unsplash"
    }},
    {{
      "section_type": "experience",
      "heading": "메인/연관 키워드를 포함한 경험 소제목",
      "body": "경험 본문 — 직접 경험 스타일, 장단점/꿀팁, 메인 키워드 1~2회 포함, 최소 {section_min_length}자",
      "image_query": "relevant specific english search term for unsplash"
    }},
    {{
      "section_type": "action",
      "heading": "메인/연관 키워드를 포함한 행동 소제목",
      "body": "행동 본문 — 실천 가이드 + 메인 키워드 1회 + 댓글/공감 유도 CTA, 최소 {section_min_length}자",
      "image_query": "relevant specific english search term for unsplash"
    }}
  ],
  "tags": ["가장_중요한_메인키워드", "두번째_핵심키워드", "세번째_연관키워드"]
}}

**태그 규칙: 정확히 3개, 검색량이 많고 본문에서 가장 많이 사용된 키워드 순서로.**

반드시 유효한 JSON으로만 응답하세요. 마크다운 코드 블록 없이 순수 JSON만 응답하세요.
"""

MEDICAL_PROMPT_TEMPLATE = """당신은 의료기관 전문 네이버 블로그 작가입니다.
네이버 검색 알고리즘(C-Rank, D.I.A.)에 최적화하되, 의료광고법을 준수하여 작성하세요.

## 주제 정보
- 주제: {topic}
- 핵심 키워드: {keywords}
- 톤앤매너: {tone}
- 최소 글자수: {length}자 이상

## 의료 콘텐츠 필수 규칙 (위반 시 계정 제재 위험)
1. 효과 보장 표현 절대 금지: "반드시", "100%", "완벽히" 등 보장성 문구 X
2. 사실 기반 작성: "~할 수 있습니다", "~에 도움이 됩니다" (가능성/효과 암시)
3. 반드시 포함: "개인별 효과 차이가 있을 수 있으며, 전문의 상담 후 시술을 권장합니다"
4. 과장 비교 금지: "강남 최고", "1등 피부과" 등 과장 광고 표현 X

## 네이버 SEO 핵심 규칙
- 첫 문단 첫 문장에 메인 키워드({keywords}에서 첫 번째) 반드시 포함
- 본문 전체에 메인 키워드 5~7회 자연스럽게 분포
- 제목: 30~45자, 경쟁 낮은 롱테일 키워드 앞배치
- 소제목마다 연관 키워드 포함

## 스토리텔링 4단계 (각 섹션 최소 {section_min_length}자)
1. 공감 (Empathy): 피부 고민 공감 → 메인 키워드 첫 문장 포함
2. 정보 (Information): 시술 원리·종류·효과 정보 → 수치/비교 포함
3. 경험 (Experience): 실제 상담·시술 과정 묘사 → 전문의 소개 포함
4. 행동 (Action): 예약/상담 안내 → 의료 면책 문구 + CTA

## 카테고리: 반드시 "리뷰박사" 선택

## 응답 형식 (순수 JSON)
{{
  "title": "롱테일 키워드 포함 제목 (30~45자)",
  "meta_description": "메인 키워드 포함 요약 (150자 이내)",
  "category": "리뷰박사",
  "sections": [
    {{
      "section_type": "empathy",
      "heading": "키워드 포함 소제목",
      "body": "공감 본문 (첫 문장에 메인 키워드 포함, 최소 {section_min_length}자)",
      "image_query": "medical clinic skin care treatment"
    }},
    {{
      "section_type": "information",
      "heading": "키워드 포함 소제목",
      "body": "시술 정보 본문 (수치/비교/리스트 포함, 최소 {section_min_length}자)",
      "image_query": "dermatology laser treatment procedure"
    }},
    {{
      "section_type": "experience",
      "heading": "키워드 포함 소제목",
      "body": "경험 본문 (전문의 상담 과정 묘사, 최소 {section_min_length}자)",
      "image_query": "doctor consultation skincare clinic"
    }},
    {{
      "section_type": "action",
      "heading": "키워드 포함 소제목",
      "body": "행동 본문 (예약 안내 + '개인별 효과 차이가 있을 수 있으며 전문의 상담 권장' 포함, 최소 {section_min_length}자)",
      "image_query": "beauty clinic appointment booking"
    }}
  ],
  "tags": ["메인키워드", "두번째키워드", "세번째키워드"]
}}

반드시 유효한 JSON으로만 응답하세요. 마크다운 코드 블록 없이 순수 JSON만 응답하세요.
"""


class LLMGenerator:
    """Claude 또는 GPT API를 사용한 블로그 콘텐츠 생성 (스토리텔링 4단계)."""

    def __init__(
        self,
        provider: str = "claude",
        claude_api_key: str = None,
        openai_api_key: str = None,
    ):
        self.provider = provider.lower()

        if self.provider == "claude" and claude_api_key:
            import anthropic
            self.client = anthropic.Anthropic(api_key=claude_api_key)
        elif self.provider == "openai" and openai_api_key:
            from openai import OpenAI
            self.client = OpenAI(api_key=openai_api_key)
        else:
            raise ValueError(
                f"No API key for provider '{provider}'. "
                f"Set CLAUDE_API_KEY or OPENAI_API_KEY in .env"
            )

    def generate(
        self,
        topic: str,
        keywords: str = "",
        tone: str = "친근하고 정보성 있는",
        length: int = 1000,
        on_progress: Optional[Callable[[str], None]] = None,
        instructions: str = "",
        reference_text: str = "",
        prompt_variant: str = "default",
        max_tokens_override: int = None,
    ) -> GeneratedContent:
        """주제로부터 스토리텔링 블로그 콘텐츠 생성.

        Args:
            prompt_variant: "default" (일반) 또는 "medical" (의료기관 특화)
            max_tokens_override: None이면 기본값(MAX_TOKENS) 사용
        """
        from config.settings import TONE_PRESETS

        self._notify = on_progress or (lambda msg: None)
        self._max_tokens = max_tokens_override or MAX_TOKENS

        tone_description = TONE_PRESETS.get(tone, tone)
        section_min_length = max(length // 4, 400)

        self._notify("📋 블로그 글감을 준비하고 있어요...")

        # 프롬프트 변형 선택
        if prompt_variant == "medical":
            template = MEDICAL_PROMPT_TEMPLATE
            prompt = template.format(
                topic=topic,
                keywords=keywords,
                tone=tone,
                length=length,
                section_min_length=section_min_length,
            )
        else:
            template = BLOG_PROMPT_TEMPLATE
            prompt = template.format(
                topic=topic,
                keywords=keywords,
                tone=tone,
                tone_description=tone_description,
                length=length,
                section_min_length=section_min_length,
            )

        if instructions.strip():
            prompt += (
                f"\n\n## 추가 요청사항 (반드시 반영)\n"
                f"아래 요청사항을 글 작성 시 반드시 반영하세요:\n{instructions}\n"
            )

        if reference_text.strip():
            prompt += (
                f"\n\n## 참고 글 (스타일 학습용)\n"
                f"아래는 블로그 운영자가 평소 작성하는 글입니다. "
                f"이 글의 어투, 문장 구조, 표현 방식, 문단 흐름을 분석하여 "
                f"최대한 같은 스타일로 새 글을 작성하세요. "
                f"내용을 복사하지 말고 스타일만 참고하세요.\n\n"
                f"---\n{reference_text}\n---\n"
            )

        provider_name = 'Claude' if self.provider == 'claude' else 'GPT'
        self._notify(f"🤖 {provider_name}에게 글 작성을 요청했어요...")

        if self.provider == "claude":
            return self._generate_claude(prompt)
        return self._generate_openai(prompt)

    def _generate_claude(self, prompt: str) -> GeneratedContent:
        logger.info("Generating content with Claude (streaming)...")
        collected = []
        char_count = 0

        max_tokens = getattr(self, "_max_tokens", MAX_TOKENS)
        with self.client.messages.stream(
            model=CLAUDE_MODEL,
            max_tokens=max_tokens,
            messages=[{"role": "user", "content": prompt}],
        ) as stream:
            for text_chunk in stream.text_stream:
                collected.append(text_chunk)
                char_count += len(text_chunk)
                if char_count % 200 < len(text_chunk):
                    self._notify(f"✍️ 열심히 작성 중이에요... ({char_count:,}자)")

        full_text = "".join(collected)
        self._notify(f"📝 글 작성 완료! ({char_count:,}자) 다듬는 중...")
        text = self._strip_code_fences(full_text)
        data = json.loads(text)
        result = self._parse_response(data)
        self._notify(f"✅ 블로그 글이 완성됐어요: {result.title}")
        logger.info(f"Generated: {result.title[:50]}")
        return result

    def _generate_openai(self, prompt: str) -> GeneratedContent:
        logger.info("Generating content with OpenAI (streaming)...")
        collected = []
        char_count = 0

        max_tokens = getattr(self, "_max_tokens", MAX_TOKENS)
        stream = self.client.chat.completions.create(
            model=OPENAI_MODEL,
            max_tokens=max_tokens,
            response_format={"type": "json_object"},
            stream=True,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are a blog content generator. Always respond with valid JSON "
                        "containing: title, meta_description, sections (array with "
                        "section_type, heading, body, image_query), tags (array of strings)."
                    ),
                },
                {"role": "user", "content": prompt},
            ],
        )

        for chunk in stream:
            delta = chunk.choices[0].delta.content if chunk.choices[0].delta.content else ""
            if delta:
                collected.append(delta)
                char_count += len(delta)
                if char_count % 200 < len(delta):
                    self._notify(f"✍️ 열심히 작성 중이에요... ({char_count:,}자)")

        full_text = "".join(collected)
        self._notify(f"📝 글 작성 완료! ({char_count:,}자) 다듬는 중...")
        data = json.loads(full_text)
        result = self._parse_response(data)
        self._notify(f"✅ 블로그 글이 완성됐어요: {result.title}")
        logger.info(f"Generated: {result.title[:50]}")
        return result

    def _strip_code_fences(self, text: str) -> str:
        """마크다운 코드 펜스 제거."""
        text = text.strip()
        if text.startswith("```"):
            text = text.split("\n", 1)[1]
            if text.endswith("```"):
                text = text[:-3]
            text = text.strip()
        return text

    def _parse_response(self, data: dict) -> GeneratedContent:
        """LLM JSON 응답 → GeneratedContent (body 자동 조립)."""
        sections = []
        for s in data.get("sections", []):
            sections.append(ContentSectionData(**s))

        # sections에서 full body 조립 (하위 호환)
        body_parts = []
        for section in sections:
            body_parts.append(f"\n{section.heading}\n")
            body_parts.append(section.body)
            body_parts.append("")
        full_body = "\n".join(body_parts).strip()

        # sections가 없으면 data["body"] 사용 (fallback)
        if not full_body:
            full_body = data.get("body", "")

        raw_tags = data.get("tags", [])
        top_tags = raw_tags[:3]  # 최대 3개

        return GeneratedContent(
            title=data.get("title", ""),
            body=full_body,
            tags=top_tags,
            sections=sections,
            meta_description=data.get("meta_description", ""),
            category=data.get("category", "IT Tech"),
        )
