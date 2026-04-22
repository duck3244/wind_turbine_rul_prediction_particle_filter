"""
SQLite 연결 팩토리.

* 기본 DB 경로는 app.core.paths.DB_PATH (backend/data/experiments.db).
* 테스트는 `set_db_path(tmp_path)` 로 격리된 경로를 주입한다.
* WAL 모드로 동시 읽기 성능을 확보하고, connection 은 호출자마다 열어 thread-safety 이슈를 피한다.
"""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator, Optional

from app.core.paths import DB_PATH

_db_path: Path = DB_PATH


def set_db_path(path: Path | str) -> None:
    """테스트 등에서 DB 경로를 바꿀 수 있게 해준다."""
    global _db_path
    _db_path = Path(path)


def get_db_path() -> Path:
    return _db_path


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(
        _db_path,
        isolation_level=None,  # autocommit; 명시적 트랜잭션은 context 에서 관리
        check_same_thread=False,
    )
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA synchronous = NORMAL")
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@contextmanager
def connection() -> Iterator[sqlite3.Connection]:
    conn = _connect()
    try:
        yield conn
    finally:
        conn.close()


SCHEMA = """
CREATE TABLE IF NOT EXISTS experiments (
    id           TEXT PRIMARY KEY,
    created_at   TEXT NOT NULL,
    filter_type  TEXT NOT NULL,
    data_length  INTEGER NOT NULL,
    seed         INTEGER,
    config       TEXT NOT NULL,   -- JSON (ExperimentRequest)
    result       TEXT NOT NULL,   -- JSON (ExperimentResult)
    metrics      TEXT             -- JSON subset for quick list queries
);

CREATE INDEX IF NOT EXISTS idx_experiments_created_at
    ON experiments(created_at DESC);
"""


def init_db() -> None:
    """서버 부팅 시 한 번 호출. 테이블이 없으면 생성한다."""
    _db_path.parent.mkdir(parents=True, exist_ok=True)
    with connection() as conn:
        conn.executescript(SCHEMA)


def reset_db() -> None:
    """테스트에서 사용. 파일을 삭제하고 스키마를 다시 만든다."""
    if _db_path.exists():
        _db_path.unlink()
    # WAL/-shm/-journal 사이드 파일도 함께 제거
    for sfx in ("-wal", "-shm", "-journal"):
        side = Path(str(_db_path) + sfx)
        if side.exists():
            side.unlink()
    init_db()
