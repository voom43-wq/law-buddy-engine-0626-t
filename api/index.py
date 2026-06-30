import sys
import os

# Vercel Serverless AWS Lambda 환경에서 ChromaDB가 요구하는 sqlite3 버전을 충족하기 위해
# pysqlite3-binary 패키지를 sqlite3 모듈로 패치(재정의)합니다.
try:
    import pysqlite3
    sys.modules['sqlite3'] = sys.modules.pop('pysqlite3')
except ImportError:
    # 로컬 환경 등 pysqlite3가 없는 환경에서는 기본 내장 sqlite3를 그대로 사용합니다.
    pass

# FastAPI app 인스턴스를 가져와 노출합니다.
from app.main import app
