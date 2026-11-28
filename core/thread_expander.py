"""
스레드(Threads) 글 → 네이버 블로그 글 확장 엔진.

블로그 운영자가 스레드에 직접 쓴 짧은 글을 입력받아,
운영자의 핵심 메시지·관점·말투를 유지하면서 네이버 블로그용으로
깊이 있게 확장한다.

설계 원칙 (사용자 요구사항 그대로 반영):
  - 제목: 공백 포함 25~35자, 핵심 키워드 3개 모두 포함, 후킹
  - 본문: 핵심 키워드 3개를 자연스럽게 반복 (스터핑 금지)
  - 맞춤법·띄어쓰기 완벽 교정
  - 4단계 스토리텔링 (공감→정보→경험→행동)
  - 태그 3~5개, 카테고리(AI/IT Tech/리뷰박사) 자동 선택

출력은 기존 파이프라인과 100% 호환되는 GeneratedContent.
(core.content_parser.generated_to_blog_post / post_single.custom_write 와 동일 포맷)
"""
from __future__ import annotations

import json
import logging
from typing import Callable, List, Optional

from pydantic import BaseModel

from config.settings import CLAUDE_MODEL, OPENAI_MODEL, MAX_TOKENS
from core.llm_generator import ContentSectionData, GeneratedContent

logger = logging.getLogger(__name__)


# 카테고리는 운영자가 노출시키는 3개로 고정
ALLOWED_CATEGORIES = ["AI", "IT Tech", "리뷰박사"]

TITLE_MIN = 25
TITLE_MAX = 35

# tool use 출력 토큰 상한 (본문 잘림 방지 — 잘리면 sections 구조가 깨질 수 있음)
MAX_OUTPUT_TOKENS = 16000


