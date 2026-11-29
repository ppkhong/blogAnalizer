"""
blogAnalizer 로컬 SQLite 데이터베이스 모듈
- 등록한 내 블로그 영구 저장 (saved_blogs)
"""
import os
import sqlite3
from datetime import datetime
from typing import Any, Dict, List

DB_PATH = os.path.join(os.path.dirname(__file__), "blai_studio.db")


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS saved_blogs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            blog_id TEXT NOT NULL UNIQUE,
            blog_title TEXT NOT NULL,
            nickname TEXT NOT NULL,
            category TEXT NOT NULL DEFAULT '미분류',
            blog_url TEXT NOT NULL,
            is_primary INTEGER DEFAULT 0,
            memo TEXT DEFAULT '',
            last_analyzed_at TEXT NOT NULL
        )
        """
    )
    conn.commit()
    conn.close()


def upsert_saved_blog(
    blog_id: str,
    blog_title: str = "",
    nickname: str = "",
    category: str = "미분류",
    is_primary: bool = False,
    memo: str = "",
) -> List[Dict[str, Any]]:
    bid = (blog_id or "").strip()
    if not bid or bid.lower() == "demo":
        return list_saved_blogs()

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
    blog_url = f"https://blog.naver.com/{bid}"
    conn = get_conn()
    cur = conn.cursor()

    cur.execute("SELECT * FROM saved_blogs WHERE blog_id = ?", (bid,))
    existing = cur.fetchone()

    if is_primary:
        cur.execute("UPDATE saved_blogs SET is_primary = 0")

    if existing:
        final_title = blog_title.strip() if blog_title and blog_title.strip() else existing["blog_title"]
        final_nick = nickname.strip() if nickname and nickname.strip() else existing["nickname"]
        final_cat = category.strip() if category and category.strip() and category != "미분류" else existing["category"]
        final_primary = 1 if is_primary else existing["is_primary"]
        final_memo = memo if memo is not None else existing["memo"]
        cur.execute(
            """
            UPDATE saved_blogs
            SET blog_title = ?, nickname = ?, category = ?, blog_url = ?,
                is_primary = ?, memo = ?, last_analyzed_at = ?
            WHERE blog_id = ?
            """,
            (final_title, final_nick, final_cat, blog_url, final_primary, final_memo, now_str, bid),
        )
    else:
        cur.execute("SELECT COUNT(*) AS cnt FROM saved_blogs")
        cnt = cur.fetchone()["cnt"]
        final_primary = 1 if (is_primary or cnt == 0) else 0
        cur.execute(
            """
            INSERT INTO saved_blogs (blog_id, blog_title, nickname, category, blog_url, is_primary, memo, last_analyzed_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                bid,
                blog_title.strip() or f"{bid}의 블로그",
                nickname.strip() or bid,
                category.strip() or "네이버 블로그",
                blog_url,
                final_primary,
                memo or "",
                now_str,
            ),
        )

    conn.commit()
    conn.close()
    return list_saved_blogs()


def list_saved_blogs() -> List[Dict[str, Any]]:
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT * FROM saved_blogs ORDER BY is_primary DESC, last_analyzed_at DESC, id DESC")
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


def delete_saved_blog(blog_id: str) -> List[Dict[str, Any]]:
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("DELETE FROM saved_blogs WHERE blog_id = ?", (blog_id.strip(),))
    conn.commit()
    conn.close()
    return list_saved_blogs()


def set_primary_saved_blog(blog_id: str) -> List[Dict[str, Any]]:
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("UPDATE saved_blogs SET is_primary = 0")
    cur.execute("UPDATE saved_blogs SET is_primary = 1 WHERE blog_id = ?", (blog_id.strip(),))
    conn.commit()
    conn.close()
    return list_saved_blogs()
