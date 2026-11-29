"""
3단계: 내 사진·말투·핵심 정보 기반 AI 블로그 원고 생성 및 발행 전 자동 검수 모듈
- Gemini Interactions API (gemini-3.8-flash) 멀티모달(이미지+텍스트) 연동
- 내 블로그 기존 포스팅 URL에서 문체(종결어미·문단 호흡·인사말) 자동 추출
- 생성된 초안에 대한 즉시 형태소(Kiwi)·금칙어·SEO 최적화 점수 자동 검수
"""
from typing import Dict, Any, List, Optional
import os
import re
import httpx
from google import genai

from analyzers.post_suite_analyzer import fetch_post_content
from analyzers.naver_api_client import fetch_live_blog_rss_info
from analyzers.morpheme_analyzer import analyze_text_morphemes
from analyzers.forbidden_words import analyze_forbidden_words

TONE_PRESETS: Dict[str, Dict[str, str]] = {
    "friendly_neighbor": {
        "name": "친근한 이웃 공감형 (~해요, ~했답니다)",
        "endings": "~해요, ~했답니다, ~더라고요, ~같아요",
        "greeting_style": "안녕하세요 이웃님들! 오늘도 반가운 소식과 함께 찾아왔어요 :)",
        "closing_style": "오늘 정리해 드린 후기가 도움이 되셨다면 공감과 댓글 부탁드려요! 좋은 하루 보내세요~",
        "description": "일상·맛집·카페·육아·라이프스타일 블로그에 가장 자연스럽게 어울리는 따뜻한 말투",
    },
    "professional_info": {
        "name": "깔끔한 전문가 정보 전달형 (~습니다, ~합니다)",
        "endings": "~습니다, ~합니다, ~입니다, ~바랍니다",
        "greeting_style": "안녕하세요. 오늘은 많은 분들이 궁금해하시는 핵심 정보를 체계적으로 정리해 드리겠습니다.",
        "closing_style": "이상으로 핵심 내용을 모두 살펴보았습니다. 추가로 궁금한 점은 댓글로 남겨주시면 답변드리겠습니다.",
        "description": "IT·테크·경제·법률·노하우·전문 리뷰 블로그에서 신뢰도를 높여주는 정돈된 말투",
    },
    "honest_review": {
        "name": "솔직 담백한 내돈내산 리뷰형 (~더라고요, ~인 듯!)",
        "endings": "~더라고요, ~였어요, ~인 듯해요, ~추천합니다",
        "greeting_style": "요즘 핫하다고 해서 저도 직접 다녀와(사용해) 봤는데요! 솔직한 장단점을 공유해 볼게요.",
        "closing_style": "고민 중이신 분들께 현실적인 참고가 되었길 바랍니다! 궁금한 점은 편하게 물어보세요 :)",
        "description": "내돈내산 제품 리뷰, 솔직 방문기, 비교 분석 포스팅에 적합한 생생한 후기 말투",
    },
}


def _analyze_korean_style_from_text(sample_text: str) -> Dict[str, Any]:
    """
    기존 블로그 본문 텍스트에서 종결어미 비율, 문단 길이, 감탄사/이모티콘 습관을 분석합니다.
    """
    lines = [ln.strip() for ln in sample_text.split("\n") if ln.strip()]
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", sample_text) if p.strip()]

    haeyo_cnt = len(re.findall(r"(?:해요|했어요|더라고요|네요|거든요|답니다|인가요|볼게요|할게요)[.!?~)]*\s*$", sample_text, re.MULTILINE))
    hamnida_cnt = len(re.findall(r"(?:습니다|합니다|입니다|랍니다|겠습니다)[.!?]*\s*$", sample_text, re.MULTILINE))
    banmal_cnt = len(re.findall(r"(?:했음|좋음|추천함|한다|였다|이다)[.!?]*\s*$", sample_text, re.MULTILINE))

    if haeyo_cnt >= hamnida_cnt and haeyo_cnt >= banmal_cnt:
        detected_tone = "친근한 해요체·공감형 (~해요, ~더라고요, ~네요)"
        dominant_key = "friendly_neighbor"
    elif hamnida_cnt > haeyo_cnt:
        detected_tone = "정중하고 깔끔한 합쇼체 (~습니다, ~합니다)"
        dominant_key = "professional_info"
    else:
        detected_tone = "담백한 요약·기록형 (~함, ~이다 혼합)"
        dominant_key = "honest_review"

    avg_line_len = round(sum(len(ln) for ln in lines) / max(len(lines), 1))
    opening_sample = lines[0][:100] if lines else ""
    closing_sample = lines[-1][:100] if len(lines) > 1 else ""

    return {
        "detected_tone": detected_tone,
        "dominant_preset": dominant_key,
        "avg_sentence_length": avg_line_len,
        "paragraph_count": len(paragraphs),
        "opening_habit": opening_sample,
        "closing_habit": closing_sample,
        "sample_excerpt": sample_text[:500],
    }