THREAD_EXPAND_PROMPT = """당신은 네이버 블로그 SEO 전문가이자, 짧은 메모·스레드 글이나 스크린샷 자료를 깊이 있는 블로그 포스트로 확장하는 전문 작가입니다.

아래는 블로그 운영자가 제공한 원본 자료입니다. 이 자료의 **핵심 메시지와 정보를 정확히 파악**해, 네이버 블로그에 맞게 풍부하고 깊이 있게 작성하세요. (스크린샷이 첨부됐다면 이미지 속 텍스트·정보를 꼼꼼히 읽으세요.) 단순히 길게 늘리는 것이 아니라, 구체적 사례·정보·경험을 더해 가치를 높이는 것이 목표입니다.

## 원본 자료
{thread_text}

## 작업 지시

### 1. 핵심 키워드 3개 (가장 중요)
{keyword_instruction}
- 이 3개 키워드가 제목과 본문 전체를 관통하는 축이 됩니다.

### 2. 제목 규칙 (엄격하게 지킬 것)
- 길이: 공백 포함 25자 이상 35자 이하 (네이버 검색 노출 최적 구간 — 절대 벗어나지 말 것)
- 핵심 키워드 3개를 모두 자연스럽게 제목 안에 녹일 것
- 키워드는 반드시 띄어쓰기해서 자연스럽게 풀어쓸 것 (예: '인스타그램게시물강제삭제' X → '인스타그램 게시물 강제삭제' O). 사람이 읽기 좋게.
- 특수문자/마크다운 절대 금지: **, *, #, ~, _, 백틱 등을 제목에 쓰지 말 것 (가운뎃점 · 과 쉼표만 허용)
- 임팩트 있고 후킹되는 제목 (클릭 욕구 자극: 숫자, 연도 2026, "방법·후기·총정리·이유·정리" 등 활용)
- 과장·낚시 금지, 본문 내용과 정확히 일치할 것
- 좋은 예: "인스타그램 게시물 강제삭제 대처방법 총정리 2026" (가독성 좋게 띄어쓰기)

### 3. 본문 규칙
- **분량(필수): 4개 섹션 본문 글자수 합계가 공백 포함 2,500자 이상**이어야 합니다. 네이버 상위노출의 핵심 조건이므로 절대 미달하지 마세요. (각 섹션 최소 {section_min}자 → 합계 2,500자+)
- 분량을 채우되 물타기·반복으로 늘리지 말고, 구체적 사례·수치·단계별 설명·체크리스트로 밀도 있게 채울 것
- 원본 자료의 핵심 주장·정보를 살리되, 1인칭 경험담 스타일로 생생하게 작성 (원본이 직접 쓴 글이면 그 말투도 유지)
- 핵심 키워드 3개를 본문 전체에 자연스럽게 반복 (각 키워드 3~6회, 부자연스러운 키워드 스터핑 금지)
- 키워드는 반드시 띄어쓰기해 자연스럽게 쓸 것 (예: '인스타그램 게시물 강제삭제'). 붙여쓰기 금지.
- 첫 문단 첫 문장에 가장 중요한 키워드를 포함
- 【모바일 가독성 — 가장 중요】 한 문단은 최대 2문장, 모바일 화면에서 3줄을 절대 넘기지 말 것.
  문장이 길어지면 끊어서 줄바꿈(\\n)하고, 문단 사이에도 빈 줄로 여백을 충분히 둘 것.
  (네이버 블로그 독자는 모바일에서 3줄 넘는 문단이 나오면 바로 이탈함)
- 【특수문자·마크다운 절대 금지】 **, *, #, ~, _, 백틱, 마크다운 볼드/헤딩 기호를 본문에 절대 쓰지 말 것.
  강조가 필요하면 기호 없이 문장으로 표현. (AI가 쓴 티가 나면 안 됨)
  목록이 필요하면 '✅', '▶', '☑', 'STEP 1' 같은 자연스러운 표기나 '1.' 번호만 사용.
- 구체적인 수치·비교·리스트·실전 팁 포함 (추상적 설명 지양)
- 맞춤법과 띄어쓰기를 완벽하게 교정하여 작성 (오탈자 0개를 목표)
- 소제목(heading)에도 '##', '**' 등 어떤 기호도 넣지 말 것 (순수 텍스트로만)

### 3-1. 글쓰기 스타일 (★★★ 이 블로그 고유 톤 — 반드시 이대로)
이 블로그는 친근한 1인칭 '경험 공유형' 말투다. 아래 스타일을 그대로 따라 써라:
- 말투: 친구에게 설명하듯 친근한 구어체 존댓말. "~인데요", "~합니다!", "~하시면 됩니다", "~하시기 바랍니다".
- 솔직한 감정·유머를 자연스럽게 섞기: "ㅠ", "ㅠ;;", "암튼", "조금 킹받는게", "~한듯" 등. 너무 딱딱하지 않게.
- 괄호 안에 솔직한 부연/팁/속마음을 자주 넣기. 예: "(굳이 처음부터 비싼 거 필요 없습니다)", "(둘 다 필요없음. 선택하면 돈 내라고 함..ㅠ)"
- 어려운 용어는 반드시 쉬운 비유로 풀기. 예: "PHP가 무엇이냐면?", "SSL은 자물쇠라고 생각하시면 되고, HTTPS는 HTTP + SSL 이라고 보시면 됩니다."
- 관련 있으면 전문가 자문/지인 대화를 인용 형식으로: "01) L 대표님 : ...", "02) H 대표님 : ...", 그리고 "최종 채택 : ○○" 처럼 결론을 또렷이 표시.
- 구체적 수치·날짜·가격을 그대로: "한 달 4.5달러 = 6,900원 (26년 6월 기준)" 같은 식.
- 【줄바꿈 — 매우 중요】 한 문장도 호흡 단위로 2~3줄로 잘게 끊어 줄바꿈(\\n). 한 줄은 대략 15~22자. 예:
  "얼마전에 호스팅 서버 벌쳐가\\n해킹당해서 홈페이지가 통째로\\n날아간다는 소식을 전했는데요."
- 【강조 라인 ★】 각 섹션에서 가장 중요한 핵심 결론·요약 문장 1~2줄은 줄 맨 앞에 "★ "를 붙일 것.
  (발행 시 그 줄만 굵은 글씨로 표시됨. 남발 금지 — 섹션당 최대 2줄.)
- 【비유 등식】 어려운 개념은 "A = B (쉬운 예)" 형태의 등식 한 줄로 정리하고 ★로 강조. 예:
  "★ AI 플러그인 = 전기 제품 (청소기 같은 거)\\n★ 커넥터 = 전기 콘센트"
- 【목록 ▶】 나열이 필요하면 각 항목을 "▶ "로 시작하는 줄로 (발행 시 굵게 표시됨). 예:
  "▶ Anthropic (Claude 모델 기반, 텍스트 생성)"
- 과장된 마케팅 문구·AI 티 나는 표현 금지. 진짜 사람이 자기 경험을 풀어쓰듯.

### 4. 글 구성 4단계 (각 섹션 최소 {section_min}자) — 위 스타일로 작성
1. empathy(도입 스토리): 개인 경험·상황으로 친근하게 시작. 첫 문장에 메인 키워드 포함. 왜 이 글을 쓰는지 맥락. (필요하면 지인/전문가 자문 인용)
2. information(핵심 정보·배경): 알아야 할 정보를 쉽게. 어려운 용어는 비유로 풀고, 수치·비교 포함. 전문가 자문 결론도 여기서.
3. experience(실전 단계별 가이드): 직접 해본 과정을 단계별로. how-to/설치/세팅 글이면 "1. ○○ / 2. ○○"처럼 번호 단계로 쓰고, 각 단계에 솔직한 팁·주의(괄호 코멘트) 넣기.
4. action(마무리): 격려와 정리로 따뜻하게 닫기.
   ※ 맨 끝의 문의/홍보 CTA(카카오 채널 안내)는 시스템이 자동으로 붙이므로 여기서는 작성하지 말 것.
   '댓글·공감·구독 눌러주세요' 같은 일반 CTA도 넣지 말 것 (중복 방지).

### 5. 태그: 3~5개 (핵심 키워드 3개 + 연관 키워드 1~2개)

### 5-1. 썸네일 카피 (thumbnail_copy — 제목과 별개의 짧은 후킹 문구)
- 썸네일 상단에 크고 굵게 올라갈 카피. **2~3줄**(줄바꿈 \\n), 각 줄 6~14자.
- 제목을 그대로 줄이지 말고, 클릭을 부르는 임팩트 카피로 재구성 (숫자·결과·호기심).
  예: "인스타 스레드 틱톡\\n보안철저한 SNS 크롤링\\n할때 딱인 Apify 서비스"
  예: "워드프레스 AI 플러그인\\nClaude API 키 연결\\n완전 정복"
- 메인 키워드(또는 그 축약형)를 자연스럽게 포함. 특수문자·마크다운 금지.
- thumbnail_emphasis: 카피에서 컬러(초록→주황)로 강조할 단어/구 1~2개
  (카피 안에 실제로 포함된 문자열 그대로. 예: ["AI 플러그인", "Claude API"]).

### 6. 카테고리: 아래 3개 중 글 내용에 가장 맞는 것 정확히 1개
- "AI": AI 도구, LLM, 챗봇, 인공지능 활용 관련
- "리뷰박사": 제품/서비스/앱 리뷰, 후기, 가격 비교
- "IT Tech": 개발, 코딩, 소프트웨어, IT 기기, 테크 트렌드 (위 2개에 해당 없는 IT 주제)

## 제출 방법
위 내용을 바탕으로 **submit_blog_post 도구를 호출**해 결과를 제출하세요.

반드시 지킬 것:
- sections는 정확히 4개 항목의 **배열**이며 순서는 empathy → information → experience → action 입니다.
- 각 항목은 section_type, heading, body, image_query **네 필드를 가진 개별 객체**입니다.
- sections 전체나 각 항목을 하나의 문자열로 합치지 마세요. 반드시 객체 4개로 나누어 도구 인자로 전달하세요.
- 각 섹션 body는 최소 {section_min}자, heading에는 "##" 기호를 넣지 마세요.
- image_query는 해당 섹션을 대표하는 영어 검색어입니다 (예: 'AI coding laptop desk').
"""


