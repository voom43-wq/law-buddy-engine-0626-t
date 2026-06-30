from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any

# ================= 요청 스키마 (Request Schemas) =================

class AnalysisRequestMetadata(BaseModel):
    # 업로드 파일명 및 시간 정보를 담는 메타데이터 스키마
    file_name: Optional[str] = Field(None, description="업로드한 파일의 이름")
    upload_time: Optional[str] = Field(None, description="파일 업로드 시간 (ISO8601 형식)")

class AnalysisRequest(BaseModel):
    # 계약서 위험 조항 분석 요청을 정의하는 기본 스키마
    session_id: str = Field(..., description="세션 ID (UUID)")
    input_type: str = Field("text", description="입력 타입 (text 또는 file)")
    raw_text: str = Field(..., description="분석할 계약서 전문 텍스트 (최소 50자, 최대 50,000자)")
    metadata: Optional[AnalysisRequestMetadata] = Field(default_factory=AnalysisRequestMetadata, description="요청 메타데이터")


# ================= 응답 스키마 (Response Schemas) =================

class SummaryInfo(BaseModel):
    # 분석된 전체 위험도 요약을 정의하는 스키마
    overall_risk: str = Field(..., description="종합 위험 등급 (높음, 중간, 낮음 등)")
    one_line: str = Field(..., description="총 N개 조항 중 위험 X개, 확인 필요 Y개가 발견되었습니다 형식의 한 줄 요약")
    high_count: int = Field(..., description="높음 등급 위험 조항 개수")
    medium_count: int = Field(..., description="중간 등급 위험 조항 개수")
    low_count: int = Field(..., description="낮음 등급 위험 조항 개수")

class ClauseDetail(BaseModel):
    # 탐지된 개별 위험 조항에 대한 상세 스키마
    clause_id: str = Field(..., description="조항 식별 ID (예: C001)")
    rule_id: str = Field(..., description="매칭되는 룰 ID (예: R01~R10)")
    category: str = Field(..., description="위험 분류 카테고리명")
    risk_level: str = Field(..., description="위험도 (높음, 중간, 낮음)")
    original_text: str = Field(..., description="계약서 원본에서 추출한 조항 문구")
    plain_explanation: str = Field(..., description="법률 용어 없이 직관적인 설명 (~가 넘어갑니다 형식)")
    scenario: str = Field(..., description="발생 가능한 최악의 시나리오 (이대로 사인하면: ~ 형식)")
    risk_reason: str = Field(..., description="조항이 위험한 구체적 법적/실무적 근거")
    negotiation_text: str = Field(..., description="발주처에 제시할 추천 협상 조율 문구 (~해주시면 감사하겠습니다 형식)")
    source: str = Field(..., description="법적 근거 문구 (예: 저작권법 제45조)")
    source_url: str = Field(..., description="근거 자료 링크 (URL)")

class AnalysisResponse(BaseModel):
    # 계약서 분석 결과 최종 응답을 정의하는 스키마
    analysis_status: str = Field("success", description="분석 상태 (success 또는 failure)")
    summary: SummaryInfo = Field(..., description="전체 위험도 요약 데이터")
    clauses: List[ClauseDetail] = Field(..., description="탐지된 위험 조항 리스트 (위험도 높은 순서로 정렬)")
    disclaimer: str = Field(
        "본 분석은 법률 정보 제공 목적이며 법률 자문이 아닙니다. AI 분석 결과는 오류가 있을 수 있으며, 중요한 계약은 반드시 전문가 검토를 받으시기 바랍니다.",
        description="법적 책임 한계 고지 문구"
    )