async def extract_blog_writing_style(
    style_url_or_id: Optional[str] = None,
    tone_preset: str = "friendly_neighbor",
) -> Dict[str, Any]:
    """
    참고할 내 블로그 포스팅 URL(또는 블로그 ID)이 주어지면 실제 글을 크롤링해 말투를 분석하고,
    없으면 선택한 프리셋 말투 프로필을 반환합니다.
    """
    preset = TONE_PRESETS.get(tone_preset, TONE_PRESETS["friendly_neighbor"])

    if style_url_or_id and style_url_or_id.strip():
        raw = style_url_or_id.strip()
        try:
            # 개별 포스팅 URL인 경우 본문 전체에서 문체 추출
            post_data = await fetch_post_content(raw)
            analyzed = _analyze_korean_style_from_text(post_data["body_text"])
            return {
                "source": "blog_post_url",
                "source_url": post_data["post_url"],
                "source_title": post_data["title"],
                **analyzed,
            }
        except Exception:
            # 블로그 아이디만 입력된 경우 RSS 최근 포스트 요약에서 문체 추출 시도
            try:
                rss_info = await fetch_live_blog_rss_info(raw)
                combined = "\n\n".join(
                    p.get("description", "") for p in rss_info.get("posts", [])[:5]
                )
                if combined.strip():
                    analyzed = _analyze_korean_style_from_text(combined)
                    return {
                        "source": "blog_rss",
                        "source_url": f"https://blog.naver.com/{rss_info.get('blog_id', raw)}",
                        "source_title": rss_info.get("blog_title", raw),
                        **analyzed,
                    }
            except Exception:
                pass

    return {
        "source": "preset",
        "source_url": None,
        "source_title": preset["name"],
        "detected_tone": preset["name"],
        "dominant_preset": tone_preset,
        "avg_sentence_length": 42,
        "paragraph_count": 8,
        "opening_habit": preset["greeting_style"],
        "closing_habit": preset["closing_style"],
        "sample_excerpt": f"{preset['greeting_style']}\n({preset['endings']} 위주의 자연스러운 문체)",
    }