PROOFREAD_PROMPT = """다음은 네이버 블로그에 올릴 글의 제목과 본문입니다.
의미·문장 구조·문단 구성은 그대로 두고, **맞춤법과 띄어쓰기만** 한국어 표준에 맞게 교정해 주세요.
새로운 내용을 추가하거나 삭제하지 말고, 오탈자/띄어쓰기/조사 오류만 자연스럽게 고치세요.

제목:
{title}

본문:
{body}

위 글을 교정해 **submit_proofread 도구**로 제출하세요 (title, body 두 필드, 원본 줄바꿈/소제목 구조 유지).
"""


# ── Claude tool use(structured output) 스키마 ──────────────────────
# 텍스트 JSON 파싱 대신 도구 입력으로 받아 JSON 파싱 에러를 원천 차단한다.
BLOG_TOOL = {
    "name": "submit_blog_post",
    "description": "스레드 글을 확장한 네이버 블로그 글을 구조화하여 제출한다.",
    "input_schema": {
        "type": "object",
        "properties": {
            "core_keywords": {
                "type": "array", "items": {"type": "string"},
                "description": "핵심 키워드 정확히 3개",
            },
            "title": {"type": "string", "description": "공백 포함 25~35자, 키워드 3개 포함, 후킹 제목"},
            "meta_description": {"type": "string", "description": "메인 키워드 포함 요약(150자 이내)"},
            "category": {"type": "string", "enum": ALLOWED_CATEGORIES},
            "sections": {
                "type": "array",
                "description": "공감/정보/경험/행동 순서의 4개 섹션",
                "items": {
                    "type": "object",
                    "properties": {
                        "section_type": {"type": "string", "enum": ["empathy", "information", "experience", "action"]},
                        "heading": {"type": "string", "description": "## 기호 없는 순수 텍스트 소제목"},
                        "body": {"type": "string"},
                        "image_query": {"type": "string", "description": "english unsplash search term"},
                        "screenshot_indices": {
                            "type": "array", "items": {"type": "integer"},
                            "description": "첨부 스크린샷이 있을 때만 채운다. 이 섹션의 내용과 가장 잘 맞는 스크린샷 번호들(0부터 시작, 업로드 순서). 첨부가 없으면 빈 배열.",
                        },
                    },
                    "required": ["section_type", "heading", "body", "image_query"],
                },
            },
            "tags": {"type": "array", "items": {"type": "string"}, "description": "3~5개"},
            "thumbnail_copy": {
                "type": "string",
                "description": "썸네일용 후킹 카피. 8~18자, 줄바꿈 \\n 1개로 2줄, 메인 키워드 포함, 특수문자 금지. 예: '클로드 API 연결\\n10분이면 끝'",
            },
            "thumbnail_emphasis": {
                "type": "array", "items": {"type": "string"},
                "description": "카피에서 컬러 강조할 단어/구 1~2개 (thumbnail_copy 안에 실제 포함된 문자열 그대로)",
            },
        },
        "required": ["core_keywords", "title", "category", "sections", "tags", "thumbnail_copy"],
    },
}

