import logging
from typing import List
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.prompts import ChatPromptTemplate
from app.models.schemas import AnalysisResponse, ClauseDetail, SummaryInfo
from app.services.vector_db import get_retriever

# 환경 변수 로드
load_dotenv()

# 로깅 설정
logger = logging.getLogger("law-buddy.analyzer")


# 계약서를 조항별로 쪼개고 RAG 및 LLM을 사용하여 위험 조항을 탐지하는 함수
def analyze_contract_text(raw_text: str) -> AnalysisResponse:
    # 1. 계약서 텍스트 분할 (문단/조항 단위)
    logger.info("계약서 텍스트 분할을 시작합니다...")
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=600,
        chunk_overlap=150,
        separators=["\n\n", "\n", " ", ""]
    )
    chunks = text_splitter.split_text(raw_text)
    logger.info(f"계약서가 총 {len(chunks)}개의 청크로 분할되었습니다.")

    # 2. 각 청크별로 ChromaDB 룰북 검색 (중복 제거)
    logger.info("ChromaDB에서 조항별 유사 룰 검색(RAG)을 수행합니다...")
    retriever = get_retriever(k=3)
    unique_rules = {}
    
    for idx, chunk in enumerate(chunks):
        # 관련 룰 검색
        docs = retriever.invoke(chunk)
        for doc in docs:
            rule_id = doc.metadata.get("rule_id")
            if rule_id and rule_id not in unique_rules:
                unique_rules[rule_id] = doc
                
    # 검색된 참고 룰 데이터 텍스트 구축
    retrieved_rules_text = ""
    for r_id, doc in unique_rules.items():
        retrieved_rules_text += (
            f"룰 ID: {r_id}\n"
            f"내용:\n{doc.page_content}\n"
            f"법적 근거: {doc.metadata.get('legal_basis')}\n"
            f"근거 URL: {doc.metadata.get('source_url')}\n"
            f"설명 템플릿: {doc.metadata.get('plain_explanation_template')}\n"
            f"시나리오 템플릿: {doc.metadata.get('scenario_template')}\n"
            f"협상안 템플릿: {doc.metadata.get('negotiation_template')}\n"
            f"----------------------------------------\n"
        )
    logger.info(f"검색 매칭된 고유 룰 개수: {len(unique_rules)}개")

    # 3. LLM 분석 파이프라인 가동 (gpt-5.4-mini 모델 사용 및 구조화된 출력 지정)
    logger.info("gpt-5.4-mini 모델을 호출하여 계약서 분석을 개시합니다...")
    
    # LangChain 구조화된 출력 기능을 활용한 ChatOpenAI 객체 생성
    llm = ChatOpenAI(model="gpt-5.4-mini", temperature=0)
    structured_llm = llm.with_structured_output(AnalysisResponse)

    # 시스템 및 사용자 프로프템 템플릿 정의
    system_prompt = (
        "당신은 외주 계약서 전문 AI 분석가입니다. 비전공자 프리랜서 사용자를 위해 작동합니다.\n"
        "제공되는 계약서 전문과 RAG 검색으로 탐지된 룰북 정보를 기반으로, 계약서의 위험 조항들을 명확히 규명하여 분석 응답 포맷에 맞게 결과물을 생성해 주세요.\n\n"
        
        "계약서의 각 청크 또는 조항이 룰북의 위험 항목에 해당되는지 철저하게 살핀 뒤, 탐지된 위험 조항 리스트(clauses)를 작성합니다.\n"
        "각 clause 항목의 세부 정보 작성 시 다음 원칙을 반드시 지키세요:\n"
        "1. clause_id는 C001, C002 형태로 순차적 일련번호를 매깁니다.\n"
        "2. rule_id는 매칭되는 룰북 ID (R01~R10) 중 하나로 정확하게 지정하세요.\n"
        "3. original_text는 실제 계약서 내에서 위험의 근거가 된 문장 또는 조항 전체를 정확히 기재합니다.\n"
        "4. plain_explanation은 법률 전문 용어를 배제하고 결과론적인 형태로 알기 쉽게 풀어 씁니다. (~가 넘어갑니다, ~에 제한이 없습니다 등의 양식 사용)\n"
        "5. scenario는 반드시 '이대로 사인하면:'이라는 접두어로 시작하여 실제 발생할 법한 금전적/권리상 불이익 상황을 현실감 있게 묘사하세요.\n"
        "6. negotiation_text는 '~해주시면 감사하겠습니다.'라는 정중한 종결 문구를 포함하여 실제 협상 테이블에서 사용 가능한 대체안을 제안하세요.\n"
        "7. source 및 source_url은 해당 룰에 지정되어 있는 법적 근거나 문서 링크 정보를 그대로 활용하여 기재합니다.\n\n"
        
        "최종 결과 정렬 원칙:\n"
        "- clauses 리스트는 risk_level이 '높음'인 조항이 먼저 오고, 그 다음 '중간' 조항이 오도록 내림차순 정렬해야 합니다.\n\n"
        
        "요약 정보(summary) 작성 원칙:\n"
        "- overall_risk: 탐지된 조항 중 최고 위험도 수준을 의미합니다. '높음' 조항이 있으면 '높음', '중간'만 있으면 '중간', 없으면 '낮음'으로 표시합니다.\n"
        "- one_line: '총 N개 조항 중 위험 X개, 확인 필요 Y개가 발견되었습니다.' 양식을 엄격하게 적용하여 생성하세요.\n"
        "- high_count: 위험도 '높음'으로 분류된 조항 개수 카운트\n"
        "- medium_count: 위험도 '중간'으로 분류된 조항 개수 카운트\n"
        "- low_count: 위험도 '낮음'으로 분류된 조항 개수 카운트 (없을 경우 0)\n"
    )

    user_content = (
        f"### 계약서 전문:\n{raw_text}\n\n"
        f"### 참고용 유사 룰북 가이드 목록:\n{retrieved_rules_text}\n"
    )

    prompt = ChatPromptTemplate.from_messages([
        ("system", system_prompt),
        ("user", user_content)
    ])

    # 체인 구성 및 실행
    chain = prompt | structured_llm
    result: AnalysisResponse = chain.invoke({})

    # 4. 안전장치로서 최종 정렬 보장 및 결과 반환
    # risk_level이 '높음'인 조항을 먼저 배치하고, 그 다음 '중간', '낮음' 순으로 정렬
    logger.info("분석이 완료되었습니다. 결과 데이터를 위험 등급별로 정렬합니다.")
    
    def sort_key(c: ClauseDetail):
        if c.risk_level == "높음":
            return 0
        elif c.risk_level == "중간":
            return 1
        return 2

    result.clauses.sort(key=sort_key)
    return result
