import os
import sys

import pytest

# 프로젝트 루트를 sys.path에 추가하여 tests/에서 모듈 임포트 가능하게 한다.
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


@pytest.fixture(autouse=True)
def _isolated_db(tmp_path):
    """
    테스트마다 격리된 SQLite 파일을 사용한다.
    실제 backend/data/experiments.db 를 오염시키지 않도록 autouse.
    """
    from app import db as _db

    db_file = tmp_path / "experiments.db"
    _db.set_db_path(db_file)
    _db.reset_db()
    yield
    _db.reset_db()
