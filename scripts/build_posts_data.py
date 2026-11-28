# Blog Harness dashboard data builder

Generate a UI-ready posts dataset from the repository's `posts/` tree so the web dashboard can render the actual post registry and content structure.

## Usage

```bash
python3 scripts/build_posts_data.py
```

This reads:
- `posts/{blog_id}/post_registry.md`
- `posts/{blog_id}/postNN/`

and writes:
- `web-dashboard/data/posts.json`

## Notes

- The output JSON is designed for the static dashboard prototype in `web-dashboard/`.
- It is intentionally tolerant of registry rows that contain placeholders like `(URL 대기 — 예약발행)` or `발행 완료(2026-xx-xx)`.
