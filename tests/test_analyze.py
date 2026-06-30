import os
import sys
import json
import pytest

# 프로젝트 루트 디렉터리를 모듈 탐색 경로에 추가
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from fastapi.testclient import TestClient
from app.main import app

# FastAPI 테스트 클라이언트 초기화
client = TestClient(app)


# 헬스체크 API(/api/health)가 정상 작동하는지 테스트하는 함수
def test_health_check():
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}


# /api/analyze 엔드포인트의 입력 텍스트 유효성 검사(50자 미만 에러)를 테스트하는 함수
def test_analyze_contract_too_short():
    payload = {
        "session_id": "test-session-uuid",
        "input_type": "text",
        "raw_text": "너무 짧은 계약서 내용입니다."  # 50자 미만
    }
    response = client.post("/api/analyze", data=payload)
    
    # 400 Bad Request 및 에러 세부 메시지 반환 여부 검증
    assert response.status_code == 400
    assert "너무 짧습니다" in response.json()["detail"]


# /api/analyze 엔드포인트에 누락된 필드가 있을 때 에러 처리가 작동하는지 테스트하는 함수
def test_analyze_contract_missing_fields():
    # raw_text가 누락된 경우
    payload = {
        "session_id": "test-session-uuid",
        "input_type": "text"
    }
    response = client.post("/api/analyze", data=payload)
    assert response.status_code == 400
    assert "raw_text 필드는 필수입니다" in response.json()["detail"]


# /api/analyze 엔드포인트의 실제 분석 동작(RAG + LLM)을 검증하는 통합 테스트 함수
def test_analyze_contract_success():
    # data/02_pipeline_input.json 파일에서 테스트 샘플 텍스트를 읽어옵니다.
    with open("data/02_pipeline_input.json", "r", encoding="utf-8") as f:
        input_data = json.load(f)
        
    payload = {
        "session_id": input_data.get("session_id"),
        "input_type": input_data.get("input_type"),
        "raw_text": input_data.get("raw_text"),
        "file_name": input_data.get("metadata", {}).get("file_name"),
        "upload_time": input_data.get("metadata", {}).get("upload_time")
    }
    
    # API 호출
    response = client.post("/api/analyze", data=payload)
    
    # 응답 유효성 검증
    assert response.status_code == 200
    res_json = response.json()
    
    # 필수 출력 포맷 필드 검증
    assert res_json["analysis_status"] == "success"
    assert "summary" in res_json
    assert "clauses" in res_json
    assert "disclaimer" in res_json
    
    # 요약 정보 검증
    summary = res_json["summary"]
    assert "overall_risk" in summary
    assert "one_line" in summary
    assert summary["high_count"] > 0
    assert summary["medium_count"] > 0
    
    # 탐지 조항 검증
    clauses = res_json["clauses"]
    assert len(clauses) > 0
    
    # 첫 조항이 risk_level 기준으로 '높음'이 오는지(정렬 검증)
    assert clauses[0]["risk_level"] == "높음"
    
    # 개별 조항 내 필수 필드 존재 여부 검증
    first_clause = clauses[0]
    required_fields = [
        "clause_id", "rule_id", "category", "risk_level", 
        "original_text", "plain_explanation", "scenario", 
        "risk_reason", "negotiation_text", "source", "source_url"
    ]
    for field in required_fields:
        assert field in first_clause
