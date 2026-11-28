from __future__ import annotations
import time
import random
import logging
from pathlib import Path

from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException

from config.settings import (
    NAVER_BLOG_WRITE_URL,
    EDITOR_LOAD_TIMEOUT,
    TYPING_DELAY,
    THINK_PAUSE_RANGE,
    REREAD_PROBABILITY,
)
from config.selectors import EditorSelectors
from utils.retry import retry

logger = logging.getLogger(__name__)

TYPING_CHUNK_SIZE = 100


class SmartEditorOne:
    """네이버 블로그 Smart Editor ONE 자동화."""

    def __init__(self, driver):
        self.driver = driver
        self.wait = WebDriverWait(driver, EDITOR_LOAD_TIMEOUT)

    # ── 유틸리티 ──────────────────────────────────────────────

    def _random_sleep(self, base: float, variance: float = 0.5) -> None:
        """랜덤 딜레이 (고정 패턴 방지)."""
        lo = base * (1 - variance)
        hi = base * (1 + variance)
        time.sleep(random.uniform(lo, hi))

    def _human_click(self, element) -> None:
        """마우스 이동 후 클릭 (텔레포트 방지)."""
        actions = ActionChains(self.driver)
        actions.move_to_element_with_offset(
            element,
            random.randint(-3, 3),
            random.randint(-3, 3),
        )
        actions.pause(random.uniform(0.1, 0.3))
        actions.click()
        actions.perform()

    def _type_like_human(self, text: str) -> None:
        """
        ActionChains로 랜덤 간격 한 글자씩 타이핑 (봇 감지 우회).
        TYPING_CHUNK_SIZE 단위로 perform()하여 큐 오버플로 방지.
        """
        for start in range(0, len(text), TYPING_CHUNK_SIZE):
            chunk = text[start:start + TYPING_CHUNK_SIZE]
            actions = ActionChains(self.driver)
            for char in chunk:
                actions.send_keys(char)
                delay = random.uniform(TYPING_DELAY * 0.5, TYPING_DELAY * 4.0)
                if random.random() < 0.05:
                    delay += random.uniform(0.3, 0.8)
                actions.pause(delay)
            actions.perform()

    def think_pause(self, lo: float | None = None, hi: float | None = None) -> None:
        """문단·단계 사이 '생각하는 시간' (사람처럼 잠시 멈춤).

        lo/hi 미지정 시 settings.THINK_PAUSE_RANGE 사용.
        """
        lo = THINK_PAUSE_RANGE[0] if lo is None else lo
        hi = THINK_PAUSE_RANGE[1] if hi is None else hi
        time.sleep(random.uniform(lo, hi))

    def reread_scroll(self, probability: float | None = None) -> None:
        """가끔 위로 스크롤해 다시 읽었다 내려오는 행동 (체류시간·자연스러움 강화).

        probability 미지정 시 settings.REREAD_PROBABILITY 사용.
        """
        probability = REREAD_PROBABILITY if probability is None else probability
        if random.random() > probability:
            return
        try:
            self.driver.execute_script("window.scrollBy(0, -320);")
            self._random_sleep(1.6, 0.4)
            self.driver.execute_script("window.scrollBy(0, 320);")
            self._random_sleep(0.9, 0.4)
        except Exception:
            pass

    # ── 네비게이션 ────────────────────────────────────────────

    def navigate_to_editor(self, blog_id: str) -> None:
        """블로그 글쓰기 페이지로 바로 이동."""
        url = NAVER_BLOG_WRITE_URL.format(blog_id=blog_id)
        self.driver.get(url)
        logger.info(f"Navigating to editor: {url}")
        self._random_sleep(3)

        # 현재 URL 및 페이지 상태 로깅
        current_url = self.driver.current_url
        logger.info(f"Current URL after navigation: {current_url}")

        # "작성 중인 글이 있습니다" 팝업 처리 (iframe 전환 전)
        self._dismiss_draft_popup()

        # iframe 찾기 시도
        try:
            self._switch_to_editor_iframe()
            self._wait_for_editor_load()
        except TimeoutException:
            # iframe이 없으면 에디터가 바로 로드됐을 수 있음
            logger.info("No iframe found, checking editor directly...")
            self.driver.switch_to.default_content()
            self._wait_for_editor_load()

        self._dismiss_popup()

    def _switch_to_editor_iframe(self) -> None:
        """#mainFrame iframe으로 전환 (먼저 iframe을 찾아야 에디터가 보임)."""
        self.driver.switch_to.default_content()

        # mainFrame 또는 다른 iframe 시도
        for selector in [EditorSelectors.MAIN_FRAME, "iframe"]:
            try:
                iframe = WebDriverWait(self.driver, 5).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, selector))
                )
                self.driver.switch_to.frame(iframe)
                logger.info(f"Switched to iframe: {selector}")
                return
            except TimeoutException:
                continue

        raise TimeoutException("No editor iframe found")

    def _wait_for_editor_load(self) -> None:
        """Smart Editor ONE 로드 대기."""
        # 여러 셀렉터 시도 (페이지 구조에 따라 다를 수 있음)
        for selector in [EditorSelectors.EDITOR_CONTAINER, ".se-content", ".editor_comp", "#content"]:
            try:
                WebDriverWait(self.driver, 10).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, selector))
                )
                self._random_sleep(3)
                logger.info(f"Editor loaded (selector: {selector})")
                return
            except TimeoutException:
                continue

        # 모두 실패 시 현재 페이지 정보 로깅
        page_source_snippet = self.driver.page_source[:2000]
        logger.error(f"Editor not found. Page source snippet: {page_source_snippet}")
        raise TimeoutException("Editor elements not found on page")

    def _dismiss_popup(self) -> None:
        """팝업이 있으면 닫기."""
        try:
            close_btn = WebDriverWait(self.driver, 3).until(
                EC.element_to_be_clickable(
                    (By.CSS_SELECTOR, EditorSelectors.POPUP_CLOSE)
                )
            )
            close_btn.click()
            self._random_sleep(0.5)
            logger.debug("Popup dismissed")
        except TimeoutException:
            logger.debug("No popup found")

    def _dismiss_draft_popup(self) -> None:
        """'작성 중인 글이 있습니다' 팝업이 뜨면 취소 클릭 (새 글 작성)."""
        for by, selector in [
            (By.CSS_SELECTOR, EditorSelectors.DRAFT_POPUP_CANCEL),
            (By.XPATH, EditorSelectors.DRAFT_POPUP_CANCEL_ALT),
        ]:
            try:
                cancel_btn = WebDriverWait(self.driver, 3).until(
                    EC.element_to_be_clickable((by, selector))
                )
                cancel_btn.click()
                self._random_sleep(1)
                logger.info("Draft popup dismissed (clicked cancel)")
                return
            except TimeoutException:
                continue
        logger.debug("No draft popup found")

    # ── 입력 ──────────────────────────────────────────────────

    @retry(max_attempts=3, exceptions=(TimeoutException, NoSuchElementException))
    def input_title(self, title: str) -> None:
        """제목 입력 (ActionChains 한 글자씩 타이핑)."""
        logger.info(f"Entering title: {title[:50]}...")

        # 모바일 전환 등으로 프레임이 바뀌었을 수 있으니 에디터 iframe 컨텍스트 보장
        self._ensure_editor_iframe()

        title_el = self.wait.until(
            EC.element_to_be_clickable(
                (By.CSS_SELECTOR, EditorSelectors.TITLE_AREA)
            )
        )
        self._human_click(title_el)
        self._random_sleep(0.5)

        self._type_like_human(title)
        logger.debug("Title entered via ActionChains typing")

    @staticmethod
    def _clean_paragraph(p: str) -> str:
        """타이핑 전 단락 정리: 마크다운/특수문자 제거 (AI 티 방지).

        - 선행 헤딩 기호(#) 제거
        - 볼드/이탤릭 마크다운(**, *) 제거 (기호만 제거하고 안쪽 텍스트는 유지)
        - 인라인 코드 백틱(`) 제거
        """
        import re
        p = p.strip()
        # 마크다운 헤딩(## 제목)만 제거 — 해시태그(#워드프레스)는 보존해야 네이버가 태그로 인식
        p = re.sub(r"^#{1,6}\s+", "", p)
        # **굵게** / *기울임* → 안쪽 텍스트만 남김
        p = re.sub(r"\*\*(.+?)\*\*", r"\1", p)
        p = re.sub(r"\*(.+?)\*", r"\1", p)
        # 남은 별표/백틱 기호 제거
        p = p.replace("**", "").replace("*", "").replace("`", "")
        return p.strip()

    def _toggle_bold(self) -> None:
        """굵게 토글 — 툴바 버튼(button[data-name="bold"]) 클릭.

        Cmd+B 단축키는 SE ONE이 무시함(260705 DOM 진단으로 확인). 툴바 클릭은
        <b> 태그가 실제로 생기는 것을 검증했다. 버튼이 없으면 단축키로 폴백.
        """
        try:
            ok = self.driver.execute_script(
                "var b=document.querySelector('button[data-name=\"bold\"]');"
                "if(!b) return false; b.click(); return true;"
            )
            if ok:
                self._random_sleep(0.15)
                return
        except Exception:
            pass
        ActionChains(self.driver).key_down(Keys.COMMAND).send_keys("b").key_up(Keys.COMMAND).perform()
        self._random_sleep(0.15)

    def set_center_alignment(self) -> None:
        """가운데 정렬 (SE ONE 단축키 Cmd+Shift+E) — 이후 타이핑하는 문단에 상속된다.

        레퍼런스 글 스타일: 본문 전체 가운데 정렬. 실패해도 글 작성은 계속(비치명적).
        """
        try:
            ActionChains(self.driver).key_down(Keys.COMMAND).key_down(Keys.SHIFT) \
                .send_keys("e").key_up(Keys.SHIFT).key_up(Keys.COMMAND).perform()
            self._random_sleep(0.3)
            logger.info("가운데 정렬 적용 (Cmd+Shift+E)")
        except Exception as e:
            logger.warning(f"가운데 정렬 실패(기본 정렬로 진행): {e}")

    def _type_paragraphs(self, text: str) -> None:
        """문단별로 사람처럼 타이핑 (현재 캐럿 위치 기준).

        강조 규칙(레퍼런스 글 스타일):
        - '★ '로 시작하는 줄 → ★ 제거 후 **굵게** 타이핑 (핵심 결론·비유 등식)
        - '▶'로 시작하는 줄 → ▶ 유지한 채 굵게 타이핑 (리스트 항목)
        """
        paragraphs = text.split("\n")
        for i, paragraph in enumerate(paragraphs):
            clean = self._clean_paragraph(paragraph)
            emphasize = clean.startswith("★") or clean.startswith("▶")
            if clean.startswith("★"):
                clean = clean.lstrip("★").strip()
            if clean:
                if emphasize:
                    try:
                        self._toggle_bold()
                        self._type_like_human(clean)
                        self._toggle_bold()   # 다음 줄은 일반 굵기로 복귀
                    except Exception:
                        logger.warning("굵게 토글 실패 — 일반 텍스트로 입력")
                        self._type_like_human(clean)
                else:
                    self._type_like_human(clean)
                self._random_sleep(0.3)
            if i < len(paragraphs) - 1:
                ActionChains(self.driver).send_keys(Keys.ENTER).perform()
                self._random_sleep(0.2)

    def _focus_body_end(self) -> bool:
        """본문 contentEditable의 '맨 끝'(마지막 단락 끝)으로 캐럿 이동.

        섹션 사이 이미지 업로드 등으로 캐럿이 문서 위/중간으로 튀면 새 청크가
        엉뚱한 위치에 삽입돼 순서 역전·제목 분절이 생긴다. JS Selection/Range로
        항상 마지막 단락 끝에 캐럿을 두어 청크가 본문 끝에 추가되도록 한다.
        """
        # 0) 이미지 등 컴포넌트가 '선택됨' 상태면 해제 — 선택된 채 타이핑하면
        #    글자가 캡션("사진 설명을 입력하세요")이나 허공으로 들어간다 (260705 진단으로 확인).
        try:
            ActionChains(self.driver).send_keys(Keys.ESCAPE).perform()
            self._random_sleep(0.2)
        except Exception:
            pass

        # 1) 문서의 마지막 컴포넌트가 '텍스트'인지 확인.
        #    주의: 이미지 캡션도 .se-text-paragraph 클래스라, 반드시
        #    '.se-component.se-text' (본문 텍스트 컴포넌트) 범위로 한정해야 한다.
        try:
            info = self.driver.execute_script("""
                var comps = document.querySelectorAll('.se-main-container > .se-component, .se-component');
                if (!comps.length) return {kind: 'none'};
                var lastC = comps[comps.length - 1];
                if (lastC.classList.contains('se-text')) {
                    var paras = lastC.querySelectorAll('.se-text-paragraph');
                    if (paras.length) {
                        var el = paras[paras.length - 1];
                        el.scrollIntoView({block: 'center'});
                        return {kind: 'text', el: el};
                    }
                }
                lastC.scrollIntoView({block: 'center'});
                return {kind: 'other', el: lastC};
            """)
        except Exception as e:
            logger.debug(f"마지막 컴포넌트 탐색 실패: {e}")
            return False
        kind = (info or {}).get("kind")
        el = (info or {}).get("el")
        if kind in (None, "none") or el is None:
            return False

        if kind == "text":
            # 마지막이 텍스트 → 그 단락 클릭 + 문서 끝으로 이동 (기존 동작)
            try:
                self._human_click(el)
            except Exception:
                try:
                    self.driver.execute_script("arguments[0].click();", el)
                except Exception:
                    return False
            try:
                actions = ActionChains(self.driver)
                actions.key_down(Keys.COMMAND).send_keys(Keys.ARROW_DOWN).key_up(Keys.COMMAND)
                actions.key_down(Keys.COMMAND).send_keys(Keys.ARROW_RIGHT).key_up(Keys.COMMAND)
                actions.perform()
            except Exception:
                pass
            return True

        # 2) 마지막이 이미지 등 → 컴포넌트를 선택하고 ENTER로 '아래에 새 단락' 생성
        #    (이미지 캡션 클릭 사고 방지 — 캐럿이 확실히 이미지 '다음' 문단에 놓인다)
        try:
            self.driver.execute_script("arguments[0].click();", el)
            self._random_sleep(0.4)
            ActionChains(self.driver).send_keys(Keys.ENTER).perform()
            self._random_sleep(0.4)
            made = self.driver.execute_script("""
                var comps = document.querySelectorAll('.se-component');
                var lastC = comps[comps.length - 1];
                return lastC.classList.contains('se-text');
            """)
            if made:
                logger.info("이미지 뒤에 새 문단 생성 — 캐럿 복귀 완료")
                return True
        except Exception as e:
            logger.debug(f"이미지 뒤 문단 생성 실패: {e}")

        # 3) 폴백: 마지막 컴포넌트의 아래쪽 edge 버튼(+) 클릭 → 그 자리에 단락 삽입
        try:
            made = self.driver.execute_script("""
                var comps = document.querySelectorAll('.se-component');
                var lastC = comps[comps.length - 1];
                var btn = lastC.querySelector('.se-component-edge-button[data-direction="bottom"]');
                if (btn) { btn.click(); return true; }
                return false;
            """)
            if made:
                self._random_sleep(0.4)
                logger.info("edge 버튼으로 이미지 뒤 문단 생성")
                return True
        except Exception:
            pass
        logger.warning("본문 끝 캐럿 복귀 실패 — 폴백 경로로 진행")
        return False

    @retry(max_attempts=3, exceptions=(TimeoutException, NoSuchElementException))
    def input_body(self, body: str) -> None:
        """본문 입력 (ActionChains 한 글자씩 타이핑). 첫 섹션 작성용."""
        logger.info("Entering body content...")

        self._ensure_editor_iframe()
        body_el = self.wait.until(
            EC.element_to_be_clickable(
                (By.CSS_SELECTOR, EditorSelectors.BODY_AREA)
            )
        )
        self._human_click(body_el)
        # 썸네일 이미지 뒤 등에서 캐럿이 위로 가있을 수 있으니 본문 끝으로 이동
        self._focus_body_end()
        self._random_sleep(0.5)

        # 레퍼런스 글 스타일: 본문 전체 가운데 정렬 (첫 입력 전에 켜면 이후 문단에 상속)
        self.set_center_alignment()

        self._type_paragraphs(body)
        logger.debug("Body entered (first section)")

    def upload_images(self, image_paths: list[str]) -> bool:
        """이미지 삽입.

        근본 원인 대응: 네이버 스마트에디터ONE은 '사진' 버튼을 누르기 전엔
        <input type=file>이 DOM에 존재하지 않는다(Page debug에서 fileInputs:0). 그래서
        '숨은 input 직접 send_keys' 방식은 매번 실패한다. → 1순위로 **클립보드 붙여넣기**
        (Cmd/Ctrl+V)를 쓰고, 그게 안 되면 파일 input send_keys를 폴백으로 시도한다.

        Returns:
            True if at least one image inserted, False if all failed
        """
        if not image_paths:
            return True

        inserted = 0
        for path in image_paths:
            if self._paste_image(path):
                inserted += 1
                continue
            # 폴백: 파일 input 직접 send_keys (사진 버튼 클릭 없음 → OS 파일창 방지)
            logger.info(f"클립보드 붙여넣기 실패 → 파일 input 폴백 시도: {path}")
            try:
                self._log_page_debug_info()
                if self._try_upload_all([path]):
                    inserted += 1
                else:
                    logger.warning(f"이미지 삽입 실패(스킵): {path}")
            except Exception as e:
                logger.warning(f"파일 input 폴백 실패({path}): {e}")

        if inserted == 0:
            logger.warning("모든 이미지 삽입 실패 — 이미지 없이 저장 진행")
        else:
            logger.info(f"이미지 {inserted}/{len(image_paths)}장 삽입 완료")
        return inserted > 0

    def _count_body_images(self) -> int:
        """현재 본문에 삽입된 이미지 컴포넌트 수 (붙여넣기 성공 판정용)."""
        try:
            return int(self.driver.execute_script(
                "return document.querySelectorAll("
                "'.se-image, .se-component.se-image, img.se-image-resource').length;"
            ) or 0)
        except Exception:
            return 0

    def _paste_image(self, path: str) -> bool:
        """이미지 1장을 클립보드에 올린 뒤 본문 끝에 Cmd/Ctrl+V로 붙여넣는다.

        파일창·파일 input 없이 인라인 삽입된다. 삽입 여부는 이미지 컴포넌트 수 증가로 판정.
        """
        import platform as _platform
        from utils.clipboard import copy_image_to_clipboard

        self._ensure_editor_iframe()
        if not copy_image_to_clipboard(path):
            return False

        # 캐럿을 본문 맨 끝에 둔다 (없으면 본문 영역 클릭)
        if not self._focus_body_end():
            try:
                body_el = self.wait.until(
                    EC.element_to_be_clickable((By.CSS_SELECTOR, EditorSelectors.BODY_AREA))
                )
                self._human_click(body_el)
            except Exception:
                logger.warning("붙여넣기: 본문 포커스 실패")
                return False
        self._random_sleep(0.4)

        before = self._count_body_images()

        # 1순위: Selenium ActionChains 붙여넣기 (OS 접근성 권한 불필요)
        is_mac = _platform.system() == "Darwin"
        mod = Keys.COMMAND if is_mac else Keys.CONTROL
        try:
            ActionChains(self.driver).key_down(mod).send_keys("v").key_up(mod).perform()
        except Exception as e:
            logger.debug(f"ActionChains 붙여넣기 예외: {e}")

        if self._wait_image_inserted(before):
            logger.info(f"이미지 붙여넣기 성공(ActionChains): {Path(path).name}")
            return True

        # 2순위: pyautogui 핫키 (Chrome 창이 전면일 때 OS 레벨 붙여넣기)
        try:
            import pyautogui
            pyautogui.hotkey("command", "v") if is_mac else pyautogui.hotkey("ctrl", "v")
        except Exception as e:
            logger.debug(f"pyautogui 붙여넣기 예외: {e}")

        if self._wait_image_inserted(before):
            logger.info(f"이미지 붙여넣기 성공(pyautogui): {Path(path).name}")
            return True

        logger.warning(f"붙여넣기 후 이미지 증가 미확인: {Path(path).name}")
        return False

    def _wait_image_inserted(self, before_count: int, timeout: float = 12.0) -> bool:
        """붙여넣기 후 이미지 컴포넌트 수가 늘 때까지 대기 (업로드 렌더 시간 포함)."""
        steps = int(timeout / 0.5)
        for _ in range(steps):
            self._random_sleep(0.5)
            self._ensure_editor_iframe()
            if self._count_body_images() > before_count:
                self._random_sleep(1.5)  # 업로드/렌더 안정화
                return True
        return False

    def _try_upload_all(self, image_paths: list[str]) -> bool:
        """실제 이미지 업로드 1회 시도. 성공 시 True.

        모든 프레임을 뒤져 숨겨진 <input type=file>을 찾아 직접 send_keys 한다.
        '사진 버튼'은 클릭하지 않는다 → OS 파일 선택창이 절대 뜨지 않음.
        """
        for path in image_paths:
            abs_path = str(Path(path).resolve())

            file_input = self._locate_file_input()
            if file_input is None:
                logger.warning(f"file input을 어떤 프레임에서도 못 찾음 — 이미지 스킵(파일창 방지): {abs_path}")
                self._ensure_editor_iframe()
                return False

            try:
                self.driver.execute_script(
                    "arguments[0].style.display='block';"
                    "arguments[0].style.visibility='visible';"
                    "arguments[0].style.height='1px';"
                    "arguments[0].style.width='1px';",
                    file_input,
                )
            except Exception:
                pass
            file_input.send_keys(abs_path)
            logger.info(f"Uploaded: {abs_path}")
            self._random_sleep(4)
            # 업로드 후 에디터 프레임으로 복귀 (다음 본문/이미지 작업 위해)
            self._ensure_editor_iframe()

        return True

    def _locate_file_input(self):
        """top·모든 iframe·중첩 iframe(1단계)을 돌며 input[type=file]을 찾고,
        그 프레임으로 전환한 상태로 요소를 반환. 사진 버튼 클릭 없음(OS 파일창 방지)."""
        sel = "input[type='file']"

        def here():
            els = self.driver.find_elements(By.CSS_SELECTOR, sel)
            return els[0] if els else None

        # 0) 현재 컨텍스트
        el = here()
        if el:
            return el
        # 1) 최상위 문서
        self.driver.switch_to.default_content()
        el = here()
        if el:
            return el
        # 2) 각 상위 iframe + 중첩 1단계
        top = self.driver.find_elements(By.CSS_SELECTOR, "iframe")
        for i in range(len(top)):
            self.driver.switch_to.default_content()
            tf = self.driver.find_elements(By.CSS_SELECTOR, "iframe")
            if i >= len(tf):
                break
            try:
                self.driver.switch_to.frame(tf[i])
            except Exception:
                continue
            el = here()
            if el:
                return el
            nested = self.driver.find_elements(By.CSS_SELECTOR, "iframe")
            for j in range(len(nested)):
                self.driver.switch_to.default_content()
                tf2 = self.driver.find_elements(By.CSS_SELECTOR, "iframe")
                if i >= len(tf2):
                    break
                try:
                    self.driver.switch_to.frame(tf2[i])
                    nf = self.driver.find_elements(By.CSS_SELECTOR, "iframe")
                    if j >= len(nf):
                        break
                    self.driver.switch_to.frame(nf[j])
                except Exception:
                    continue
                el = here()
                if el:
                    return el
        self.driver.switch_to.default_content()
        return None

    def _find_file_input_in_current_context(self):
        """현재 드라이버 컨텍스트에서 input[type=file] 찾기 (대기 없이 즉시)."""
        for selector in [
            EditorSelectors.PHOTO_FILE_INPUT,
            EditorSelectors.PHOTO_FILE_INPUT_ALT,
        ]:
            els = self.driver.find_elements(By.CSS_SELECTOR, selector)
            if els:
                logger.info(f"Found file input: {selector} ({len(els)} elements)")
                return els[0]
        return None

    def _js_click_photo_button(self) -> None:
        """JavaScript로 사진 버튼 클릭 (iframe 컨텍스트 무관)."""
        # 현재 컨텍스트에서 시도
        clicked = self.driver.execute_script("""
            var btn = document.querySelector('button[data-name="image"]');
            if (btn) { btn.click(); return true; }
            return false;
        """)
        if clicked:
            logger.info("Photo button clicked via JS (current context)")
            return

        # default_content에서 시도
        self.driver.switch_to.default_content()
        clicked = self.driver.execute_script("""
            var btn = document.querySelector('button[data-name="image"]');
            if (btn) { btn.click(); return true; }
            // iframe 내부 탐색
            var iframes = document.querySelectorAll('iframe');
            for (var i = 0; i < iframes.length; i++) {
                try {
                    var doc = iframes[i].contentDocument || iframes[i].contentWindow.document;
                    var btn2 = doc.querySelector('button[data-name="image"]');
                    if (btn2) { btn2.click(); return true; }
                } catch(e) {}
            }
            return false;
        """)
        if clicked:
            logger.info("Photo button clicked via JS (from default_content/iframe scan)")
        else:
            logger.warning("Photo button not found in any context")

    def _log_page_debug_info(self) -> None:
        """현재 페이지의 iframe/file-input 상태 로깅 (디버깅용)."""
        try:
            info = self.driver.execute_script("""
                var inputs = document.querySelectorAll('input[type="file"]');
                var btns = document.querySelectorAll('button[data-name="image"]');
                return {
                    url: window.location.href,
                    fileInputs: inputs.length,
                    photoButtons: btns.length,
                    title: document.title
                };
            """)
            logger.info(f"Page debug: {info}")
        except Exception as e:
            logger.debug(f"Debug info failed: {e}")

    @retry(max_attempts=2, exceptions=(TimeoutException, NoSuchElementException))
    def input_body_chunk(self, text: str) -> None:
        """
        본문 끝에 텍스트 청크 추가 (기존 내용 유지).
        섹션별 본문+이미지 인터리브 시 사용.
        """
        self._ensure_editor_iframe()
        # 주의: 여기서 '첫 단락'을 클릭하면 캐럿이 맨 위로 가서 청크가 역순으로 삽입된다.
        # 따라서 첫 단락 클릭은 하지 않고, 마지막 단락을 클릭해 본문 '맨 끝'으로 캐럿을 둔다.
        if not self._focus_body_end():
            # 폴백: 본문 영역 클릭 후 문서 끝(Cmd+↓)으로 이동
            body_el = self.wait.until(
                EC.element_to_be_clickable(
                    (By.CSS_SELECTOR, EditorSelectors.BODY_AREA)
                )
            )
            self._human_click(body_el)
            try:
                ActionChains(self.driver).key_down(Keys.COMMAND).send_keys(
                    Keys.ARROW_DOWN).key_up(Keys.COMMAND).perform()
            except Exception:
                pass
        self._random_sleep(0.3)

        # 끝에서 새 단락 시작 후 청크 입력
        ActionChains(self.driver).send_keys(Keys.ENTER).perform()
        self._random_sleep(0.2)

        self._type_paragraphs(text)
        logger.debug("Body chunk appended")

    # ── 화면 모드 ─────────────────────────────────────────────

    def _ensure_editor_iframe(self) -> None:
        """에디터 iframe 컨텍스트로 복귀. iframe이 없으면 default_content 유지 (예외 안전).

        제목/본문 입력 전에 호출해 프레임 컨텍스트가 항상 에디터 안을 가리키도록 보장한다.
        """
        try:
            self._switch_to_editor_iframe()
        except TimeoutException:
            self.driver.switch_to.default_content()

    def switch_to_mobile_view(self) -> bool:
        """에디터를 모바일 화면 모드로 전환 ('PC 화면' 버튼 클릭).

        토글 버튼은 iframe 밖(최상위 문서)에 있어 default_content로 나가서 클릭한다.
        클릭 후 반드시 에디터 iframe으로 복귀해야 이후 제목/본문 입력이 정상 동작한다
        (복귀를 빠뜨리면 input_title이 잘못된 프레임에서 실행돼 chromedriver 오류 발생).
        """
        self.driver.switch_to.default_content()
        clicked = self.driver.execute_script("""
            var btns = document.querySelectorAll('button');
            for (var i = 0; i < btns.length; i++) {
                var t = btns[i].textContent.trim();
                if (t === 'PC 화면' || t.includes('PC 화면')) {
                    btns[i].click();
                    return true;
                }
            }
            return false;
        """)
        if clicked:
            self._random_sleep(1)
            logger.info("모바일 화면 모드로 전환됨")
        else:
            logger.warning("'PC 화면' 버튼 없음 — 이미 모바일 모드이거나 버튼 위치 변경됨")
        # 토글 후 에디터 iframe으로 복귀 (프레임 컨텍스트 복원)
        self._ensure_editor_iframe()
        return clicked

    # ── 저장 ──────────────────────────────────────────────────

    def save(self) -> bool:
        """임시저장 버튼 클릭 (발행 X).

        1순위: JS로 직접 찾아 클릭 (button/a/[role=button] + 중첩 iframe 재귀 → 가장 안정적,
               크로스 프레임 element 참조 문제 없음).
        2순위: 기존 element 탐색 후 Selenium 클릭.
        실패 시 페이지의 모든 버튼/링크 텍스트를 로그로 남겨 원인 진단을 돕는다.
        """
        logger.info("Temp-saving post (임시저장)...")

        # 1) JS 직접 클릭 (발행 패널이 열려 있어도 임시저장이 보이면 클릭 — 패널 설정 유지)
        if self._js_click_temp_save():
            self._random_sleep(3)
            logger.info("임시저장 clicked (JS)")
            return True

        # 2) 발행 패널이 임시저장을 가렸을 수 있음 → ESC로 닫고 재시도
        try:
            self.driver.switch_to.default_content()
            ActionChains(self.driver).send_keys(Keys.ESCAPE).perform()
            self._random_sleep(1)
            self._ensure_editor_iframe()
        except Exception:
            pass
        if self._js_click_temp_save():
            self._random_sleep(3)
            logger.info("임시저장 clicked (JS, 패널 닫은 후)")
            return True

        # 3) 폴백: element 탐색 후 Selenium 클릭
        save_btn = self._find_temp_save_button()
        if save_btn is None:
            self._log_save_candidates()
            logger.error("임시저장 button not found in any context")
            return False

        self._human_click(save_btn)
        self._random_sleep(3)
        logger.info("임시저장 button clicked (element)")
        return True

    def _js_click_temp_save(self) -> bool:
        """JS로 '임시저장' 컨트롤을 찾아 바로 클릭 (button/a/[role=button], 중첩 iframe 재귀)."""
        self.driver.switch_to.default_content()
        try:
            return bool(self.driver.execute_script("""
                function find(doc){
                    var els = doc.querySelectorAll('button, a, [role="button"], span[onclick]');
                    for (var i=0;i<els.length;i++){ if((els[i].textContent||'').trim()==='임시저장') return els[i]; }
                    for (var i=0;i<els.length;i++){ if((els[i].textContent||'').trim().indexOf('임시저장')!==-1) return els[i]; }
                    for (var i=0;i<els.length;i++){ var t=(els[i].textContent||'').trim(); if(t.indexOf('저장')!==-1 && t.indexOf('발행')===-1) return els[i]; }
                    return null;
                }
                function search(doc){
                    var b=find(doc); if(b) return b;
                    var ifr=doc.querySelectorAll('iframe');
                    for(var i=0;i<ifr.length;i++){
                        try{ var d=ifr[i].contentDocument||ifr[i].contentWindow.document; if(d){ var r=search(d); if(r) return r; } }catch(e){}
                    }
                    return null;
                }
                var btn=search(document);
                if(!btn) return false;
                btn.scrollIntoView({block:'center'});
                btn.click();
                return true;
            """))
        except Exception as e:
            logger.warning(f"JS 임시저장 클릭 실패: {e}")
            return False

    def _log_save_candidates(self) -> None:
        """임시저장 탐색 실패 시, 페이지의 버튼/링크 텍스트 목록을 로그로 남김 (진단용)."""
        try:
            cands = self.driver.execute_script("""
                function collect(doc, out){
                    var els = doc.querySelectorAll('button, a, [role="button"]');
                    for (var i=0;i<els.length;i++){
                        var t=(els[i].textContent||'').trim();
                        if (t && t.length<=14) out.push(t);
                    }
                    var ifr=doc.querySelectorAll('iframe');
                    for(var j=0;j<ifr.length;j++){
                        try{ var d=ifr[j].contentDocument||ifr[j].contentWindow.document; if(d) collect(d,out); }catch(e){}
                    }
                }
                var out=[]; collect(document,out); return out;
            """)
            logger.warning(f"임시저장 후보 버튼/링크 텍스트: {cands}")
        except Exception as e:
            logger.debug(f"save 후보 로깅 실패: {e}")

    def _find_temp_save_button(self):
        """임시저장 버튼 탐색. 발행 버튼은 클릭하지 않음."""
        self.driver.switch_to.default_content()

        # 1) CSS — 임시저장 전용
        for selector in EditorSelectors.TEMP_SAVE_BUTTON_CANDIDATES:
            els = self.driver.find_elements(By.CSS_SELECTOR, selector)
            for el in els:
                if el.is_displayed():
                    logger.info(f"임시저장 button found (CSS): {selector}")
                    return el

        # 2) XPath — '임시저장' 또는 '저장' 텍스트 (발행 제외)
        for xpath in EditorSelectors.TEMP_SAVE_XPATH_CANDIDATES:
            els = self.driver.find_elements(By.XPATH, xpath)
            for el in els:
                if el.is_displayed():
                    logger.info(f"임시저장 button found (XPath): {xpath}")
                    return el

        # 3) iframe 안에서 시도
        try:
            self._switch_to_editor_iframe()
            for xpath in EditorSelectors.TEMP_SAVE_XPATH_CANDIDATES:
                els = self.driver.find_elements(By.XPATH, xpath)
                for el in els:
                    if el.is_displayed():
                        logger.info(f"임시저장 button found in iframe: {xpath}")
                        return el
        except TimeoutException:
            pass

        # 4) JS로 '임시저장' / '저장' 텍스트 버튼 탐색 (발행 제외)
        self.driver.switch_to.default_content()
        return self._find_temp_save_btn_js()

    def _find_temp_save_btn_js(self):
        """JS로 '임시저장'/'저장' 버튼 탐색 ('발행' 버튼 제외)."""
        try:
            el = self.driver.execute_script("""
                function findBtn(doc) {
                    var buttons = doc.querySelectorAll('button');
                    // 1순위: '임시저장' 정확히
                    for (var i = 0; i < buttons.length; i++) {
                        if (buttons[i].textContent.trim() === '임시저장') return buttons[i];
                    }
                    // 2순위: '저장' 포함 (발행 제외)
                    for (var j = 0; j < buttons.length; j++) {
                        var t = buttons[j].textContent.trim();
                        if (t.includes('저장') && !t.includes('발행')) return buttons[j];
                    }
                    return null;
                }
                var btn = findBtn(document);
                if (btn) return btn;
                var iframes = document.querySelectorAll('iframe');
                for (var i = 0; i < iframes.length; i++) {
                    try {
                        var b = findBtn(iframes[i].contentDocument);
                        if (b) return b;
                    } catch(e) {}
                }
                return null;
            """)
            if el:
                logger.info("임시저장 button found via JS")
            return el
        except Exception as e:
            logger.warning(f"JS 임시저장 search failed: {e}")
            return None

    # ── 카테고리 / 태그 ───────────────────────────────────────

    def set_category(self, category: str) -> bool:
        """카테고리 선택 (발행 패널 안에서 텍스트 일치 항목 클릭). 실패해도 중단하지 않음.

        set_post_meta가 이미 발행 패널을 연 상태로 호출한다. select/버튼/리스트 항목을
        모든 프레임에서 텍스트 정확 일치로 찾아 선택한다.
        """
        if not category:
            return True
        logger.info(f"Setting category: {category}")
        self.driver.switch_to.default_content()
        self._random_sleep(0.5)

        clicked = self.driver.execute_script("""
            var target = arguments[0];
            function pick(doc){
                // 1) select 요소의 옵션 (정확 일치)
                var sels = doc.querySelectorAll('select');
                for (var s=0;s<sels.length;s++){
                    var opts = sels[s].options || [];
                    for (var o=0;o<opts.length;o++){
                        if ((opts[o].text||'').trim() === target){
                            sels[s].value = opts[o].value;
                            sels[s].dispatchEvent(new Event('change',{bubbles:true}));
                            return true;
                        }
                    }
                }
                // 2) 클릭형 항목 (텍스트 정확 일치 — 오클릭 방지 위해 정확 일치만)
                var els = doc.querySelectorAll('button, a, label, li, [role="option"], [role="radio"], [role="menuitem"]');
                for (var i=0;i<els.length;i++){
                    if ((els[i].textContent||'').trim() === target){ els[i].click(); return true; }
                }
                return false;
            }
            function search(doc){
                if(pick(doc)) return true;
                var ifr=doc.querySelectorAll('iframe');
                for(var i=0;i<ifr.length;i++){
                    try{var d=ifr[i].contentDocument||ifr[i].contentWindow.document; if(d&&search(d)) return true;}catch(e){}
                }
                return false;
            }
            return search(document);
        """, category)

        if clicked:
            self._random_sleep(0.6)
            logger.info(f"카테고리 선택됨: {category}")
            return True

        self._log_buttons("카테고리 후보")
        logger.warning(f"Category '{category}' not found — skipping (won't abort pipeline)")
        return False

    def open_settings_panel(self) -> bool:
        """'발행' 버튼 클릭 → 태그/카테고리 설정 사이드패널 열기 (발행 X, 패널만 열림)."""
        self.driver.switch_to.default_content()

        # 1) XPath로 '발행' 버튼 클릭 시도
        try:
            els = self.driver.find_elements(By.XPATH, EditorSelectors.PUBLISH_BTN_XPATH)
            for el in els:
                if el.is_displayed():
                    self._human_click(el)
                    self._random_sleep(2)
                    logger.info("설정 패널 열림 (발행 버튼 클릭)")
                    return True
        except Exception as e:
            logger.debug(f"발행 버튼 XPath 클릭 실패, JS로 재시도: {e}")

        # 2) JS로 '발행' 텍스트 버튼 탐색 후 클릭
        clicked = self.driver.execute_script("""
            var btns = document.querySelectorAll('button');
            for (var i = 0; i < btns.length; i++) {
                if (btns[i].textContent.trim() === '발행') { btns[i].click(); return true; }
            }
            return false;
        """)
        if clicked:
            self._random_sleep(2)
            logger.info("설정 패널 열림 (발행 버튼 JS 클릭)")
            return True
        logger.warning("'발행' 버튼 없음 — 설정 패널을 열지 못함")
        return False

    def set_tags(self, tags: list[str]) -> bool:
        """태그 입력 (최대 3개, Enter로 구분). 실패해도 파이프라인을 중단하지 않음(비치명적).

        태그 입력창은 에디터 하단(본문 iframe) 인라인 영역에 있다. '발행' 패널을 열면
        임시저장 버튼이 가려져 저장이 실패하므로 패널을 열지 않고, default_content +
        모든 iframe을 JS로 훑어 인라인 태그 입력창을 직접 찾는다. (참고: continue_draft.py)
        """
        if not tags:
            return True
        limited = tags[:3]
        logger.info(f"Setting tags: {limited}")

        # 태그 입력창 JS 탐색 (발행 패널 열지 않음 — default_content + 모든 iframe)
        self.driver.switch_to.default_content()
        self._random_sleep(0.5)
        tag_input = self.driver.execute_script("""
            function findTagInput(doc) {
                var inputs = Array.from(doc.querySelectorAll('input'));
                return inputs.find(function(i) {
                    var ph = (i.placeholder || '').toLowerCase();
                    var nm = (i.name || '').toLowerCase();
                    var cls = (i.className || '').toLowerCase();
                    var aria = (i.getAttribute('aria-label') || '').toLowerCase();
                    return ph.includes('태그') || nm.includes('tag')
                        || cls.includes('tag') || aria.includes('태그');
                }) || null;
            }
            var found = findTagInput(document);
            if (found) return found;
            var iframes = document.querySelectorAll('iframe');
            for (var i = 0; i < iframes.length; i++) {
                try {
                    var doc = iframes[i].contentDocument || iframes[i].contentWindow.document;
                    found = findTagInput(doc);
                    if (found) return found;
                } catch(e) {}
            }
            return null;
        """)

        if tag_input is None:
            logger.warning("Tag input not found (인라인/iframe 포함) — skipping tags (비치명적)")
            return False

        try:
            self.driver.execute_script(
                "arguments[0].scrollIntoView(true); arguments[0].focus();", tag_input
            )
            self._random_sleep(0.5)
            for tag in limited:
                self._type_like_human(tag)
                tag_input.send_keys(Keys.RETURN)
                self._random_sleep(0.6)
                logger.info(f"Tag entered: {tag}")
            logger.info(f"Tags entered: {limited}")
            return True
        except Exception as e:
            logger.warning(f"Tag input failed: {e}")
            return False

    def link_last_image(self, url: str) -> bool:
        """방금 삽입한 이미지에 하이퍼링크를 건다 (SmartEditor: 이미지 클릭 → 링크 버튼 → URL 입력).

        라이브 UI 의존이라 best-effort. 실패 시 툴바 버튼 목록을 로그로 남겨 진단을 돕는다.
        """
        if not url:
            return False
        self._ensure_editor_iframe()

        # 1) 마지막 이미지 요소 클릭 (선택 → 플로팅 툴바 노출)
        img = self.driver.execute_script("""
            var imgs = document.querySelectorAll('.se-image-resource, .se-component.se-image img, img.se-image-resource');
            if (!imgs.length) return null;
            var el = imgs[imgs.length - 1];
            el.scrollIntoView({block:'center'});
            return el;
        """)
        if img is None:
            logger.warning("이미지 링크: 삽입된 이미지를 못 찾음")
            return False
        try:
            self._human_click(img)
        except Exception:
            try:
                self.driver.execute_script("arguments[0].click();", img)
            except Exception:
                return False
        self._random_sleep(1.2)

        # 2) 이미지 속성 툴바의 '링크 입력 열기' 버튼 클릭 (정확한 aria-label 우선 —
        #    범용 '링크' 검색은 본문용 링크 버튼을 눌러 엉뚱한 입력창이 떴었음. 260705 진단)
        clicked = self.driver.execute_script("""
            // 주의: 이미지 속성 툴바는 position:fixed라 offsetParent가 null — rect로 가시성 판정
            function vis(el) {
                var r = el.getBoundingClientRect();
                return r.width > 0 && r.height > 0;
            }
            var els = document.querySelectorAll('button, [role="button"]');
            var exact = [], fallback = null;
            for (var i = 0; i < els.length; i++) {
                if (!vis(els[i])) continue;
                var a = (els[i].getAttribute('aria-label') || '') + ' ' + (els[i].title || '');
                var t = (els[i].textContent || '').trim();
                if (a.indexOf('링크 입력') !== -1 || t.indexOf('링크 입력') !== -1) exact.push(els[i]);
                else if (!fallback && (t === '링크' || a.indexOf('링크') !== -1)) fallback = els[i];
            }
            // 이미지 선택 상태에선 보이는 '링크 입력 열기'가 이미지 툴바의 것 — 마지막 것 사용
            if (exact.length) { exact[exact.length - 1].click(); return 'exact'; }
            if (fallback) { fallback.click(); return 'fallback'; }
            return null;
        """)
        if not clicked:
            self._log_buttons("이미지 링크 툴바")
            logger.warning("이미지 링크: '링크 입력 열기' 버튼을 못 찾음")
            return False
        logger.info(f"이미지 링크 버튼 클릭({clicked})")
        self._random_sleep(1)

        # 3) 링크 입력 레이어의 '보이는' URL 입력창에 입력 후 확인
        inp = self.driver.execute_script("""
            function vis(el) {
                var r = el.getBoundingClientRect();
                return r.width > 0 && r.height > 0;
            }
            var ins = document.querySelectorAll('input');
            for (var i = ins.length - 1; i >= 0; i--) {
                if (!vis(ins[i])) continue;
                var ph = (ins[i].placeholder || '') + (ins[i].getAttribute('aria-label') || '');
                if (/url|링크|http/i.test(ph) || ins[i].type === 'url' || ins[i].type === 'text' || !ins[i].type)
                    return ins[i];
            }
            return null;
        """)
        if inp is None:
            logger.warning("이미지 링크: URL 입력창을 못 찾음")
            return False
        try:
            self._human_click(inp)
            self._random_sleep(0.3)
            self._type_like_human(url)
            self._random_sleep(0.3)
            # '확인' 버튼 클릭 (없으면 Enter)
            confirmed = self.driver.execute_script("""
                function vis(el) {
                    var r = el.getBoundingClientRect();
                    return r.width > 0 && r.height > 0;
                }
                var els = document.querySelectorAll('button');
                for (var i = 0; i < els.length; i++) {
                    if (!vis(els[i])) continue;
                    if ((els[i].textContent || '').trim() === '확인') { els[i].click(); return true; }
                }
                return false;
            """)
            if not confirmed:
                ActionChains(self.driver).send_keys(Keys.RETURN).perform()
            self._random_sleep(1)
        except Exception as e:
            logger.warning(f"이미지 링크 URL 입력 실패: {e}")
            return False

        # 4) 실제 적용 검증 — 컴포넌트에 링크 흔적이 있어야 성공으로 인정 (거짓 성공 방지)
        applied = self.driver.execute_script("""
            var url = arguments[0];
            var comps = document.querySelectorAll('.se-component.se-image');
            if (!comps.length) return false;
            var c = comps[comps.length - 1];
            if (c.outerHTML.indexOf(url) !== -1) return true;
            var links = c.querySelectorAll('a[href]');
            for (var i = 0; i < links.length; i++) {
                if ((links[i].getAttribute('href') || '').indexOf('pf.kakao') !== -1) return true;
            }
            // 링크 표시 아이콘/뱃지가 생기는 경우
            return !!c.querySelector('.se-module-image-link, [class*="image-link"]');
        """, url)
        # 이미지 선택 해제 (이후 타이핑이 캡션으로 새는 것 방지)
        try:
            ActionChains(self.driver).send_keys(Keys.ESCAPE).perform()
        except Exception:
            pass
        if applied:
            logger.info(f"이미지 링크 적용 확인됨: {url}")
            return True
        logger.warning(f"이미지 링크 적용 검증 실패(DOM에 흔적 없음): {url}")
        return False

    def _log_buttons(self, context: str) -> None:
        """현재 화면의 버튼/링크 텍스트 목록 로깅 (UI 진단용)."""
        try:
            cands = self.driver.execute_script("""
                function collect(doc, out){
                    var els=doc.querySelectorAll('button, a, [role="button"]');
                    for(var i=0;i<els.length;i++){var t=(els[i].textContent||'').trim();var a=(els[i].getAttribute('aria-label')||'');
                        if(t&&t.length<=14)out.push(t); else if(a&&a.length<=14)out.push('aria:'+a);}
                    var ifr=doc.querySelectorAll('iframe');
                    for(var j=0;j<ifr.length;j++){try{var d=ifr[j].contentDocument||ifr[j].contentWindow.document;if(d)collect(d,out);}catch(e){}}
                }
                var out=[];collect(document,out);return out;
            """)
            logger.warning(f"[{context}] 버튼/링크 후보: {cands}")
        except Exception as e:
            logger.debug(f"버튼 로깅 실패: {e}")

    def switch_back_to_main(self) -> None:
        """메인 문서로 복귀."""
        self.driver.switch_to.default_content()
