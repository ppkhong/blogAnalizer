from __future__ import annotations
import logging
from pathlib import Path

from config.settings import SUPPORTED_IMAGE_FORMATS, MAX_IMAGES

logger = logging.getLogger(__name__)


def validate_images(paths: list[str]) -> tuple[list[str], list[str]]:
    """
    이미지 파일 경로 검증.

    Returns:
        (valid_paths, error_messages)
    """
    valid = []
    errors = []

    if len(paths) > MAX_IMAGES:
        errors.append(f"이미지가 너무 많습니다 ({len(paths)}개). 최대 {MAX_IMAGES}개.")
        paths = paths[:MAX_IMAGES]

    for p in paths:
        path = Path(p)
        if not path.exists():
            errors.append(f"파일 없음: {p}")
        elif path.suffix.lower() not in SUPPORTED_IMAGE_FORMATS:
            errors.append(f"지원하지 않는 형식: {path.suffix} ({p})")
        elif path.stat().st_size > 20 * 1024 * 1024:
            errors.append(f"파일 크기 초과 (>20MB): {p}")
        else:
            valid.append(str(path.resolve()))

    for e in errors:
        logger.warning(e)

    return valid, errors
