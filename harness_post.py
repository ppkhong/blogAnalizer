"""하네스 post 입력(input_postNN.json) → 네이버 블로그 임시저장 실행 (브릿지 v1, 2026-10-19)

== 하네스 룰 (post_single v2 룰 대체) ==
  1. 썸네일: image_files[0] (00_메인 인포그래픽) — 제목 바로 아래
  2. 본문: 문단 단위 입력, 각 소제목 앞에 해당 이미지 업로드(이미지가 소제목 바로 위)
  3. 카테고리: 입력 JSON의 category 그대로
  4. 태그: 입력 JSON의 전체 태그(10개)
  5. 마지막: 임시저장 버튼 클릭으로 종료 — 발행 버튼은 절대 누르지 않음(temp_save_only)

== 사용법 ==
  cd "/Users/pkh/workspace/blogHarness"
  .venv/bin/python harness_post.py --input input_post07.json [--dry-run]

  이미지는 로컬(_workspace/postNN/04_publish/0*.png) 우선, 없으면 원격 URL 다운로드.
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).parent


def download_images(urls: list[str], images_dir: str) -> list[str]:
    """원격 이미지 URL → 로컬 파일(images_dir/NN.png). 기존 파일 있으면 재사용."""
    from urllib.request import Request, urlopen

    d = Path(images_dir)
    if not d.is_absolute():
        d = PROJECT_ROOT / d
    d.mkdir(parents=True, exist_ok=True)
    paths = []
    for i, url in enumerate(urls):
        dest = d / f"{i:02d}.png"
        if dest.exists() and dest.stat().st_size > 1000:
            logger.info(f"이미지 재사용: {dest.name}")
        else:
            req = Request(url, headers={"User-Agent": "Mozilla/5.0"})
            data = urlopen(req, timeout=60).read()
            dest.write_bytes(data)
            logger.info(f"이미지 다운로드: {dest.name} ({len(data) // 1024} KB)")
        paths.append(str(dest))
    return paths


def build_blocks(paras: list[str], subtitles: list[str], img_paths: list[str], sections: list[list[str]] | None = None):
    """(kind, value) 블록 리스트 — kind: 'body' | 'img'.
    순서: 본문1(도입) → 이미지1 → '## 소제목1'+문단들 → 이미지2 → ... (이미지가 소제목 바로 위)
    sections(소제목별 문단 그룹 리스트)가 있으면 그 구조를 우선 사용한다."""
    blocks: list[tuple[str, str]] = [("body", paras[0])]
    if sections:
        for i, group in enumerate(sections):
            if i + 1 < len(img_paths):
                blocks.append(("img", img_paths[i + 1]))
            sub = subtitles[i] if i < len(subtitles) else ""
            text = "\n\n".join(group)
            blocks.append(("body", f"## {sub}\n\n{text}" if sub else text))
        consumed = 1 + sum(len(g) for g in sections)
    else:
        for i, sub in enumerate(subtitles):
            if i + 1 < len(img_paths):
                blocks.append(("img", img_paths[i + 1]))
            if i + 1 < len(paras):
                blocks.append(("body", f"## {sub}\n\n{paras[i + 1]}"))
            else:
                blocks.append(("body", f"## {sub}"))
        consumed = 1 + len(subtitles)
    for extra in paras[consumed:]:
        blocks.append(("body", extra))
    return blocks


def main():
    ap = argparse.ArgumentParser(description="하네스 입력 → 네이버 블로그 임시저장 (브릿지)")
    ap.add_argument("--input", required=True, help="input_postNN.json 경로")
    ap.add_argument("--blog-id", default=None, help="블로그 ID (미지정 시 JSON/.env)")
    ap.add_argument("--dry-run", action="store_true", help="이미지 다운로드까지만")
    args = ap.parse_args()

    inp = Path(args.input)
    if not inp.is_absolute():
        inp = PROJECT_ROOT / inp
    if not inp.exists():
        print(f"❌ 입력 JSON 없음: {inp}")
        sys.exit(1)
    raw = json.loads(inp.read_text(encoding="utf-8"))

    from utils.env_loader import EnvConfig
    env_config = EnvConfig()
    blog_id = args.blog_id or raw.get("blog_id") or getattr(env_config, "blog_id", None)
    if not blog_id:
        print("❌ blog_id 없음 — --blog-id 또는 .env BLOG_ID 확인")
        sys.exit(1)

    title = raw["title"].strip()
    paras = [p.strip() for p in raw["body"].split("\n\n") if p.strip()]
    subtitles = [s.strip() for s in raw.get("subtitles", []) if s.strip()]
    tags = raw.get("tags", [])
    category = raw.get("category", "")

    print(f"\n{'=' * 60}")
    print("하네스 → 네이버 블로그 임시저장 (브릿지 v1)")
    print(f"  제목     : {title[:40]}")
    print(f"  문단     : {len(paras)}개 | 소제목: {len(subtitles)}개")
    print(f"  카테고리 : {category} | 태그: {len(tags)}개")
    print(f"  블로그   : {blog_id}")
    print(f"{'=' * 60}\n")

    print("[1/4] 이미지 준비 중...")
    local_dir = PROJECT_ROOT / "_workspace" / inp.stem.replace("input_", "") / "04_publish"
    locals_ = sorted(local_dir.glob("0*.png")) if local_dir.exists() else []
    if len(locals_) >= len(raw["image_files"]):
        img_paths = [str(x) for x in locals_[: len(raw["image_files"])]]
        print(f"      로컬 이미지 사용: {local_dir} ({len(img_paths)}장)")
    else:
        img_paths = download_images(raw["image_files"], raw.get("images_dir") or "images")
    print(f"      → {len(img_paths)}장 준비 완료 (첫 장 = 썸네일)")

    if args.dry_run:
        print("\n[DRY-RUN] 이미지 다운로드까지 완료. 브라우저 자동화 스킵.\n")
        return

    from models.blog_post import BlogPost
    from automation.orchestrator import PostingOrchestrator

    blog_post = BlogPost(
        title=title,
        body=raw["body"].strip(),
        tags=tags,
        category=category,
        blog_id=blog_id,
        thumbnail_path=img_paths[0],
    )

    blocks = build_blocks(paras, subtitles, img_paths, raw.get("sections"))
    imgs_to_insert = sum(1 for k, _ in blocks if k == "img")
    print(f"      삽입 구성: 썸네일 1장 + 본문 이미지 {imgs_to_insert}장 (소제목 바로 위)\n")

    account = {
        "id": env_config.naver_id,
        "pw": env_config.naver_pw,
        "blog_id": blog_id,
    }
    orchestrator = PostingOrchestrator(
        env_config=env_config,
        progress_callback=lambda step, pct: print(f"      [{pct:3d}%] {step}"),
    )

    try:
        print("[2/4] 로그인 + 에디터 진입 중...")
        if not orchestrator.open_and_login(blog_post, account=account):
            print("\n❌ 로그인 실패 — .env NAVER_ID/NAVER_PW 또는 2단계 인증 확인.\n")
            sys.exit(1)

        print(f"[3/4] 본문 + 이미지 문맥 삽입 중... (블록 {len(blocks)}개)")
        editor = orchestrator.editor
        first_body = True
        for kind, value in blocks:
            if kind == "img":
                editor.upload_images([value])
            else:
                if first_body:
                    editor.input_body(value)
                    first_body = False
                else:
                    editor.input_body_chunk(value)

        print("[4/4] 카테고리·태그 설정 + 임시저장 중...")
        blog_post.image_paths = [img_paths[0]]
        orchestrator.set_post_meta(blog_post)
        success = orchestrator.save_post(post=blog_post)

        print(f"\n{'=' * 60}")
        if success:
            print("✅ 임시저장 완료!")
            print(f"   → https://blog.naver.com/{blog_id} 접속 → 임시저장 글 확인")
            print("   → 최종 점검 후 발행 버튼은 직접 눌러주세요.")
        else:
            print("❌ 임시저장 실패 — publish_run.log 확인.")
        print(f"{'=' * 60}\n")
        return 0 if success else 1

    except Exception as exc:
        logger.exception(f"포스팅 오류: {exc}")
        return 1
    finally:
        orchestrator.cleanup()


if __name__ == "__main__":
    sys.exit(main() or 0)
