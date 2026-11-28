import sys
import unittest
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import generate_posts


class SpreadsheetSyncTests(unittest.TestCase):
    def setUp(self):
        self.csv_text = (
            "No,postNo,블로그 ID,주제 영역,키워드,카테고리,블로그 제목,"
            "블로그 URL,작성일,비고\n"
            "1,post02,lifenknow,과학,물의 온도,생활,"
            "뜨거운 물 찬물 소리 차이,"
            "https://blog.naver.com/lifenknow/224450324864,2026. 10. 29,\n"
            "2,post02,lifenknow,생활,입동,계절,"
            "입동 날짜,"
            "https://blog.naver.com/PostView.naver?blogId=lifenknow&logNo=224450300001,"
            "2026. 10. 22,\n"
        )

    def test_duplicate_post_numbers_get_unique_ids_and_exact_local_match(self):
        rows = generate_posts.read_sheet_csv(self.csv_text)
        local_posts = [
            {
                "id": "lifenknow-post02",
                "blogId": "lifenknow",
                "title": "뜨거운 물 찬물 소리 차이",
                "url": "https://blog.naver.com/lifenknow/224450324864",
                "summary": "local manuscript summary",
                "files": ["ai/manuscript.md"],
            }
        ]

        posts = generate_posts.merge_sheet_posts(rows, local_posts)

        self.assertEqual(len({post["id"] for post in posts}), 2)
        self.assertEqual(posts[0]["id"], "lifenknow-post02-224450324864")
        self.assertEqual(posts[1]["id"], "lifenknow-post02-224450300001")
        self.assertEqual(posts[0]["summary"], "local manuscript summary")
        self.assertEqual(posts[0]["files"], ["ai/manuscript.md"])
        self.assertEqual(posts[1]["files"], [])
        self.assertEqual(posts[1]["publishedDate"], "2026-10-22")

    def test_duplicate_without_url_is_rejected(self):
        duplicate_csv = self.csv_text.replace(
            "https://blog.naver.com/PostView.naver?blogId=lifenknow&logNo=224450300001,",
            ",",
        )
        with self.assertRaisesRegex(ValueError, "has no URL"):
            generate_posts.read_sheet_csv(duplicate_csv)

    def test_unsafe_url_is_rejected(self):
        unsafe_csv = self.csv_text.replace(
            "https://blog.naver.com/lifenknow/224450324864",
            "javascript:alert(1)",
        )
        with self.assertRaisesRegex(ValueError, "Only HTTPS"):
            generate_posts.read_sheet_csv(unsafe_csv)

    def test_missing_required_column_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "missing required columns"):
            generate_posts.read_sheet_csv("postNo,블로그 ID\n")


if __name__ == "__main__":
    unittest.main()
