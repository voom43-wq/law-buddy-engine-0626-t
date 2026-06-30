import logging
from typing import Optional
from fastapi import APIRouter, UploadFile, File, Form, HTTPException, status
from app.models.schemas import AnalysisResponse, SummaryInfo, ClauseDetail
from app.services.pdf_parser import extract_text_from_pdf
from app.services.analyzer import analyze_contract_text

# 로깅 설정
logger = logging.getLogger("law-buddy.analyze_router")

# 라우터 객체 생성
router = APIRouter(
    prefix="/analyze",
    tags=["analysis"]
)


# 계약서 텍스트 또는 PDF 파일을 분석하는 엔드포인트
@router.post("", response_model=AnalysisResponse)
async def analyze_contract(
    session_id: str = Form(..., description="세션 식별 UUID"),
    input_type: str = Form("text", description="입력 타입 (text 또는 file)"),
    raw_text: Optional[str] = Form(None, description="계약서 텍스트 전문 (input_type이 text인 경우 필수)"),
    file: Optional[UploadFile] = File(None, description="업로드할 계약서 PDF/TXT 파일 (input_type이 file인 경우 필수)"),
    file_name: Optional[str] = Form(None, description="메타데이터용 파일명"),
    upload_time: Optional[str] = Form(None, description="메타데이터용 업로드 시각")
):
    logger.info(f"분석 요청 수신: session_id={session_id}, input_type={input_type}")
    
    contract_text = ""
    
    # 1. 입력 타입에 따른 텍스트 추출 처리
    if input_type == "file":
        # 파일 입력인 경우 검증 및 텍스트 파싱
        if not file:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="input_type이 'file'인 경우 file 필드는 필수입니다."
            )
            
        file_bytes = await file.read()
        filename = file.filename or file_name or "unknown.pdf"
        
        # 확장자에 따른 파싱 분기
        if filename.endswith(".pdf"):
            logger.info("PDF 파일 텍스트 추출 중...")
            try:
                contract_text = extract_text_from_pdf(file_bytes)
            except Exception as e:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"PDF 파싱 실패: {str(e)}"
                )
        elif filename.endswith(".txt"):
            logger.info("TXT 파일 텍스트 추출 중...")
            try:
                contract_text = file_bytes.decode("utf-8")
            except UnicodeDecodeError:
                try:
                    contract_text = file_bytes.decode("cp949")
                except Exception:
                    raise HTTPException(
                        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                        detail="TXT 파일의 인코딩(UTF-8, CP949)을 인식할 수 없습니다."
                    )
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="지원되지 않는 파일 형식입니다. (.pdf, .txt 파일만 지원합니다.)"
            )
            
    elif input_type == "text":
        # 텍스트 직접 입력인 경우 검증
        if not raw_text or not raw_text.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="input_type이 'text'인 경우 raw_text 필드는 필수입니다."
            )
        contract_text = raw_text.strip()
        
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="input_type은 'text' 또는 'file'이어야 합니다."
        )

    # 2. 계약서 글자수 길이 유효성 검사 (50자 ~ 50,000자)
    text_len = len(contract_text)
    logger.info(f"추출된 계약서 글자수: {text_len}자")
    
    if text_len < 50:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"계약서 텍스트가 너무 짧습니다. 최소 50자 이상 입력해 주세요. (현재 {text_len}자)"
        )
    if text_len > 50000:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"계약서 텍스트가 제한 용량을 초과했습니다. 최대 50,000자 이하로 입력해 주세요. (현재 {text_len}자)"
        )

    # 3. RAG + LLM 기반 위험 조항 탐지 서비스 호출
    try:
        response_data = analyze_contract_text(contract_text)
        return response_data
    except Exception as e:
        logger.error(f"분석 파이프라인 수행 실패: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"AI 분석 엔진 처리 도중 오류가 발생했습니다: {str(e)}"
        )
