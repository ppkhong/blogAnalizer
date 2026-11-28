"""
단일 주제 네이버 블로그 자동 포스팅 러너 (v2 - Cowork 에이전트 2026-04-19)

== 운영 룰 (CLAUDE.md v2) ==
  1. 썸네일: 01.썸네일/ 폴더의 가장 최근 이미지 자동 선택
  2. Unsplash: 본문 섹션에 맞춰 5~6장 문맥 배치 (섹션당 1~2장)
  3. 카테고리: 무조건 "IT Tech" (LLM이 다른 값 반환해도 오버라이드)
  4. 태그: 주제 키워드 중 월간 검색량 상위 3개만 사용
         (검색광고 API 사용 가능 시 실측, 실패 시 JSON의 태그 앞 3개)
  5. 마지막 단계: 오른쪽 상단 "임시저장" 버튼 클릭으로 종료

== 사용법 ==
  cd "<이 프로젝트 폴더>"
  .venv/bin/python post_single.py --content "02.원고/260419_구글지도리뷰작성방법.json"

== 옵션 ==
  --content PATH    : GeneratedContent JSON 파일 경로 (필수)
  --thumbnail PATH  : 썸네일 수동 지정 (미지정 시 01.썸네일/ 최신 파일 자동)
  --blog-id ID      : 블로그 ID (기본: .env의 BLOG_ID)
  --dry-run         : 브라우저 자동화 스킵
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

# 프로젝트 루트 import path
sys.path.insert(0, str(Path(__file__).parent))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).parent
THUMBNAIL_DIR = PROJECT_ROOT / "01.썸네일"
ALLOWED_THUMB_EXTS = (".png", ".jpg", ".jpeg", ".webp")

# ── 룰 상수 ──────────────────────────────────────────────────────────
FIXED_CATEGORY = "IT Tech"
MAX_TAGS = 3
TARGET_MIN_IMAGES = 5
TARGET_MAX_IMAGES = 6


# ── 썸네일 자동 감지 ─────────────────────────────────────────────────

def auto_pick_thumbnail() -> Path:
    """01.썸네일/ 폴더에서 가장 최근 mtime의 이미지 파일 선택."""
    if not THUMBNAIL_DIR.exists():
        raise FileNotFoundError(f"썸네일 폴더 없음: {THUMBNAIL_DIR}")
    candidates = [
        p for p in THUMBNAIL_DIR.iterdir()
        if p.is_file() and p.suffix.lower() in ALLOWED_THUMB_EXTS
    ]
    if not candidates:
        raise FileNotFoundError(
            f"{THUMBNAIL_DIR} 에 이미지 파일이 없습니다. "
            f"지원 확장자: {ALLOWED_THUMB_EXTS}"
        )
    latest = max(candidates, key=lambda p: p.stat().st_mtime)
    logger.info(f"썸네일 자동 선택: {latest.name}")
    return latest


# ── 콘텐츠 로드 ─────────────────────────────────────────────────────

def load_content(json_path: Path):
    """JSON → GeneratedContent. image_queries 배열 지원 (섹션당 여러 장)."""
    from core.llm_generator import GeneratedContent, ContentSectionData

    raw = json.loads(json_path.read_text(encoding="utf-8"))

    sections = []
    section_queries: list[tuple[int, str]] = []  # (section_index, query)
    for idx, s in enumerate(raw["sections"]):
        sections.append(ContentSectionData(
            section_type=s["section_type"],
            heading=s["heading"],
            body=s["body"],
            image_query=s.get("image_query", ""),
        ))
        # image_queries(list)가 있으면 그대로, 없으면 image_query(str)를 1개짜리로
        qs = s.get("image_queries") or (
            [s["image_query"]] if s.get("image_query") else []
        )
        for q in qs:
            if q:
                section_queries.append((idx, q))

    # 전체 본문 (하위호환용)
    body_parts = []
    for s in sections:
        if s.body.lstrip().startswith("## "):
            body_parts.append(s.body.strip())
        else:
            body_parts.append(f"## {s.heading}\n\n{s.body.strip()}")
    full_body = "\n\n".join(body_parts)

    content = GeneratedContent(
        title=raw["title"],
        body=full_body,
        tags=raw.get("tags", []),
        sections=sections,
        meta_description=raw.get("meta_description", ""),
        category=FIXED_CATEGORY,  # 룰 3: 무조건 IT Tech
    )
    return content, section_queries


# ── Unsplash 이미지 수집 (섹션별 매핑) ──────────────────────────────

def fetch_images_by_section(section_queries, env_config) -> dict[int, list[str]]:
    """
    섹션 인덱스 → 해당 섹션에 삽입할 이미지 경로 리스트.
    Unsplash API로 각 query를 개별 검색 + 다운로드.
    """
    if not env_config.unsplash_access_key:
        logger.warning("UNSPLASH_ACCESS_KEY 미설정 — 이미지 수집 스킵")
        return {}

    from core.unsplash_client import UnsplashClient
    client = UnsplashClient(access_key=env_config.unsplash_access_key)

    result: dict[int, list[str]] = {}
    for idx, query in section_queries:
        try:
            results = client.search(query, per_page=1)
            if not results:
                logger.warning(f"Unsplash no result: '{query}'")
                continue
            img = results[0]
            path = client.download(img, filename=f"sec{idx}_{img.image_id}.jpg")
            result.setdefault(idx, []).append(path)
            logger.info(f"  [섹션 {idx}] {query[:40]} → {Path(path).name}")
        except Exception as exc:
            logger.error(f"Unsplash error ('{query}'): {exc}")

    return result


# ── 월간 검색량 기준 TOP3 태그 선택 ─────────────────────────────────

def select_top_tags(tags: list[str], env_config, max_n: int = MAX_TAGS) -> list[str]:
    """
    네이버 검색광고 API로 각 태그의 월간 검색량 조회 → 상위 max_n개 선택.
    API 호출 실패 시 원본 태그의 앞 max_n개 반환 (fallback).
    """
    if len(tags) <= max_n:
        return tags[:max_n]

    # 검색광고 API 자격증명 확인
    needed = ["naver_searchad_api_key", "naver_searchad_secret_key",
              "naver_searchad_customer_id"]
    if not all(getattr(env_config, k, None) for k in needed):
        logger.info(f"검색광고 API 미설정 — JSON 태그 앞 {max_n}개 사용")
        return tags[:max_n]

    try:
        from core.keyword_researcher import NaverKeywordResearcher
        researcher = NaverKeywordResearcher(
            client_id=getattr(env_config, "naver_client_id", "") or "",
            client_secret=getattr(env_config, "naver_client_secret", "") or "",
            searchad_api_key=env_config.naver_searchad_api_key,
            searchad_secret_key=env_config.naver_searchad_secret_key,
            searchad_customer_id=env_config.naver_searchad_customer_id,
        )
        volumes: dict[str, int] = {}
        for t in tags:
            try:
                # keywordstool 결과에서 태그(공백 제거형)와 정확히 일치하는 항목의 월간 검색량 사용
                results = researcher._get_search_volume(t)
                target = t.replace(" ", "")
                match = next((r for r in results if r.keyword == target), None)
                volumes[t] = (match.search_volume_pc + match.search_volume_mobile) if match else 0
            except Exception as e:
                logger.debug(f"검색량 조회 실패 ({t}): {e}")
                volumes[t] = 0
        if any(v > 0 for v in volumes.values()):
            sorted_tags = sorted(tags, key=lambda t: volumes.get(t, 0), reverse=True)
            top = sorted_tags[:max_n]
            logger.info(f"태그 TOP{max_n} (검색량 순): "
                        + ", ".join(f"{t}({volumes.get(t, 0):,})" for t in top))
            return top
        logger.info(f"태그 검색량이 전부 0 — JSON 앞 {max_n}개 사용")
    except Exception as exc:
        logger.warning(f"검색광고 API 호출 실패 ({exc}) — JSON 앞 {max_n}개 사용")

    return tags[:max_n]


# ── 커스텀 포스팅 흐름 (5~6장 문맥 배치) ─────────────────────────────

def custom_write(orchestrator, post, sections, images_by_section, thumbnail_path):
    """
    기존 orchestrator.editor 를 직접 조종해 섹션당 1~2장 문맥 배치.
    (기존 _write_interleaved 는 섹션당 1장만 지원하므로 대체 흐름)
    """
    editor = orchestrator.editor
    total_imgs = sum(len(v) for v in images_by_section.values())
    print(f"  [커스텀 흐름] 썸네일 1장 + Unsplash {total_imgs}장 삽입 예정")

    # 1) 제목
    editor.input_title(post.title)

    # 2) 썸네일 (무조건 첫 이미지)
    editor.upload_images([str(thumbnail_path)])

    # 3) 섹션별 본문 + 이미지 삽입
    for idx, sec in enumerate(sections):
        # 본문 입력 (첫 섹션은 input_body, 나머지는 chunk)
        heading_line = f"## {sec.heading}" if not sec.body.lstrip().startswith("## ") else ""
        body_text = (heading_line + "\n\n" + sec.body.strip()) if heading_line else sec.body.strip()

        if idx == 0:
            editor.input_body(body_text)
        else:
            editor.input_body_chunk(body_text)

        # 섹션 끝에 이미지 삽입 (마지막 섹션 포함 — CTA 시각화)
        for img_path in images_by_section.get(idx, []):
            editor.upload_images([img_path])


# ── 메인 ─────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="단일 주제 네이버 블로그 자동 포스팅 (v2)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("--content", required=True,
                        help="GeneratedContent JSON 경로")
    parser.add_argument("--thumbnail", default=None,
                        help="썸네일 수동 지정 (미지정 시 01.썸네일/ 최신 자동)")
    parser.add_argument("--blog-id", default=None,
                        help="네이버 블로그 ID (미지정 시 .env의 BLOG_ID)")
    parser.add_argument("--dry-run", action="store_true",
                        help="브라우저 자동화 생략")
    args = parser.parse_args()

    # ── 경로 해석 ─────────────────────────────────────────────
    content_path = Path(args.content)
    if not content_path.is_absolute():
        content_path = PROJECT_ROOT / content_path
    if not content_path.exists():
        print(f"❌ 콘텐츠 JSON 파일 없음: {content_path}")
        sys.exit(1)

    if args.thumbnail:
        thumb_path = Path(args.thumbnail)
        if not thumb_path.is_absolute():
            thumb_path = PROJECT_ROOT / thumb_path
    else:
        thumb_path = auto_pick_thumbnail()

    if not thumb_path.exists():
        print(f"❌ 썸네일 파일 없음: {thumb_path}")
        sys.exit(1)

    # ── env 로드 ─────────────────────────────────────────────
    from utils.env_loader import EnvConfig
    env_config = EnvConfig()
    blog_id = args.blog_id or getattr(env_config, "blog_id", None)
    if not blog_id:
        print("❌ blog_id 가 없습니다. --blog-id 또는 .env의 BLOG_ID 확인")
        sys.exit(1)

    print(f"\n{'=' * 60}")
    print(f"단일 주제 포스팅 (v2)")
    print(f"  콘텐츠 : {content_path.name}")
    print(f"  썸네일 : {thumb_path.name}")
    print(f"  블로그 : {blog_id}")
    print(f"  룰     : 카테고리=IT Tech / 태그=TOP3 / 이미지=5~6장 / 임시저장")
    print(f"{'=' * 60}\n")

    # ── 1) 콘텐츠 + 섹션별 쿼리 ─────────────────────────────
    content, section_queries = load_content(content_path)
    print(f"[1/5] 제목: {content.title}")
    print(f"      섹션 {len(content.sections)}개, 이미지 쿼리 {len(section_queries)}개")

    if len(section_queries) < TARGET_MIN_IMAGES:
        print(f"  ⚠️  이미지 쿼리가 {len(section_queries)}개뿐입니다. "
              f"JSON의 image_queries 로 섹션당 1~2장씩 지정해주세요.")
    elif len(section_queries) > TARGET_MAX_IMAGES:
        print(f"  ⚠️  이미지 쿼리가 {len(section_queries)}개 — {TARGET_MAX_IMAGES}장 이내로 줄이는 걸 추천.")

    # ── 2) Unsplash 이미지 수집 ─────────────────────────────
    print(f"\n[2/5] Unsplash 이미지 수집 중...")
    images_by_section = fetch_images_by_section(section_queries, env_config)
    total_imgs = sum(len(v) for v in images_by_section.values())
    print(f"      → 총 {total_imgs}장 준비 완료 (목표 {TARGET_MIN_IMAGES}~{TARGET_MAX_IMAGES}장)")

    # ── 3) 태그 TOP3 ────────────────────────────────────────
    print(f"\n[3/5] 태그 TOP{MAX_TAGS} 선정 중...")
    top_tags = select_top_tags(content.tags, env_config, MAX_TAGS)
    print(f"      → 최종 태그: {top_tags}")

    if args.dry_run:
        print("\n[DRY-RUN] 이미지 다운로드까지 완료. 브라우저 자동화 스킵.\n")
        return

    # ── 4) 블로그 포스팅 ─────────────────────────────────────
    from core.content_parser import generated_to_blog_post
    from automation.orchestrator import PostingOrchestrator
    from models.blog_post import BlogPost

    blog_post = generated_to_blog_post(
        content=content,
        image_paths=[],            # 커스텀 흐름에서 직접 업로드
        blog_id=blog_id,
        section_image_map={},      # 커스텀 흐름 사용하므로 비움
    )
    blog_post.tags = top_tags
    blog_post.category = FIXED_CATEGORY
    blog_post.thumbnail_path = str(thumb_path)

    def posting_progress(step: str, pct: int):
        print(f"      [{pct:3d}%] {step}")

    account = {
        "id": env_config.naver_id,
        "pw": env_config.naver_pw,
        "blog_id": blog_id,
    }

    orchestrator = PostingOrchestrator(
        env_config=env_config,
        progress_callback=posting_progress,
    )

    try:
        print(f"\n[4/5] 로그인 + 에디터 진입 중...")
        if not orchestrator.open_and_login(blog_post, account=account):
            print("\n❌ 로그인 실패. .env의 NAVER_ID/NAVER_PW 확인 필요.\n")
            sys.exit(1)

        print(f"\n[5/5] 본문 + 이미지 {total_imgs}장 문맥 삽입 중...")
        custom_write(orchestrator, blog_post, content.sections,
                     images_by_section, thumb_path)

        # 카테고리 + 태그 (태그는 top_tags 로 이미 세팅됨)
        orchestrator.set_post_meta(blog_post)

        # 임시저장 (editor.save() = 임시저장 버튼 클릭, 발행 X)
        success = orchestrator.save_post(post=blog_post)

        print(f"\n{'=' * 60}")
        if success:
            print(f"✅ 임시저장 완료!")
            print(f"   → https://blog.naver.com/{blog_id} 접속 → '내가 작성한 글'")
            print(f"     에서 최종 점검 후 발행 버튼을 눌러주세요.")
        else:
            print(f"❌ 임시저장 실패. 로그를 확인해주세요.")
        print(f"{'=' * 60}\n")

    except Exception as exc:
        logger.exception(f"포스팅 오류: {exc}")
        sys.exit(1)
    finally:
        orchestrator.cleanup()


if __name__ == "__main__":
    main()
