from __future__ import annotations
import json
import logging
import random
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

from models.blog_post import BlogPost
from automation.browser import create_driver, close_driver
from automation.login import NaverLogin
from automation.editor import SmartEditorOne
from utils.env_loader import EnvConfig
from utils.clipboard import clipboard_clear

logger = logging.getLogger(__name__)


class PostingOrchestrator:
    """
    블로그 포스팅 워크플로우를 단계별로 실행.
    각 단계를 독립적으로 호출 가능 → 실패한 단계만 재시도.
    """

    def __init__(self, env_config: EnvConfig, progress_callback=None,
                 human_pacing: bool | None = None,
                 min_session_seconds: int | None = None):
        self.env = env_config
        self.driver = None
        self.editor: SmartEditorOne | None = None
        self._progress = progress_callback or (lambda s, p: None)
        self._cancelled = False
        self._images_uploaded = False  # write_content 인터리브에서 처리했는지 추적

        # 체류시간(휴먼 페이싱) — None이면 settings 기본값 사용
        from config.settings import HUMAN_PACING_ENABLED, MIN_SESSION_SECONDS
        self.human_pacing = HUMAN_PACING_ENABLED if human_pacing is None else human_pacing
        self.min_session_seconds = (
            MIN_SESSION_SECONDS if min_session_seconds is None else min_session_seconds
        )
        self._session_start: float | None = None

    def cancel(self):
        self._cancelled = True

    def _report(self, step: str, percent: int):
        self._progress(step, percent)
        logger.info(f"[{percent}%] {step}")

    # ── Phase 1: 브라우저 + 로그인 + 에디터 ──────────────────

    def open_and_login(self, post: BlogPost, account: dict = None) -> bool:
        """브라우저 열기 → 로그인 → 에디터 진입.

        Args:
            post: 발행할 블로그 포스트 객체
            account: 다중 계정 사용 시 {"id": ..., "pw": ..., "blog_id": ...} 전달.
                     None이면 env_config의 기본 계정 사용.
        """
        errors = post.validate()
        if errors:
            self._report(f"검증 실패: {'; '.join(errors)}", 0)
            return False

        self._report("브라우저 시작 중...", 5)
        self.driver = create_driver()

        if self._cancelled:
            return False

        # account 파라미터가 있으면 동적 계정 사용, 없으면 env 기본값
        naver_id = account["id"] if account else self.env.naver_id
        naver_pw = account["pw"] if account else self.env.naver_pw
        blog_id = post.blog_id or (account["blog_id"] if account else self.env.blog_id)

        self._report("네이버 로그인 중...", 10)
        login_handler = NaverLogin(self.driver)
        if not login_handler.login(naver_id, naver_pw, blog_id=blog_id):
            self._report("로그인 실패!", 10)
            return False
        self._report("로그인 성공", 25)

        if self._cancelled:
            return False

        self._report("에디터 열고 있어요...", 30)
        self.editor = SmartEditorOne(self.driver)
        self.editor.navigate_to_editor(blog_id)

        # 모바일 화면 모드로 전환 (모바일 최적화 가독성 확인용)
        self.editor.switch_to_mobile_view()

        # 글 작성 체류시간 측정 시작 (저품질 회피 — 사람 수준 체류시간 보강용)
        self._session_start = time.monotonic()

        self._report("에디터 준비 완료!", 35)
        return True

    # ── Phase 2: 글 작성 (제목 + 썸네일 + 본문 + 인터리브 이미지) ──

    def write_content(self, post: BlogPost) -> bool:
        """제목 + 썸네일 이미지 먼저 + 섹션별 본문+이미지 인터리브."""
        if not self.editor:
            self._report("에디터가 준비되지 않았습니다", 0)
            return False

        if self._cancelled:
            return False

        self._report("제목 입력 중...", 40)
        self.editor.input_title(post.title)

        if post.section_image_map:
            self._write_interleaved(post)
            self._images_uploaded = True
        else:
            self._report("본문 입력 중...", 50)
            self.editor.input_body(post.body)
            self._images_uploaded = False

        # 글 맨 끝에 카카오 채널 CTA(안내 이미지 + 문구) 삽입
        self.append_kakao_cta()

        self._report("글+이미지 작성 완료", 65)
        return True

    def append_kakao_cta(self) -> bool:
        """글 맨 끝에 카카오 채널 CTA를 삽입한다.

        순서: [카카오 채널 안내 이미지] → [CTA 문구]. (문구의 '위 카카오 채널'이 이미지를 가리킴)
        이미지 파일이 없으면 문구만 삽입한다. 실패해도 저장은 진행(비치명적)하되,
        '조용히' 삼키지 않고 loud 로깅 + 진행상황으로 결과를 사용자에게 알린다.

        Returns:
            True  — 이미지(or 문구) 중 하나라도 삽입 성공
            False — CTA가 비활성이거나 에디터 미준비/전부 실패
        """
        from pathlib import Path
        from config.settings import (
            KAKAO_CTA_ENABLED, KAKAO_CTA_IMAGE, KAKAO_CTA_TEXT, KAKAO_CTA_LINK,
            KAKAO_CTA_IMAGE_LINK_ATTEMPT,
        )

        if not KAKAO_CTA_ENABLED:
            logger.info("카카오 CTA 비활성(KAKAO_CTA_ENABLED=False) — 건너뜀")
            return False
        if not self.editor:
            logger.error("카카오 CTA: 에디터가 준비되지 않아 삽입 불가")
            return False

        image_ok = False
        text_ok = False
        try:
            img = Path(KAKAO_CTA_IMAGE).resolve()
            if img.exists():
                self._report("카카오 채널 안내 이미지 삽입 중...", 84)
                image_ok = self.editor.upload_images([str(img)])
                if not image_ok:
                    logger.error(f"카카오 CTA 이미지 업로드 실패: {img}")
                # 이미지 자체 하이퍼링크는 기본 비활성 — 링크 레이어가 이후 타이핑을 깨뜨림.
                # 클릭 경로는 아래 '링크카드'가 보장한다. (KAKAO_CTA_IMAGE_LINK_ATTEMPT로 재활성 가능)
                if image_ok and KAKAO_CTA_LINK and KAKAO_CTA_IMAGE_LINK_ATTEMPT:
                    if not self.editor.link_last_image(KAKAO_CTA_LINK):
                        logger.warning("카카오 CTA 이미지 링크 실패 — 이미지는 삽입됨(링크카드가 대신함)")
            else:
                # 이미지가 없으면 그냥 넘기지 말고 명확히 알린다 (assets/kakao_cta.png 확인 필요)
                logger.error(f"카카오 CTA 이미지 파일 없음 — 문구만 삽입됩니다: {img}")
                self._report("카카오 CTA 이미지 파일이 없어 문구만 넣어요(assets/kakao_cta.png 확인)", 84)
        except Exception:
            logger.exception("카카오 CTA 이미지 삽입 중 예외(문구 삽입은 계속 시도)")

        try:
            self._report("카카오 채널 문의 안내 문구 추가 중...", 85)
            self.editor.input_body_chunk(KAKAO_CTA_TEXT)
            text_ok = True
        except Exception:
            logger.exception("카카오 CTA 문구 삽입 실패")

        # 링크 보장: 이미지 하이퍼링크는 UI 의존이라 실패할 수 있다 → 문구 아래에 채널 URL을
        # 텍스트로 한 줄 타이핑 (네이버가 자동으로 클릭 가능한 링크로 변환). 어떤 경우에도
        # 독자가 채널로 이동할 수 있는 경로가 반드시 남는다.
        if KAKAO_CTA_LINK:
            try:
                self._report("카카오 채널 링크(클릭용) 추가 중...", 85)
                self.editor.input_body_chunk(KAKAO_CTA_LINK)
                from selenium.webdriver.common.action_chains import ActionChains
                from selenium.webdriver.common.keys import Keys
                ActionChains(self.editor.driver).send_keys(Keys.ENTER).perform()  # 링크 변환 트리거
                text_ok = True
            except Exception:
                logger.exception("카카오 CTA 링크 라인 삽입 실패")

        if image_ok or text_ok:
            logger.info(f"카카오 CTA 삽입 완료 (이미지={image_ok}, 문구={text_ok})")
            return True
        self._report("카카오 CTA 삽입에 실패했어요 — 로그를 확인해주세요", 85)
        return False

    # ── Phase 2-5: 카테고리 + 태그 설정 ─────────────────────

    def set_post_meta(self, post: BlogPost) -> bool:
        """카테고리 선택 + 태그 입력. 실패해도 True 반환 (선택적 단계).

        네이버 SmartEditor에서 카테고리·태그는 모두 '발행' 설정 패널 안에 있으므로
        패널을 먼저 연 뒤 둘을 설정한다. (저장은 save()가 처리하며, 패널이 임시저장을
        가리면 ESC로 닫고 재시도한다)
        """
        if not self.editor:
            return True

        if self._cancelled:
            return False

        if not (post.category or post.tags):
            return True

        # 발행 설정 패널 열기 (카테고리/태그 입력 UI가 여기 있음)
        self._report("발행 설정 패널 여는 중...", 86)
        self.editor.open_settings_panel()

        if post.category:
            self._report(f"카테고리 설정 중: {post.category}", 87)
            self.editor.set_category(post.category)

        if post.tags:
            self._report(f"태그 설정 중: {', '.join(post.tags[:3])}", 88)
            self.editor.set_tags(post.tags)

        return True

    # ── Phase 3: 이미지 삽입 (인터리브가 아닐 때만) ──────────

    def insert_images(self, post: BlogPost) -> bool:
        """이미지 업로드. write_content에서 이미 인터리브 처리했으면 스킵."""
        if not self.editor:
            return True  # 이미지 없어도 저장은 가능

        if self._cancelled:
            return False

        # 인터리브에서 이미 처리했으면 스킵
        if getattr(self, "_images_uploaded", False):
            self._report("이미지는 이미 인터리브 삽입됨 — 스킵", 80)
            return True

        if post.image_paths:
            self._report(f"이미지 {len(post.image_paths)}개 업로드 중...", 65)
            img_ok = self.editor.upload_images(post.image_paths)
            if not img_ok:
                self._report("이미지 업로드 실패 — 본문만 저장합니다", 75)
        else:
            self._report("삽입할 이미지 없음", 75)

        self._report("이미지 삽입 단계 완료", 80)
        return True

    # ── Phase 4: 저장 ────────────────────────────────────────

    def save_post(self, post: BlogPost | None = None) -> bool:
        """저장/발행 버튼 클릭. post를 넘기면 eval 자동 기록."""
        if not self.editor:
            self._report("에디터가 준비되지 않았습니다", 0)
            return False

        if self._cancelled:
            return False

        # 사람처럼 충분히 머문 뒤 저장 (체류시간 보강 → 네이버 저품질 회피)
        if self.human_pacing:
            self.ensure_min_session_time()

        self._report("저장 중...", 90)
        success = self.editor.save()

        if success:
            self._report("저장 완료!", 100)
        else:
            self._report("저장 실패", 95)

        if post is not None:
            self.log_eval(post, posting_success=success)

        return success

    def ensure_min_session_time(self) -> None:
        """글 작성 총 체류시간이 min_session_seconds 미만이면,
        자연스러운 검토 행동(스크롤)으로 시간을 채운 뒤 반환한다."""
        if self._session_start is None or self.min_session_seconds <= 0:
            return
        elapsed = time.monotonic() - self._session_start
        remaining = self.min_session_seconds - elapsed
        if remaining <= 0:
            logger.info(f"체류시간 충분({elapsed:.0f}s) — 바로 저장")
            return
        self._report(f"자연스럽게 검토하는 중... (체류시간 +{remaining:.0f}초)", 88)
        logger.info(
            f"체류시간 보강 {remaining:.0f}s "
            f"(작성 {elapsed:.0f}s 경과 / 목표 {self.min_session_seconds}s)"
        )
        end = time.monotonic() + remaining
        while time.monotonic() < end:
            if self._cancelled:
                return
            if self.editor:
                self.editor.reread_scroll(probability=0.7)
            nap = min(random.uniform(4, 9), max(0.5, end - time.monotonic()))
            time.sleep(nap)

    # ── eval 기록 ────────────────────────────────────────────

    def log_eval(self, post: BlogPost, posting_success: bool,
                 content_quality: float = 0.0,
                 keyword_accuracy: float = 0.0,
                 image_relevance: float = 0.0) -> None:
        """포스팅 완료 후 eval/scores.jsonl에 성능 기록."""
        try:
            project_root = Path(__file__).parent.parent
            try:
                git_hash = subprocess.check_output(
                    ["git", "rev-parse", "--short", "HEAD"],
                    cwd=str(project_root), text=True, stderr=subprocess.DEVNULL
                ).strip()
            except Exception:
                git_hash = "no-git"

            ps = 100.0 if posting_success else 0.0
            overall = (ps * 2 + content_quality + keyword_accuracy + image_relevance) / 5

            record = {
                "run_id": datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S"),
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "topic": post.title,
                "blog_id": post.blog_id,
                "harness_version": git_hash,
                "overall_score": round(overall, 1),
                "verdict": "pass" if posting_success else "failed",
                "category_scores": {
                    "posting_success": ps,
                    "content_quality": content_quality,
                    "keyword_accuracy": keyword_accuracy,
                    "image_relevance": image_relevance,
                },
            }

            scores_file = project_root / "eval" / "scores.jsonl"
            scores_file.parent.mkdir(exist_ok=True)
            with open(scores_file, "a", encoding="utf-8") as f:
                f.write(json.dumps(record, ensure_ascii=False) + "\n")
            logger.info(f"[eval] {record['overall_score']}pts | {record['verdict']} | {post.title}")
        except Exception as exc:
            logger.warning(f"[eval] 기록 실패: {exc}")

    # ── 정리 ─────────────────────────────────────────────────

    def cleanup(self):
        """브라우저 종료."""
        clipboard_clear()
        if self.driver:
            close_driver(self.driver)
            self.driver = None
            self.editor = None

    @property
    def is_browser_alive(self) -> bool:
        """브라우저가 아직 열려있는지 확인."""
        if not self.driver:
            return False
        try:
            _ = self.driver.current_url
            return True
        except Exception:
            return False

    # ── 내부 헬퍼 ────────────────────────────────────────────

    # 섹션 타입 순서 (썸네일 우선순위 결정에도 사용)
    _SECTION_ORDER = ["empathy", "information", "experience", "action"]

    def _write_interleaved(self, post: BlogPost) -> None:
        """
        썸네일 우선 + 섹션별 본문+이미지 인터리브 작성.

        최종 레이아웃:
          [썸네일 이미지 — empathy 이미지가 있으면 사용]
          공감 섹션 본문
          [정보 섹션 이미지]
          정보 섹션 본문
          [경험 섹션 이미지]
          경험 섹션 본문
          [행동 섹션 이미지 — 있으면]
          행동 섹션 본문
        """
        section_map = post.section_image_map  # {sec_type: path}

        # 섹션 순서대로 이미지 목록 구성
        ordered_images: list[tuple[str, str]] = [
            (t, section_map[t]) for t in self._SECTION_ORDER if t in section_map
        ]

        if not ordered_images and not post.thumbnail_path:
            # 이미지 없으면 기존 방식
            self.editor.input_body(post.body)
            return

        # 1) 썸네일을 본문보다 먼저 업로드
        #    thumbnail_path가 있으면 스타일드 썸네일 우선,
        #    없으면 첫 번째 섹션 이미지를 썸네일로 사용
        if post.thumbnail_path:
            self._report("썸네일 이미지 삽입 중...", 42)
            self.editor.upload_images([post.thumbnail_path])
        elif ordered_images:
            thumbnail_type, fallback_thumb = ordered_images[0]
            self._report("썸네일 이미지 삽입 중...", 42)
            self.editor.upload_images([fallback_thumb])

        # 2) 섹션 분할
        sections = self._split_sections(post.body, section_map)
        if not sections:
            self.editor.input_body(post.body)
            return

        # 나머지 이미지 (썸네일 이후): {type → path}
        remaining = {t: p for t, p in ordered_images[1:]}

        total = len(sections)
        for i, (sec_type, sec_text) in enumerate(sections):
            if self._cancelled:
                return

            pct = 44 + int((i / total) * 20)
            self._report(f"섹션 {i + 1}/{total} 작성 중...", pct)

            # 본문 입력
            if i == 0:
                self.editor.input_body(sec_text)
            else:
                self.editor.input_body_chunk(sec_text)

            # 현재 섹션 이후에 오는 가장 가까운 이미지 업로드
            if remaining and sec_type in self._SECTION_ORDER:
                cur_idx = self._SECTION_ORDER.index(sec_type)
                for next_type in self._SECTION_ORDER[cur_idx + 1:]:
                    if next_type in remaining:
                        self._report(f"이미지 삽입 중 ({next_type})...", pct + 1)
                        self.editor.upload_images([remaining.pop(next_type)])
                        break

    @staticmethod
    def _split_sections(body: str, section_map: dict) -> list[tuple]:
        """본문을 ## 헤딩 기준으로 섹션 분할."""
        sections = []
        current_type = None
        current_lines = []

        for line in body.split("\n"):
            stripped = line.strip()
            if stripped.startswith("## "):
                if current_lines:
                    sections.append((current_type, "\n".join(current_lines)))
                heading = stripped[3:].strip()
                matched_type = None
                for sec_type in section_map:
                    if sec_type.lower() in heading.lower() or heading.lower() in sec_type.lower():
                        matched_type = sec_type
                        break
                current_type = matched_type
                current_lines = [line]
            else:
                current_lines.append(line)

        if current_lines:
            sections.append((current_type, "\n".join(current_lines)))

        return sections
