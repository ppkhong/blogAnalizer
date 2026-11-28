from __future__ import annotations

import os
import warnings
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv

REQUIRED_VARS = ["NAVER_ID", "NAVER_PW", "BLOG_ID"]


class EnvConfig:
    """Load and validate .env configuration."""

    def __init__(self, env_path: str = None):
        if env_path is None:
            env_path = Path(__file__).parent.parent / ".env"
        load_dotenv(env_path)
        self._validate()

    def _validate(self):
        # 다중 계정(ACCOUNT_1_ID) 또는 단일 계정(NAVER_ID) 중 하나면 OK
        has_multi = os.getenv("ACCOUNT_1_ID") and os.getenv("ACCOUNT_1_PW") and os.getenv("ACCOUNT_1_BLOG_ID")
        has_single = all(os.getenv(v) for v in REQUIRED_VARS)
        if not has_multi and not has_single:
            raise EnvironmentError(
                "계정 정보가 없습니다. NAVER_ID/NAVER_PW/BLOG_ID 또는 "
                "ACCOUNT_1_ID/ACCOUNT_1_PW/ACCOUNT_1_BLOG_ID를 .env에 설정하세요."
            )
        if not os.getenv("CLAUDE_API_KEY") and not os.getenv("OPENAI_API_KEY"):
            warnings.warn("No LLM API key found. Content generation will be unavailable.")
        if not os.getenv("NAVER_CLIENT_ID") or not os.getenv("NAVER_CLIENT_SECRET"):
            warnings.warn("Naver Search API keys not found. Keyword research will be unavailable.")
        if not os.getenv("UNSPLASH_ACCESS_KEY"):
            warnings.warn("Unsplash API key not found. Auto image download will be unavailable.")

    @property
    def naver_id(self) -> str:
        return os.getenv("NAVER_ID") or os.getenv("ACCOUNT_1_ID")

    @property
    def naver_pw(self) -> str:
        return os.getenv("NAVER_PW") or os.getenv("ACCOUNT_1_PW")

    @property
    def blog_id(self) -> str:
        return os.getenv("BLOG_ID") or os.getenv("ACCOUNT_1_BLOG_ID")

    def get_account(self, idx: int) -> dict:
        """다중 계정 조회. idx=1 또는 idx=2."""
        account_id = os.getenv(f"ACCOUNT_{idx}_ID")
        account_pw = os.getenv(f"ACCOUNT_{idx}_PW")
        account_blog_id = os.getenv(f"ACCOUNT_{idx}_BLOG_ID")
        if not account_id or not account_pw or not account_blog_id:
            raise EnvironmentError(
                f"ACCOUNT_{idx}_ID/PW/BLOG_ID가 .env에 없습니다. "
                f".env.example을 참고해 설정하세요."
            )
        return {"id": account_id, "pw": account_pw, "blog_id": account_blog_id}

    @property
    def available_accounts(self) -> list[int]:
        """설정된 계정 번호 목록 반환."""
        accounts = []
        for idx in range(1, 10):
            if os.getenv(f"ACCOUNT_{idx}_ID"):
                accounts.append(idx)
        return accounts or [1]

    @property
    def claude_api_key(self) -> Optional[str]:
        return os.getenv("CLAUDE_API_KEY")

    @property
    def openai_api_key(self) -> Optional[str]:
        return os.getenv("OPENAI_API_KEY")

    @property
    def naver_client_id(self) -> Optional[str]:
        return os.getenv("NAVER_CLIENT_ID")

    @property
    def naver_client_secret(self) -> Optional[str]:
        return os.getenv("NAVER_CLIENT_SECRET")

    @property
    def naver_searchad_api_key(self) -> Optional[str]:
        return os.getenv("NAVER_SEARCHAD_API_KEY")

    @property
    def naver_searchad_secret_key(self) -> Optional[str]:
        return os.getenv("NAVER_SEARCHAD_SECRET_KEY")

    @property
    def naver_searchad_customer_id(self) -> Optional[str]:
        return os.getenv("NAVER_SEARCHAD_CUSTOMER_ID")

    @property
    def unsplash_access_key(self) -> Optional[str]:
        return os.getenv("UNSPLASH_ACCESS_KEY")
