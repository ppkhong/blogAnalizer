from __future__ import annotations
import time
import random
import logging

from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException

from config.settings import NAVER_LOGIN_URL, NAVER_BLOG_WRITE_URL, LOGIN_WAIT_TIMEOUT
from config.selectors import LoginSelectors
from utils.retry import retry

logger = logging.getLogger(__name__)


class NaverLogin:
    """네이버 로그인 자동화 (JavaScript 직접 입력 방식)."""

    def __init__(self, driver):
        self.driver = driver
        self.wait = WebDriverWait(driver, max(LOGIN_WAIT_TIMEOUT, 20))

    def _shot(self, tag: str) -> None:
        """디버깅용 스크린샷 + URL 기록 (실패 지점 파악용 — 2026-10-19 추가)."""
        try:
            url = self.driver.current_url
            path = f"debug_login_{tag}.png"
            self.driver.save_screenshot(path)
            logger.error(f"[디버그] tag={tag} url={url} screenshot={path}")
        except Exception as e:
            logger.error(f"[디버그] 스크린샷 실패({tag}): {e}")

    @retry(max_attempts=2, exceptions=(TimeoutException, Exception))
    def login(self, naver_id: str, naver_pw: str, blog_id: str = None) -> bool:
        """네이버 로그인 실행 — 페이지 이동 → ID/PW 입력 → 버튼 클릭 → 검증."""
        logger.info("Starting Naver login...")

        login_url = NAVER_LOGIN_URL
        if blog_id:
            return_url = NAVER_BLOG_WRITE_URL.format(blog_id=blog_id)
            login_url = f"{NAVER_LOGIN_URL}?url={return_url}"
        self.driver.get(login_url)
        time.sleep(random.uniform(1.5, 2.5))
        # 이미 로그인 세션이 살아있으면(로그인 페이지로 안 돌아옴) 그대로 통과
        cur = self.driver.current_url
        logger.info(f"Login page URL: {cur}")
        if "nidlogin" not in cur:
            logger.info(f"Already logged in — redirect check: {cur}")
            return True
        # 새 기기 등록·2단계 인증 창 감지용 스크린샷
        self._shot("after_load")

        try:
            id_tab = self.wait.until(
                EC.element_to_be_clickable((By.CSS_SELECTOR, LoginSelectors.ID_PW_TAB))
            )
            id_tab.click()
            time.sleep(random.uniform(0.5, 1.0))
            logger.debug("Clicked ID/PW tab")
        except TimeoutException:
            logger.debug("ID/PW tab not found, already on ID login form")

        try:
            id_input = self.wait.until(
                EC.presence_of_element_located((By.CSS_SELECTOR, LoginSelectors.ID_INPUT))
            )
        except TimeoutException:
            self._shot("id_input")
            raise
        self._js_input(id_input, naver_id)
        logger.debug("ID input completed")
        time.sleep(random.uniform(0.8, 1.5))

        try:
            pw_input = self.wait.until(
                EC.presence_of_element_located((By.CSS_SELECTOR, LoginSelectors.PW_INPUT))
            )
        except TimeoutException:
            self._shot("pw_input")
            raise
        self._js_input(pw_input, naver_pw)
        logger.debug("PW input completed")
        time.sleep(random.uniform(0.8, 1.5))

        # 로그인 버튼: 여러 셀렉터 후보 시도 후 JS 폼 제출 폴백 (2026-10-19 — #log.login 미매칭 대응)
        btn = None
        for sel in (LoginSelectors.LOGIN_BUTTON, "button[type=submit]", ".btn_login",
                    "input[type=submit]", "#frmNIDLogin button", "#frmNIDLogin input[type=submit]"):
            try:
                btn = self.wait.until(
                    EC.element_to_be_clickable((By.CSS_SELECTOR, sel))
                )
                logger.debug(f"Login button found: {sel}")
                break
            except TimeoutException:
                continue
        if btn is not None:
            btn.click()
        else:
            self._shot("login_button")
            self.driver.execute_script(
                "var f=document.getElementById('frmNIDLogin'); if(f){ f.submit(); } else {"
                " var b=document.querySelector('button[type=submit],input[type=submit]');"
                " if(b){ b.click(); } else { throw new Error('login form not found'); } }"
            )
            logger.info("Login submitted via JS fallback")
        logger.info("Login button clicked")
        for _ in range(15):
            time.sleep(1)
            if "nidlogin" not in self.driver.current_url:
                break

        return self._verify_login()

    def _js_input(self, element, text: str) -> None:
        """클립보드 붙여넣기 입력 (2026-10-19 변경 — JS 값 주입은 네이버가 무시해
        제출 시 아이디가 비워지는 문제 확인. 클립보드 붙여넣기로 해결)."""
        import pyperclip
        from selenium.webdriver.common.keys import Keys
        from selenium.webdriver.common.action_chains import ActionChains
        pyperclip.copy(text)
        try:
            element.click()
        except Exception:
            self.driver.execute_script("arguments[0].focus();", element)
        time.sleep(random.uniform(0.2, 0.4))
        ActionChains(self.driver).key_down(Keys.COMMAND).send_keys("v").key_up(Keys.COMMAND).perform()

    def _verify_login(self) -> bool:
        """로그인 성공 여부 확인 (URL redirect 체크)."""
        current_url = self.driver.current_url
        if "nidlogin" not in current_url:
            logger.info(f"Login successful. URL: {current_url}")
            return True
        try:
            error = self.driver.find_element(
                By.CSS_SELECTOR, LoginSelectors.LOGIN_ERROR_MSG
            )
            logger.error(f"Login failed: {error.text}")
        except Exception:
            logger.error("Login failed: still on login page")
        self._shot("verify_failed")
        return False
