"""
blogAnalysis 로컬 SQLite 데이터베이스 모듈
- 등록한 블로그 영구 저장 (saved_blogs)
- 순위 모니터링 궤적 (rank_monitors, rank_history)
- 키워드 노출 내역 회차 기록 (keyword_exposure_history)
- 블로그 랭킹 리더보드 및 회차 스냅샷 (blog_ranking_snapshots)
- 블로그 노출 성과 기록 (blog_exposure_snapshots)
- AI 브리핑 메이트 월간 명단 기록 (mate_snapshots)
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

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS rank_monitors (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            blog_id TEXT NOT NULL,
            keyword TEXT NOT NULL,
            pinned INTEGER DEFAULT 1,
            created_at TEXT NOT NULL,
            UNIQUE(blog_id, keyword)
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS rank_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            blog_id TEXT NOT NULL,
            keyword TEXT NOT NULL,
            main_rank INTEGER,
            blog_tab_rank INTEGER,
            smartblock_rank INTEGER,
            ai_briefing_cited INTEGER DEFAULT 0,
            post_title TEXT,
            post_url TEXT,
            measured_at TEXT NOT NULL
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS keyword_exposure_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            keyword TEXT NOT NULL,
            round_label TEXT NOT NULL,
            rank_pos INTEGER NOT NULL,
            source_type TEXT NOT NULL,
            blog_id TEXT NOT NULL,
            author_name TEXT NOT NULL,
            post_title TEXT NOT NULL,
            post_url TEXT NOT NULL,
            measured_at TEXT NOT NULL
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS blog_ranking_snapshots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            blog_id TEXT NOT NULL,
            blog_title TEXT NOT NULL,
            nickname TEXT NOT NULL,
            category TEXT NOT NULL,
            ranking_score REAL NOT NULL,
            tier_grade TEXT NOT NULL,
            exposed_keywords_count INTEGER NOT NULL,
            top3_count INTEGER NOT NULL,
            avg_rank REAL NOT NULL,
            round_label TEXT NOT NULL,
            measured_at TEXT NOT NULL
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS blog_exposure_snapshots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            blog_id TEXT NOT NULL,
            keyword TEXT NOT NULL,
            rank_pos INTEGER,
            section_name TEXT NOT NULL,
            post_title TEXT NOT NULL,
            post_url TEXT NOT NULL,
            round_label TEXT NOT NULL,
            measured_at TEXT NOT NULL
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS mate_snapshots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            month_label TEXT NOT NULL,
            category TEXT NOT NULL,
            blog_id TEXT NOT NULL,
            nickname TEXT NOT NULL,
            total_citations INTEGER NOT NULL,
            top_citations INTEGER NOT NULL,
            sub_citations INTEGER NOT NULL,
            measured_at TEXT NOT NULL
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

    cur.execute("SELECT COUNT(*) AS cnt FROM saved_blogs")
    total_cnt = cur.fetchone()["cnt"]
    make_primary = 1 if (is_primary or total_cnt == 0) else (existing["is_primary"] if existing else 0)

    if make_primary == 1:
        cur.execute("UPDATE saved_blogs SET is_primary = 0")

    final_title = blog_title.strip() if blog_title.strip() else (existing["blog_title"] if existing else f"{bid}님의 블로그")
    final_nick = nickname.strip() if nickname.strip() else (existing["nickname"] if existing else bid)
    final_cat = category.strip() if (category.strip() and category != "미분류") else (existing["category"] if existing else "미분류")
    final_memo = memo.strip() if memo.strip() else (existing["memo"] if existing else "")

    cur.execute(
        """
        INSERT INTO saved_blogs (blog_id, blog_title, nickname, category, blog_url, is_primary, memo, last_analyzed_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(blog_id) DO UPDATE SET
            blog_title = excluded.blog_title,
            nickname = excluded.nickname,
            category = excluded.category,
            is_primary = excluded.is_primary,
            memo = excluded.memo,
            last_analyzed_at = excluded.last_analyzed_at
        """,
        (bid, final_title, final_nick, final_cat, blog_url, make_primary, final_memo, now_str),
    )
    conn.commit()
    conn.close()
    return list_saved_blogs()


def list_saved_blogs() -> List[Dict[str, Any]]:
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        "SELECT blog_id, blog_title, nickname, category, blog_url, is_primary, memo, last_analyzed_at FROM saved_blogs ORDER BY is_primary DESC, last_analyzed_at DESC"
    )
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


def delete_saved_blog(blog_id: str) -> List[Dict[str, Any]]:
    bid = (blog_id or "").strip()
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("DELETE FROM saved_blogs WHERE blog_id = ?", (bid,))
    # 만약 대표 블로그가 없으면 가장 최근 블로그를 대표로 승격
    cur.execute("SELECT blog_id FROM saved_blogs WHERE is_primary = 1")
    if not cur.fetchone():
        cur.execute("SELECT blog_id FROM saved_blogs ORDER BY last_analyzed_at DESC LIMIT 1")
        top_row = cur.fetchone()
        if top_row:
            cur.execute("UPDATE saved_blogs SET is_primary = 1 WHERE blog_id = ?", (top_row["blog_id"],))
    conn.commit()
    conn.close()
    return list_saved_blogs()


def set_primary_saved_blog(blog_id: str) -> List[Dict[str, Any]]:
    bid = (blog_id or "").strip()
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("UPDATE saved_blogs SET is_primary = 0")
    cur.execute("UPDATE saved_blogs SET is_primary = 1 WHERE blog_id = ?", (bid,))
    conn.commit()
    conn.close()
    return list_saved_blogs()