def _build_structured_template_draft(
    target_keyword: str,
    sub_keywords: List[str],
    topic_summary: str,
    key_points: str,
    style_profile: Dict[str, Any],
    image_notes: List[str],
    sponsorship_type: str,
) -> Dict[str, Any]:
    """
    GEMINI_API_KEY 미설정 시에도 사용자의 말투 프로필·키워드·사진 메모·핵심 정보를 반영하여
    네이버 스마트에디터 ONE 최적화 구조(제목 3선 + 사진 가이드 + 소제목 + 본문 + 태그)로 초안을 구성합니다.
    """
    preset_key = style_profile.get("dominant_preset", "friendly_neighbor")
    preset = TONE_PRESETS.get(preset_key, TONE_PRESETS["friendly_neighbor"])
    kw = target_keyword.strip()
    subs = [s.strip() for s in sub_keywords if s.strip()]
    sub1 = subs[0] if len(subs) >= 1 else "솔직 후기"
    sub2 = subs[1] if len(subs) >= 2 else "핵심 정보"

    suggested_titles = [
        f"{kw} {sub1} 직접 경험해 본 장단점 및 {sub2} 총정리",
        f"[{kw}] 실패 없는 선택을 위한 {sub1} & 실전 체크리스트",
        f"{kw} {sub1} : 알아두면 유용한 {sub2}까지 한눈에 보기",
    ]

    bullet_lines = [
        ln.strip("-•* ").strip()
        for ln in key_points.split("\n")
        if ln.strip("-•* ").strip()
    ]
    if not bullet_lines:
        bullet_lines = [
            f"{kw}의 전반적인 특징과 첫인상",
            f"실제 이용해 보며 느낀 {sub1} 포인트",
            f"방문/이용 전 미리 체크하면 좋은 {sub2} 팁",
        ]

    sections: List[str] = []

    # 1. 도입부 (첫 문단에 타겟 키워드 자연스럽게 배치)
    greeting = style_profile.get("opening_habit") or preset["greeting_style"]
    sections.append(
        f"{greeting}\n\n"
        f"요즘 주변에서도 그렇고 많은 분들이 '{kw}'에 대해 관심을 가지시더라고요. "
        f"저 역시 이번 기회에 {topic_summary or kw} 관련해서 직접 꼼꼼하게 알아보고 경험해 보았는데요. "
        f"단순히 표면적인 정보뿐만 아니라 실제로 겪어봐야 알 수 있는 {sub1}와 {sub2} 내용을 정리해 보았습니다."
    )

    if image_notes:
        sections.append(f"📷 [사진 1 배치 권장: {image_notes[0]}]")
    else:
        sections.append(f"📷 [사진 1 배치 권장: {kw} 대표 이미지 또는 전체적인 분위기를 보여주는 첫 사진]")

    # 2. 본론 소제목 1
    sections.append(
        f"■ 1. {kw} 선택 계기와 첫인상\n\n"
        f"처음 {kw} 정보를 찾아볼 때 가장 중요하게 생각했던 기준은 접근성과 실제 만족도였어요. "
        f"{bullet_lines[0]} 부분이 특히 눈에 띄었는데, 사전에 찾아봤던 후기들과 비교해 봐도 기대 이상으로 깔끔하고 체계적인 느낌을 받았습니다.\n\n"
        f"무엇보다 {sub1} 측면에서 디테일하게 신경 쓴 부분들이 보여서 처음 이용하시는 분들도 어렵지 않게 적응하실 수 있을 것 같아요."
    )

    if len(image_notes) >= 2:
        sections.append(f"📷 [사진 2 배치 권장: {image_notes[1]}]")
    else:
        sections.append(f"📷 [사진 2 배치 권장: {sub1} 관련 상세 디테일 컷]")

    # 3. 본론 소제목 2 (핵심 메모 상세 반영)
    detail_points_str = "\n".join(f"• {pt}" for pt in bullet_lines)
    sections.append(
        f"■ 2. 핵심 특징 및 {sub1} 상세 정리\n\n"
        f"제가 직접 체크해 본 핵심 포인트를 한눈에 보기 쉽게 정리해 드릴게요.\n\n"
        f"{detail_points_str}\n\n"
        f"특히 {bullet_lines[min(1, len(bullet_lines) - 1)]} 부분은 실제로 경험해 보니 왜 많은 분들이 {kw} 이야기를 할 때 빼놓지 않고 언급하시는지 바로 이해가 되었답니다. "
        f"과장된 느낌 없이 기본기가 탄탄해서 만족도가 높았어요.\n\n"
        f"또한 공간(또는 구성) 하나하나를 살펴보면 사용자의 편의를 고려한 디테일이 잘 살아 있었는데요. "
        f"처음 방문하거나 이용하시는 분들도 동선이나 이용 방법에서 헷갈릴 부분이 거의 없어서 가족, 연인, 혹은 친구와 함께 찾기에도 무척 쾌적한 환경이었습니다."
    )

    if len(image_notes) >= 3:
        for idx, note in enumerate(image_notes[2:], start=3):
            sections.append(f"📷 [사진 {idx} 배치 권장: {note}]")
    else:
        sections.append(f"📷 [사진 3 배치 권장: {sub2} 또는 추가 비교 사진]")

    # 4. 본론 소제목 3 (장단점 및 팁)
    sections.append(
        f"■ 3. 이용 전 알아두면 좋은 {sub2} & 현실 팁\n\n"
        f"아무리 좋은 곳(제품)이라도 미리 알고 가면 훨씬 알차게 활용할 수 있는 팁이 있기 마련이죠. "
        f"{kw}의 경우 {bullet_lines[-1]} 점을 미리 염두에 두시면 시행착오를 크게 줄이실 수 있습니다. "
        f"개인적으로는 여유 있는 시간대나 사전 정보를 한 번 더 확인하고 활용하시는 것을 추천드려요.\n\n"
        f"추가로 {sub1} 관련해서 자주 물어보시는 부분 중 하나가 가성비와 재방문(재이용) 의사인데요. "
        f"전체적인 퀄리티와 세심한 구성을 고려했을 때 충분히 시간을 내어 경험해 볼 만한 가치가 있었고, 다음번에도 비슷한 일정이 생긴다면 주저 없이 다시 찾게 될 것 같습니다."
    )

    # 5. 마무리 및 공정위 문구
    closing = style_profile.get("closing_habit") or preset["closing_style"]
    closing_block = (
        f"■ 4. {kw} 총평 및 마무리\n\n"
        f"지금까지 {kw} 관련해서 {sub1}부터 실전 {sub2}까지 솔직하게 정리해 보았습니다. "
        f"전반적으로 기대했던 것보다 완성도가 높아서 주변 지인들에게도 추천해 주고 싶은 경험이었어요.\n\n"
        f"{closing}"
    )
    if sponsorship_type == "내돈내산":
        closing_block += "\n\n※ 본 포스팅은 어떠한 대가 없이 직접 비용을 지불하고 작성한 솔직한 내돈내산 후기입니다."
    elif sponsorship_type == "협찬":
        closing_block += "\n\n※ 본 포스팅은 소정의 원고료(또는 제품/서비스)를 제공받아 직접 체험 후 솔직하게 작성되었습니다."

    sections.append(closing_block)

    body_text = "\n\n".join(sections)
    tags = [
        kw.replace(" ", ""),
        f"{kw.replace(' ', '')}{sub1.replace(' ', '')}",
        *[s.replace(" ", "") for s in subs[:4]],
        "내돈내산후기" if sponsorship_type == "내돈내산" else "솔직후기",
        "정보공유",
        "일상기록",
    ]
    unique_tags = list(dict.fromkeys(t for t in tags if t))

    return {
        "engine": "BLAI 한국어 문체 복제 템플릿 엔진 (Gemini API 키 입력 시 멀티모달 LLM 전환)",
        "suggested_titles": suggested_titles,
        "title": suggested_titles[0],
        "body": body_text,
        "hashtags": unique_tags[:10],
    }


