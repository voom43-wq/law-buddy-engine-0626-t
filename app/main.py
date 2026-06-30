import sys
import os
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from app.services.vector_db import initialize_vector_db
from app.routers.analyze import router as analyze_router

# ChromaDB가 요구하는 sqlite3 버전을 충족하기 위해 pysqlite3-binary 패키지를 sqlite3 모듈로 패치합니다.
try:
    import pysqlite3
    sys.modules['sqlite3'] = sys.modules.pop('pysqlite3')
except ImportError:
    pass

# 로깅 설정
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("law-buddy")

# FastAPI 시작/종료 시 실행할 Lifespan 이벤트 정의
@asynccontextmanager
async def lifespan(app: FastAPI):
    # 1. 서버 시작 시 ChromaDB 및 룰북 색인 초기화
    logger.info("서버 시작: ChromaDB 및 룰북 벡터 DB 인덱싱을 수행합니다.")
    try:
        initialize_vector_db()
    except Exception as e:
        logger.error(f"서버 기동 시 ChromaDB 초기화 실패: {e}")
    yield
    # 2. 서버 종료 시 정리 작업 (필요시 추가)
    logger.info("서버 종료: 정리 작업을 수행합니다.")

# FastAPI 앱 객체 생성 (Railway 등 독립 기동 환경에 맞춰 root_path 제거)
app = FastAPI(
    title="Law Buddy API Engine",
    description="외주 계약서 AI 위험 조항 탐지 엔진 MVP 백엔드",
    version="0.1.0",
    lifespan=lifespan
)

# CORS 미들웨어 설정 (프론트엔드 HTML 연동을 위해 허용)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 분석 API 라우터 등록 (/api 프리픽스를 설정하여 일관되게 서빙)
app.include_router(analyze_router, prefix="/api")

# 프론트엔드 정적 HTML 파일 경로 설정
FRONTEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "../frontend/src"))

# 정적 HTML 파일 서빙 라우트 구현
@app.get("/")
async def serve_index():
    # 시작 페이지인 code1.html을 반환합니다.
    return FileResponse(os.path.join(FRONTEND_DIR, "code1.html"))

@app.get("/code1.html")
async def serve_code1():
    # 랜딩 페이지를 반환합니다.
    return FileResponse(os.path.join(FRONTEND_DIR, "code1.html"))

@app.get("/code2.html")
async def serve_code2():
    # 계약서 업로드 페이지를 반환합니다.
    return FileResponse(os.path.join(FRONTEND_DIR, "code2.html"))

@app.get("/code3.html")
async def serve_code3():
    # 분석 로딩 페이지를 반환합니다.
    return FileResponse(os.path.join(FRONTEND_DIR, "code3.html"))

@app.get("/code4.html")
async def serve_code4():
    # 분석 결과 페이지를 반환합니다.
    return FileResponse(os.path.join(FRONTEND_DIR, "code4.html"))

@app.get("/code5.html")
async def serve_code5():
    # 조항 상세 페이지를 반환합니다.
    return FileResponse(os.path.join(FRONTEND_DIR, "code5.html"))

# 헬스체크 및 API 루트 엔드포인트 구현 (모든 API는 /api 프리픽스 하위에 위치하도록 수정)
@app.get("/api")
async def api_root():
    # API 엔진 기본 접속 상태 확인을 위한 루트 엔드포인트
    return {"message": "Welcome to Law Buddy API Engine!"}

@app.get("/api/health")
async def health_check():
    # 서버 상태를 검증하기 위한 헬스체크 엔드포인트
    return {"status": "healthy"}