PROOFREAD_TOOL = {
    "name": "submit_proofread",
    "description": "맞춤법·띄어쓰기를 교정한 제목과 본문을 제출한다.",
    "input_schema": {
        "type": "object",
        "properties": {
            "title": {"type": "string"},
            "body": {"type": "string", "description": "원본의 줄바꿈/소제목 구조 유지"},
        },
        "required": ["title", "body"],
    },
}


class KeywordStat(BaseModel):
    """핵심 키워드별 본문 반영 통계 (UI 키워드 밀도 표시용)."""
    keyword: str
    body_count: int
    in_title: bool


class ExpandResult(BaseModel):
    """스레드 확장 결과 + SEO 자가진단."""
    content: GeneratedContent
    core_keywords: List[str]
    title_length: int
    keyword_stats: List[KeywordStat]
    warnings: List[str]
    thumbnail_copy: str = ""             # 썸네일용 후킹 카피 (2줄, \n 포함 가능)
    thumbnail_emphasis: List[str] = []   # 카피에서 컬러 강조할 단어 1~2개

    def to_payload(self) -> dict:
        """웹 UI(미리보기·수정)로 보낼 직렬화 형태."""
        return {
            "title": self.content.title,
            "title_length": self.title_length,
            "core_keywords": self.core_keywords,
            "category": self.content.category,
            "tags": self.content.tags,
            "meta_description": self.content.meta_description,
            "body": self.content.body,
            "thumbnail_copy": self.thumbnail_copy,
            "thumbnail_emphasis": self.thumbnail_emphasis,
            "sections": [s.model_dump() for s in self.content.sections],
            "keyword_stats": [k.model_dump() for k in self.keyword_stats],
            "warnings": self.warnings,
        }


