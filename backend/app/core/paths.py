"""
FastAPI 앱이 어느 cwd에서 실행되더라도 백엔드 루트 기준으로 상대 경로를 계산한다.
기존 `main.py` 가 cwd 기준으로 `results/`, `models/` 를 만들어내던 문제를 제거한다.
"""

from pathlib import Path

# backend/app/core/paths.py → backend/
BACKEND_ROOT = Path(__file__).resolve().parents[2]

RESULTS_DIR = BACKEND_ROOT / "results"
MODELS_DIR = BACKEND_ROOT / "models"
REPORTS_DIR = BACKEND_ROOT / "reports"
FIGURES_DIR = BACKEND_ROOT / "figures"
LOG_DIR = BACKEND_ROOT / "logs"
DATA_DIR = BACKEND_ROOT / "data"
DB_PATH = DATA_DIR / "experiments.db"


def ensure_output_dirs() -> None:
    for d in (RESULTS_DIR, MODELS_DIR, REPORTS_DIR, FIGURES_DIR, LOG_DIR, DATA_DIR):
        d.mkdir(parents=True, exist_ok=True)