async def generate_ai_blog_post(
    target_keyword: str,
    sub_keywords: List[str],
    topic_summary: str,
    key_points: str,
    style_url_or_id: Optional[str] = None,
    tone_preset: str = "friendly_neighbor",
    images: Optional[List[Dict[str, str]]] = None,
    sponsorship_type: str = "내돈내산",
    gemini_api_key: Optional[str] = None,
) -> Dict[str, Any]:
    """
    1) 내 블로그 URL 또는 프리셋에서 말투 프로필을 추출하고,
    2) 업로드한 이미지(멀티모달)와 핵심 메모를 바탕으로 Gemini 3.8 Flash (또는 템플릿 엔진)로 초안을 작성한 뒤,
    3) 생성된 초안에 대해 형태소·금칙어·SEO 최적화 점수를 즉시 검수하여 반환합니다.
    """
    if not target_keyword or not target_keyword.strip():
        raise ValueError("타겟(메인) 키워드를 입력해 주세요.")

    style_profile = await extract_blog_writing_style(
        style_url_or_id=style_url_or_id,
        tone_preset=tone_preset,
    )

    api_key = (gemini_api_key or os.getenv("GEMINI_API_KEY") or "").strip()
    image_list = images or []
    image_notes = [
        img.get("note", "").strip() or f"업로드 사진 {i + 1}"
        for i, img in enumerate(image_list)
    ]

    generated: Optional[Dict[str, Any]] = None

    if api_key:
        system_instruction = (
            "당신은 네이버 블로그 스마트블록 및 VIEW 영역 상위노출 전문 에디터입니다.\n"
            "반드시 아래 규칙을 지켜 네이버 블로그 포스팅 원고를 작성하세요:\n"
            f"1. 문체/말투: '{style_profile['detected_tone']}' 말투를 일관되게 유지하세요.\n"
            f"   - 참고 도입부 습관: {style_profile.get('opening_habit', '')}\n"
            f"   - 참고 마무리 습관: {style_profile.get('closing_habit', '')}\n"
            "2. 의료법·건강기능식품법·금융/과장광고 금칙어(특효, 완치, 디톡스, 지방분해, 원금보장, 최저가, 100%만족, 무조건 등)는 절대 사용하지 마세요.\n"
            "3. 본문 분량은 공백 제외 1,400~2,200자 수준으로 풍부하게 작성하고, 가독성을 위해 문단을 자주 나누며 소제목(■ 1. ...)을 3~4개 포함하세요.\n"
            "4. 타겟 키워드는 제목 가장 앞쪽과 본문 첫 문단에 자연스럽게 포함하고, 본문 전체에서 5~9회 내외로 자연스럽게 분포시키세요 (과다 반복 금지).\n"
            "5. 첨부된 사진이 있다면 각 사진의 시각적 특징을 묘사하며 본문 중간에 '📷 [사진 N 배치 권장: 설명]' 형태로 사진 들어갈 위치를 지정해 주세요.\n"
            "6. 응답 맨 첫 줄에 '추천제목1: ...', 둘째 줄에 '추천제목2: ...', 셋째 줄에 '추천제목3: ...'을 적고 빈 줄 뒤에 본문을 작성한 뒤, 마지막 줄에 '추천태그: #태그1 #태그2 ...'를 작성하세요."
        )

        prompt_text = (
            f"[타겟 키워드]: {target_keyword}\n"
            f"[보조 키워드]: {', '.join(sub_keywords) if sub_keywords else '없음'}\n"
            f"[포스팅 주제 요약]: {topic_summary}\n"
            f"[핵심 반영 정보/메모]:\n{key_points}\n"
            f"[협찬/내돈내산 표기]: {sponsorship_type}\n"
            f"[참고 문체 샘플]:\n{style_profile.get('sample_excerpt', '')}\n"
        )

        content_items: List[Dict[str, Any]] = [{"type": "text", "text": prompt_text}]
        for idx, img in enumerate(image_list[:6]):
            b64_data = img.get("data", "")
            if "," in b64_data:
                b64_data = b64_data.split(",", 1)[1]
            mime_type = img.get("mime_type") or "image/jpeg"
            if b64_data:
                content_items.append({
                    "type": "image",
                    "data": b64_data,
                    "mime_type": mime_type,
                })
                if img.get("note"):
                    content_items.append({
                        "type": "text",
                        "text": f"(사진 {idx + 1} 메모: {img['note']})",
                    })

        try:
            client = genai.Client(api_key=api_key)
            if hasattr(client, "interactions"):
                interaction = client.interactions.create(
                    model="gemini-3.8-flash",
                    system_instruction=system_instruction,
                    input=content_items,
                )
                raw_output = interaction.output_text or ""
            else:
                # REST Interactions API 직접 호출 폴백
                async with httpx.AsyncClient(timeout=45.0) as http_client:
                    resp = await http_client.post(
                        "https://generativelanguage.googleapis.com/v1beta/interactions",
                        headers={
                            "x-goog-api-key": api_key,
                            "Content-Type": "application/json",
                            "Api-Revision": "2026-05-20",
                        },
                        json={
                            "model": "gemini-3.8-flash",
                            "system_instruction": system_instruction,
                            "input": content_items,
                        },
                    )
                    resp.raise_for_status()
                    r_json = resp.json()
                    raw_output = ""
                    for step in r_json.get("steps", []):
                        if step.get("type") == "model_output":
                            for part in step.get("content", []):
                                if part.get("type") == "text":
                                    raw_output += part.get("text", "")

            if raw_output.strip():
                titles = []
                tags = []
                body_lines = []
                for line in raw_output.strip().split("\n"):
                    s_line = line.strip()
                    if s_line.startswith("추천제목"):
                        t_val = s_line.split(":", 1)[-1].strip()
                        if t_val:
                            titles.append(t_val)
                    elif s_line.startswith("추천태그") or s_line.startswith("해시태그"):
                        raw_tags = s_line.split(":", 1)[-1].strip()
                        tags = [t.lstrip("#").strip() for t in raw_tags.split() if t.strip()]
                    else:
                        body_lines.append(line)

                if not titles:
                    titles = [f"{target_keyword} {topic_summary} 솔직 후기 및 핵심 정리"]

                generated = {
                    "engine": f"Gemini 3.8 Flash 멀티모달 (이미지 {len(image_list)}장 + 내 말투 반영)",
                    "suggested_titles": titles[:3],
                    "title": titles[0],
                    "body": "\n".join(body_lines).strip(),
                    "hashtags": tags[:10] if tags else [target_keyword.replace(" ", "")],
                }
        except Exception:
            generated = None

    if generated is None:
        generated = _build_structured_template_draft(
            target_keyword=target_keyword,
            sub_keywords=sub_keywords,
            topic_summary=topic_summary,
            key_points=key_points,
            style_profile=style_profile,
            image_notes=image_notes,
            sponsorship_type=sponsorship_type,
        )

    # 생성된 초안에 대해 1단계 형태소 분석기 & 금칙어 검사기 즉시 실행 (발행 전 검수 프로세스)
    morphemes = analyze_text_morphemes(generated["title"], generated["body"])
    forbidden = analyze_forbidden_words(generated["title"] + "\n" + generated["body"])

    return {
        "style_profile": style_profile,
        "draft": generated,
        "verification": {
            "morphemes": morphemes,
            "forbidden": forbidden,
            "image_count": max(len(image_list), 3),
        },
    }