class ThreadExpander:
    """Claude(기본) 또는 GPT로 스레드 글을 블로그 글로 확장."""

    def __init__(
        self,
        provider: str = "claude",
        claude_api_key: Optional[str] = None,
        openai_api_key: Optional[str] = None,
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

    # ── 공개 API ──────────────────────────────────────────────

    def expand(
        self,
        thread_text: str = "",
        keywords: str = "",
        tone: str = "친근하고 정보성 있는",
        target_length: int = 2800,
        proofread: bool = False,
        images: Optional[list] = None,
        keyword_candidates: Optional[list] = None,
        on_progress: Optional[Callable[[str], None]] = None,
    ) -> ExpandResult:
        """스레드 글 또는 스크린샷 이미지 → 블로그 확장 글.

        thread_text 와 images 중 최소 하나는 있어야 한다.

        Args:
            thread_text:   스레드/메모 원문 (이미지만 줄 경우 비워도 됨)
            keywords:      핵심 키워드 3개(콤마 구분). 비우면 AI가 자동 추출.
            target_length: 목표 본문 글자수 (기본 2800, 네이버 상위노출용 2500자+ 권장)
            proofread:     True면 생성 후 맞춤법 2차 교정 패스 추가
            images:        Claude 비전 입력 [{"media_type":"image/jpeg","data":"<base64>"}...]
            on_progress:   진행상황 콜백(str)
        """
        notify = on_progress or (lambda m: None)
        # 네이버 상위노출은 본문 2500자 이상이 유리 → 4섹션 합계가 최소 2500자를 넘도록
        # 섹션당 하한을 625자로(625×4=2500) 강제. target_length가 더 크면 그에 맞춰 늘어남.
        section_min = max(target_length // 4, 625)
        images = images or []
        if not thread_text.strip() and not images:
            raise ValueError("스레드 글 또는 스크린샷 이미지 중 하나는 입력해주세요.")

        if keywords.strip():
            kw_instruction = (
                f"다음 3개를 핵심 키워드로 **반드시 그대로** 사용하세요: {keywords.strip()}"
            )
        elif keyword_candidates:
            # 네이버 실데이터(검색량·문서수) 기반 후보 → Claude는 '관련성'만 판단해 3개 확정
            def _fmt(c):
                docs = f"{c['docs']:,}" if c.get("docs") is not None else "확인불가"
                return (f"- {c['keyword']} (월간검색량 {c['volume']:,} / "
                        f"블로그문서 {docs} / 골든점수 {c['golden_score']})")
            lines = "\n".join(_fmt(c) for c in keyword_candidates)
            kw_instruction = (
                "아래는 네이버 실제 데이터로 검증한 후보 키워드입니다. 골든점수가 높을수록 "
                "'검색량 대비 경쟁 콘텐츠(블로그 문서)가 적어' 상위노출에 유리합니다.\n"
                f"{lines}\n"
                "이 후보 중 원본 자료의 내용과 자연스럽게 연결되는 **3개를 골라 핵심 키워드로 반드시 사용**하세요.\n"
                "- 골든점수가 높은 것을 우선하되, 내용과 무관한 키워드를 억지로 넣지는 마세요 "
                "(관련성 있는 후보가 3개 미만이면 부족한 만큼만 직접 선정).\n"
                "- 후보가 붙여쓰기로 되어 있으면 띄어쓰기해 자연스럽게 쓰세요 (예: '블로그글쓰기' → '블로그 글쓰기')."
            )
        else:
            kw_instruction = (
                "원본 자료를 분석해 네이버 검색에 유리한 핵심 키워드 3개를 직접 선정하세요. "
                "(검색량이 적당한 중형 키워드 위주, 경쟁이 극심한 대형 단독 키워드는 지양)"
            )

        # 원본 자료 설명 (이미지 / 텍스트 / 둘 다)
        if images and thread_text.strip():
            source = ("위에 첨부된 스크린샷 이미지들의 내용 + 아래 운영자 메모를 종합하세요.\n\n"
                      f"[운영자 메모]\n{thread_text.strip()}")
        elif images:
            source = "위에 첨부된 스크린샷 이미지들의 내용을 꼼꼼히 읽고 파악하세요. 스크린샷이 유일한 원본 자료입니다."
        else:
            source = thread_text.strip()

        prompt = THREAD_EXPAND_PROMPT.format(
            thread_text=source,
            keyword_instruction=kw_instruction,
            section_min=section_min,
        )
        if tone and tone != "친근하고 정보성 있는":
            prompt += f"\n\n## 톤앤매너\n글 전체를 '{tone}' 톤으로 작성하세요.\n"

        # 스크린샷 첨부 시: 각 스크린샷을 '내용이 가장 맞는 섹션'에 배정하게 한다.
        # (발행 때 이 배정대로 본문 문맥 위치에 삽입 — 단순 순서 분배가 아니라 의미 매칭)
        if images:
            n_imgs = len([1 for img in images if img.get("data")])
            prompt += (
                f"\n\n## 스크린샷 배치 (★중요)\n"
                f"첨부된 스크린샷은 총 {n_imgs}장이며 번호는 업로드 순서대로 0부터 {n_imgs - 1}까지입니다.\n"
                "각 스크린샷의 '내용'을 보고, 그 스크린샷이 설명·뒷받침하는 섹션을 골라 "
                "해당 섹션 객체의 screenshot_indices 배열에 그 번호를 넣으세요.\n"
                "- 순서대로 기계적으로 나누지 말고, 스크린샷이 보여주는 화면·내용과 섹션 주제가 맞는 곳에 배정할 것.\n"
                "- 연속된 단계(설치/세팅 등) 스크린샷은 그 단계를 설명하는 섹션(주로 experience)에 모아 넣어도 됩니다.\n"
                f"- 모든 스크린샷(0~{n_imgs - 1})이 어느 한 섹션에는 반드시 배정되도록 하고, 같은 번호를 두 섹션에 넣지 마세요.\n"
                "- 본문 글 안에는 이미지 자리표시(이미지1 등)를 쓰지 말 것. 배치는 screenshot_indices로만 표현합니다.\n"
            )

        # 비전: 이미지가 있으면 content를 [이미지 블록…, 텍스트 프롬프트] 로 구성
        if images:
            content = [
                {"type": "image",
                 "source": {"type": "base64",
                            "media_type": img.get("media_type", "image/jpeg"),
                            "data": img["data"]}}
                for img in images if img.get("data")
            ]
            content.append({"type": "text", "text": prompt})
            notify(f"🖼 스크린샷 {len(content) - 1}장을 읽고 있어요...")
        else:
            content = prompt
            notify("📋 원본 글을 분석하고 있어요...")

        notify("🤖 Claude가 블로그 글로 확장 중이에요... (30초~1분 걸려요)")
        data = self._invoke_valid(content, BLOG_TOOL, notify)

        result = self._build_result(data)

        if proofread:
            notify("🔍 맞춤법을 다시 한번 점검하고 있어요...")
            result = self._proofread(result, notify)

        notify(f"✅ 블로그 글 초안 완성: {result.content.title}")
        logger.info(f"Expanded thread → '{result.content.title}' "
                    f"({result.title_length}자, 경고 {len(result.warnings)}개)")
        return result

    # ── 내부: LLM 호출 ────────────────────────────────────────

    def _invoke(self, content, tool: dict) -> dict:
        """프롬프트(문자열) 또는 멀티모달 content(이미지+텍스트 블록 리스트) → 구조화된 dict.

        Claude는 tool use(structured output)로 받아 JSON 파싱 자체를 생략한다
        → 본문 속 따옴표/특수문자로 인한 JSON 깨짐이 원천적으로 불가능.
        OpenAI는 json_object 모드 + 견고한 추출로 처리(텍스트 전용).
        """
        if self.provider == "claude":
            resp = self.client.messages.create(
                model=CLAUDE_MODEL,
                max_tokens=MAX_OUTPUT_TOKENS,
                tools=[tool],
                tool_choice={"type": "tool", "name": tool["name"]},
                messages=[{"role": "user", "content": content}],
            )
            for block in resp.content:
                if getattr(block, "type", None) == "tool_use":
                    return dict(block.input)
            # 방어적 폴백: 도구 호출이 없으면 text에서 JSON 추출
            text = "".join(getattr(b, "text", "") for b in resp.content
                           if getattr(b, "type", None) == "text")
            return json.loads(self._extract_json(text))

        # OpenAI
        resp = self.client.chat.completions.create(
            model=OPENAI_MODEL,
            max_tokens=MAX_TOKENS,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": "You expand Threads posts into Korean Naver blog posts. Respond only with valid JSON matching the requested fields."},
                {"role": "user", "content": content if isinstance(content, str) else str(content)},
            ],
        )
        return json.loads(self._extract_json(resp.choices[0].message.content))

    @staticmethod
    def _extract_json(text: str) -> str:
        """텍스트에서 JSON 객체만 견고하게 추출 (코드펜스/잡텍스트 제거)."""
        text = (text or "").strip()
        if text.startswith("```"):
            text = text.split("\n", 1)[1] if "\n" in text else text
            if text.endswith("```"):
                text = text[:-3]
            text = text.strip()
        start, end = text.find("{"), text.rfind("}")
        if start != -1 and end != -1 and end > start:
            return text[start:end + 1]
        return text

    def _invoke_valid(self, content, tool: dict, notify: Callable, retries: int = 3,
                      min_sections: int = 4, min_total_chars: int = 2300) -> dict:
        """sections 구조·개수·분량이 기준을 만족할 때까지 재시도.

        - 구조: dict 배열 (LLM이 드물게 문자열/문자열배열로 줌 → normalize로 1차 복원)
        - 개수: 4개(공감→정보→경험→행동) 미만이면 재생성
        - 분량: 본문 합계(공백 포함)가 기준 미달이면 재생성 — 네이버 상위노출 2,500자 조건
        재시도 때는 무엇이 미달인지 피드백을 프롬프트에 붙여 같은 실수를 반복하지 않게 한다.
        전부 실패하면 그중 가장 긴 응답을 반환(없는 것보단 낫다 — 경고는 reanalyze가 표시).
        """
        data: dict = {}
        best: dict | None = None
        best_score = -1
        for attempt in range(retries + 1):
            data = self._normalize(self._invoke(content, tool))
            secs = data.get("sections")
            ok_shape = isinstance(secs, list) and secs and all(isinstance(x, dict) for x in secs)
            if ok_shape:
                total = sum(len(str(x.get("body", ""))) for x in secs)
                body_all = "\n".join(
                    f"{x.get('heading', '')}\n{x.get('body', '')}" for x in secs
                )
                kws = [str(k).strip() for k in (data.get("core_keywords") or [])[:3] if str(k).strip()]
                # 핵심 키워드가 본문에 실제로 녹았는지 (0~1회 = 사실상 미반영 → 재작성 대상)
                missing = [k for k in kws if body_all.count(k) < 2]
                if len(secs) >= min_sections and total >= min_total_chars and not missing:
                    return data
                # 실패 대비 최선 응답 보존: 키워드 반영 개수 우선, 다음 분량
                score = (len(kws) - len(missing)) * 100_000 + total
                if score > best_score:
                    best, best_score = data, score
                problems = []
                if len(secs) < min_sections:
                    problems.append(f"섹션 {len(secs)}개(4개 필요)")
                if total < min_total_chars:
                    problems.append(f"본문 합계 {total}자({min_total_chars}자+ 필요)")
                if missing:
                    problems.append("핵심 키워드 " + ", ".join(f"'{m}'" for m in missing)
                                    + " 이(가) 본문에 거의 안 나옴(각 3회+ 필요)")
                problem = " / ".join(problems)
            else:
                problem = f"sections 구조 비정상({type(secs).__name__})"
            if attempt < retries:
                notify(f"⚠️ 기준 미달({problem}) — 보완해서 다시 쓰는 중...")
                logger.warning(f"expand 재시도 {attempt + 1}/{retries}: {problem}")
                content = self._with_feedback(
                    content,
                    f"직전 응답이 기준 미달이었습니다: {problem}.\n"
                    "이번에는 반드시:\n"
                    "- sections를 정확히 4개(empathy → information → experience → action)로.\n"
                    "- 각 섹션 body를 구체적 사례·수치·단계로 충분히 길게 (4개 합계 공백 포함 2,500자+).\n"
                    "- 선정한 핵심 키워드 3개를 각각 본문에 **정확히 그 표기 그대로(띄어쓰기 포함)** "
                    "3회 이상 자연스럽게 녹일 것. 도저히 자연스럽게 3회를 못 넣겠는 키워드라면, "
                    "그 키워드 대신 실제로 녹일 수 있는 다른 키워드로 교체하고 "
                    "core_keywords·제목·본문에 일관되게 반영하세요.",
                )
        return best or data

    @staticmethod
    def _with_feedback(content, feedback: str):
        """재시도용 피드백을 프롬프트에 덧붙인다 (텍스트/멀티모달 모두 지원)."""
        suffix = f"\n\n## 재작성 지시 (반드시 반영)\n{feedback}"
        if isinstance(content, str):
            return content + suffix
        # 멀티모달: 마지막 텍스트 블록에 덧붙임 (이미지 블록은 그대로)
        out = list(content)
        for i in range(len(out) - 1, -1, -1):
            if isinstance(out[i], dict) and out[i].get("type") == "text":
                out[i] = {**out[i], "text": out[i]["text"] + suffix}
                return out
        out.append({"type": "text", "text": suffix.strip()})
        return out

    @staticmethod
    def _normalize(data: dict) -> dict:
        """sections가 (잘린) JSON 문자열·문자열 배열로 와도 dict 배열로 복원."""
        s = data.get("sections")
        if isinstance(s, str):
            s = ThreadExpander._loads_loose(s)
        cleaned = []
        for item in (s or []):
            if isinstance(item, dict):
                cleaned.append(item)
            elif isinstance(item, str):
                for obj in ThreadExpander._loads_loose(item):
                    if isinstance(obj, dict):
                        cleaned.append(obj)
        data["sections"] = cleaned
        return data

    @staticmethod
    def _loads_loose(s: str) -> list:
        """JSON 배열 문자열을 파싱. 잘려서 깨졌으면 완성된 {...} 객체만 복구."""
        s = (s or "").strip()
        try:
            parsed = json.loads(s)
            return parsed if isinstance(parsed, list) else [parsed]
        except Exception:
            pass
        # 부분 복구: 중괄호 균형으로 완성된 객체만 추출 (잘린 마지막 객체는 버림)
        objs, depth, start = [], 0, None
        for i, ch in enumerate(s):
            if ch == "{":
                if depth == 0:
                    start = i
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0 and start is not None:
                    try:
                        objs.append(json.loads(s[start:i + 1]))
                    except Exception:
                        pass
                    start = None
        return objs

    def _proofread(self, result: ExpandResult, notify: Callable) -> ExpandResult:
        """생성된 제목/본문을 맞춤법·띄어쓰기 2차 교정."""
        try:
            prompt = PROOFREAD_PROMPT.format(
                title=result.content.title,
                body=result.content.body,
            )
            data = self._invoke(prompt, PROOFREAD_TOOL)
            new_title = data.get("title", result.content.title).strip()
            new_body = data.get("body", result.content.body).strip()
            result.content.title = new_title
            result.content.body = new_body
            # 통계 재계산
            return self._reanalyze(result, new_title, new_body)
        except Exception as exc:
            logger.warning(f"맞춤법 2차 교정 실패(원본 유지): {exc}")
            return result

    # ── 내부: 파싱 + 자가진단 ─────────────────────────────────

    def _build_result(self, data: dict) -> ExpandResult:
        sections = [ContentSectionData(**s) for s in data.get("sections", []) if isinstance(s, dict)]
        if not sections:
            raise ValueError("AI가 본문 섹션을 제대로 만들지 못했어요. 잠시 후 다시 시도해주세요.")

        # 본문 조립: 소제목은 "## " 프리픽스 (content_parser / post_single 호환)
        body_parts: list[str] = []
        for s in sections:
            if s.body.lstrip().startswith("## "):
                body_parts.append(s.body.strip())
            else:
                body_parts.append(f"## {s.heading}\n\n{s.body.strip()}")
        full_body = "\n\n".join(body_parts).strip()
        if not full_body:
            full_body = data.get("body", "")

        # 태그 3~5개 정규화 (중복/# 제거)
        tags: list[str] = []
        seen = set()
        for t in data.get("tags", []):
            t = str(t).strip().lstrip("#").strip()
            if t and t.lower() not in seen:
                tags.append(t)
                seen.add(t.lower())
        tags = tags[:5]

        core_keywords = [str(k).strip() for k in data.get("core_keywords", []) if str(k).strip()][:3]

        category = data.get("category", "IT Tech").strip()
        if category not in ALLOWED_CATEGORIES:
            category = self._coerce_category(category)

        content = GeneratedContent(
            title=data.get("title", "").strip().strip('"').strip("'"),
            body=full_body,
            tags=tags,
            sections=sections,
            meta_description=data.get("meta_description", ""),
            category=category,
        )
        thumb_copy = str(data.get("thumbnail_copy", "")).strip()
        thumb_emph = [str(e).strip() for e in (data.get("thumbnail_emphasis") or []) if str(e).strip()][:2]
        return self._reanalyze(
            ExpandResult(content=content, core_keywords=core_keywords,
                         title_length=0, keyword_stats=[], warnings=[],
                         thumbnail_copy=thumb_copy, thumbnail_emphasis=thumb_emph),
            content.title, full_body,
        )

    def _reanalyze(self, result: ExpandResult, title: str, body: str) -> ExpandResult:
        """제목/본문 기준으로 키워드 통계 + SEO 경고 재산출."""
        title = (title or "").strip()
        warnings: list[str] = []
        stats: list[KeywordStat] = []

        for kw in result.core_keywords:
            cnt = body.count(kw)
            in_title = kw in title
            stats.append(KeywordStat(keyword=kw, body_count=cnt, in_title=in_title))
            if not in_title:
                warnings.append(f"제목에 핵심 키워드 '{kw}'가 없습니다")
            if cnt < 3:
                warnings.append(f"본문에 '{kw}'가 {cnt}회만 나옵니다 (3회 이상 권장)")

        tlen = len(title)
        if tlen < TITLE_MIN:
            warnings.append(f"제목이 {tlen}자로 짧습니다 (권장 {TITLE_MIN}~{TITLE_MAX}자)")
        elif tlen > TITLE_MAX:
            warnings.append(f"제목이 {tlen}자로 깁니다 (권장 {TITLE_MIN}~{TITLE_MAX}자)")

        n_tags = len(result.content.tags)
        if n_tags < 3:
            warnings.append(f"태그가 {n_tags}개입니다 (3~5개 권장)")

        result.title_length = tlen
        result.keyword_stats = stats
        result.warnings = warnings
        return result

    @staticmethod
    def _coerce_category(value: str) -> str:
        """LLM이 허용 외 카테고리를 주면 키워드로 매핑, 그래도 모르면 IT Tech."""
        v = value.lower()
        if any(t in v for t in ["ai", "인공지능", "llm", "챗봇", "gpt"]):
            return "AI"
        if any(t in v for t in ["리뷰", "후기", "review"]):
            return "리뷰박사"
        return "IT Tech"

    @staticmethod
    def _strip_code_fences(text: str) -> str:
        text = text.strip()
        if text.startswith("```"):
            text = text.split("\n", 1)[1] if "\n" in text else text
            if text.endswith("```"):
                text = text[:-3]
        return text.strip()
