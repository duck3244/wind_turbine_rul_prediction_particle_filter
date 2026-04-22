"""
FastAPI entrypoint for the Wind Turbine RUL Dashboard backend.

**중요**: matplotlib 의 기본 백엔드를 Agg 로 지정하는 것이 어떤 matplotlib
관련 import 보다 먼저 일어나야 한다. 그래서 이 파일 최상단에서 처리한다.
"""

import matplotlib
matplotlib.use("Agg")  # noqa: E402  (반드시 pyplot import 전)

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import ORJSONResponse

from app.api.routes import router as api_router
from app.core.paths import ensure_output_dirs
from app.db import init_db

logger = logging.getLogger(__name__)


def create_app() -> FastAPI:
    ensure_output_dirs()
    init_db()

    app = FastAPI(
        title="Wind Turbine RUL Dashboard",
        version="0.1.0",
        default_response_class=ORJSONResponse,
    )

    # 개발 환경에서는 Vite dev server(5173) 에서 직접 호출할 수 있도록 허용.
    # 프로덕션은 FastAPI 가 dist/ 를 같은 origin 에서 서빙하므로 CORS 불필요.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.add_middleware(GZipMiddleware, minimum_size=1024)

    app.include_router(api_router)

    @app.get("/health", tags=["meta"])
    def health() -> dict:
        return {"status": "ok"}

    return app


app = create_app()
