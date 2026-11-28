from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import Optional, List

import requests

from config.settings import ASSETS_DIR

logger = logging.getLogger(__name__)

DOWNLOAD_DIR = ASSETS_DIR / "unsplash"


class UnsplashImage:
    """Unsplash 이미지 결과."""

    def __init__(self, image_id: str, url_regular: str, url_small: str,
                 description: str, photographer: str, photographer_url: str):
        self.image_id = image_id
        self.url_regular = url_regular
        self.url_small = url_small
        self.description = description or ""
        self.photographer = photographer
        self.photographer_url = photographer_url
        self.local_path: Optional[str] = None


class UnsplashClient:
    """Unsplash API 검색 및 다운로드 클라이언트."""

    SEARCH_URL = "https://api.unsplash.com/search/photos"

    def __init__(self, access_key: str):
        self.access_key = access_key
        DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)

    def search(self, query: str, per_page: int = 3,
               orientation: str = "landscape") -> List[UnsplashImage]:
        """Unsplash 이미지 검색."""
        logger.info(f"Unsplash search: '{query}'")

        params = {
            "query": query,
            "client_id": self.access_key,
            "per_page": per_page,
            "orientation": orientation,
        }

        resp = requests.get(self.SEARCH_URL, params=params, timeout=10)
        resp.raise_for_status()
        data = resp.json()

        results = []
        for item in data.get("results", []):
            results.append(UnsplashImage(
                image_id=item["id"],
                url_regular=item["urls"]["regular"],
                url_small=item["urls"]["small"],
                description=item.get("alt_description", ""),
                photographer=item["user"]["name"],
                photographer_url=item["user"]["links"]["html"],
            ))

        logger.info(f"Unsplash found {len(results)} images for '{query}'")
        return results

    def download(self, image: UnsplashImage, filename: Optional[str] = None) -> str:
        """이미지를 assets/unsplash/에 다운로드."""
        if filename is None:
            filename = f"{image.image_id}.jpg"

        filepath = DOWNLOAD_DIR / filename

        if filepath.exists():
            image.local_path = str(filepath)
            return str(filepath)

        logger.info(f"Downloading: {image.url_regular[:80]}...")
        resp = requests.get(image.url_regular, timeout=30, stream=True)
        resp.raise_for_status()

        with open(filepath, "wb") as f:
            for chunk in resp.iter_content(chunk_size=8192):
                f.write(chunk)

        image.local_path = str(filepath)
        logger.info(f"Downloaded to: {filepath}")
        return str(filepath)

    def search_and_download_for_sections(
        self, section_queries: list
    ) -> dict:
        """
        섹션별 이미지 검색 + 다운로드.

        Args:
            section_queries: [(section_type, image_query), ...]

        Returns:
            {section_type: local_file_path}
        """
        section_images = {}

        for section_type, query in section_queries:
            try:
                results = self.search(query, per_page=1)
                if results:
                    path = self.download(
                        results[0],
                        filename=f"{section_type}_{results[0].image_id}.jpg",
                    )
                    section_images[section_type] = path
                    time.sleep(0.5)
                else:
                    logger.warning(f"No results for '{section_type}': '{query}'")
            except Exception as e:
                logger.error(f"Unsplash error for '{query}': {e}")

        return section_images
