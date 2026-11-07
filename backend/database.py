"""
BLAI Studio 로컬 SQLite 데이터베이스 모듈
- 순위 모니터링 궤적 (rank_monitors, rank_history)
- 키워드 노출 내역 회차 기록 (keyword_exposure_history)
- 블로그 랭킹 리더보드 및 회차 스냅샷 (blog_ranking_snapshots)
- 블로그 노출 성과 기록 (blog_exposure_snapshots)
- AI 브리핑 메이트 월간 명단 기록 (mate_snapshots)
"""
import os
import sqlite3
from datetime import datetime, timedelta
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

    # 초기 시드 데이터 적재 (테이블이 비어 있는 경우)
    cur.execute("SELECT COUNT(*) AS cnt FROM rank_monitors")
    if cur.fetchone()["cnt"] == 0:
        _seed_initial_data(cur)

    conn.commit()
    conn.close()


def _seed_initial_data(cur: sqlite3.Cursor) -> None:
    now = datetime.now()
    sample_kws = [
        ("demo", "성수동 브런치 카페", [7, 5, 4, 3, 2], [4, 3, 2, 1, 1]),
        ("demo", "성수역 데이트 코스 추천", [12, 9, 6, 5, 4], [8, 6, 4, 3, 2]),
        ("demo", "맥북 프로 M4 후기", [5, 4, 3, 3, 2], [3, 2, 2, 1, 1]),
        ("demo", "네이버 블로그 형태소 분석", [9, 6, 4, 2, 1], [5, 3, 2, 1, 1]),
    ]
    for blog_id, kw, main_ranks, tab_ranks in sample_kws:
        cur.execute(
            "INSERT OR IGNORE INTO rank_monitors (blog_id, keyword, pinned, created_at) VALUES (?, ?, 1, ?)",
            (blog_id, kw, (now - timedelta(days=14)).strftime("%Y-%m-%d %H:%M")),
        )
        for idx in range(5):
            dt_str = (now - timedelta(days=(4 - idx) * 3)).strftime("%Y-%m-%d %H:%M")
            m_rank = main_ranks[idx]
            t_rank = tab_ranks[idx]
            cur.execute(
                """
                INSERT INTO rank_history
                (blog_id, keyword, main_rank, blog_tab_rank, smartblock_rank, ai_briefing_cited, post_title, post_url, measured_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    blog_id,
                    kw,
                    m_rank,
                    t_rank,
                    m_rank,
                    1 if m_rank <= 3 else 0,
                    f"[실전 리뷰] {kw} 직접 분석 및 완벽 정리 가이드",
                    f"https://blog.naver.com/{blog_id}/22399001122{idx}",
                    dt_str,
                ),
            )
