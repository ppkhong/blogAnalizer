from __future__ import annotations
import re
import logging

from models.blog_post import BlogPost, Visibility
from core.llm_generator import GeneratedContent

logger = logging.getLogger(__name__)


def generated_to_blog_post(
    content: GeneratedContent,
    image_paths: list[str] = None,
    category: str = "",
    visibility: Visibility = Visibility.PUBLIC,
    blog_id: str = "",
    section_image_map: dict = None,
) -> BlogPost:
    """GeneratedContent -> BlogPost 변환 (태그 정규화, 본문 정리)."""
    # LLM이 선택한 카테고리를 우선 사용 (호출자가 명시적으로 넘기면 그것 우선)
    resolved_category = category if category else content.category

    clean_title = content.title.strip().strip('"').strip("'")

    clean_body = content.body.strip()
    clean_body = re.sub(r"\n{3,}", "\n\n", clean_body)

    clean_tags = []
    seen = set()
    for tag in content.tags:
        t = tag.strip().lstrip("#").strip()
        if t and t.lower() not in seen:
            clean_tags.append(t)
            seen.add(t.lower())

    return BlogPost(
        title=clean_title,
        body=clean_body,
        tags=clean_tags,
        image_paths=image_paths or [],
        category=resolved_category,
        visibility=visibility,
        blog_id=blog_id,
        section_image_map=section_image_map or {},
    )
