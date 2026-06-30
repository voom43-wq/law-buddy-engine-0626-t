import os
import json
import logging
from dotenv import load_dotenv
from langchain_core.documents import Document
from langchain_openai import OpenAIEmbeddings
from langchain_chroma import Chroma

# 환경 변수 로드
load_dotenv()

# 로깅 설정
logger = logging.getLogger("law-buddy.vector_db")

# ChromaDB 영속 저장 경로 및 컬렉션명 설정 (Vercel의 Read-only 파일 시스템 대응)
if os.environ.get("VERCEL"):
    DB_DIR = "/tmp/chroma_db"
else:
    DB_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../data/chroma_db"))
RULEBOOK_JSON_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../data/03_rulebook.json"))
COLLECTION_NAME = "rulebook"

# 임베딩 모델 초기화
embeddings = OpenAIEmbeddings(model="text-embedding-3-small")


# ChromaDB를 초기화하고 룰북 데이터를 영속 인덱싱하는 함수
def initialize_vector_db():
    # ChromaDB 연결 설정
    vectorstore = Chroma(
        collection_name=COLLECTION_NAME,
        embedding_function=embeddings,
        persist_directory=DB_DIR
    )
    
    # 이미 임베딩된 룰북 데이터가 존재하는지 확인
    try:
        existing_data = vectorstore.get(limit=1)
        if existing_data and existing_data.get("ids"):
            logger.info("ChromaDB에 이미 룰북 데이터가 저장되어 있어 재색인을 생략합니다.")
            return vectorstore
    except Exception as e:
        logger.warning(f"기존 인덱스 확인 중 오류 발생 (새로 생성합니다): {e}")

    # 룰북 파일이 존재하는지 검증
    if not os.path.exists(RULEBOOK_JSON_PATH):
        raise FileNotFoundError(f"룰북 파일이 {RULEBOOK_JSON_PATH} 경로에 존재하지 않습니다.")

    # 룰북 JSON 파싱 및 문서 객체 변환
    logger.info("룰북 파일(03_rulebook.json) 파싱 및 인덱싱을 시작합니다...")
    with open(RULEBOOK_JSON_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    
    rules = data.get("rules", [])
    documents = []
    
    # 룰 목록을 순회하며 문서화
    for rule in rules:
        # 유사도 검색을 위한 탐색용 텍스트 구축
        page_content = (
            f"카테고리: {rule.get('category')}\n"
            f"위험도: {rule.get('risk_level')}\n"
            f"탐지 키워드: {', '.join(rule.get('detect_keywords', []))}\n"
            f"설명 및 설명 템플릿: {rule.get('plain_explanation_template')}"
        )
        
        # 메타데이터를 포함한 문서 객체 생성 (None 값을 빈 문자열로 치환하여 ChromaDB 타입 오류 방지)
        doc = Document(
            page_content=page_content,
            metadata={
                "rule_id": rule.get("rule_id") or "",
                "category": rule.get("category") or "",
                "risk_level": rule.get("risk_level") or "",
                "legal_basis": rule.get("legal_basis") or "",
                "source_url": rule.get("source_url") or "",
                "plain_explanation_template": rule.get("plain_explanation_template") or "",
                "scenario_template": rule.get("scenario_template") or "",
                "negotiation_template": rule.get("negotiation_template") or ""
            }
        )
        documents.append(doc)
    
    # 문서를 ChromaDB에 저장
    if documents:
        vectorstore.add_documents(documents)
        logger.info(f"룰북 데이터 {len(documents)}개가 ChromaDB에 성공적으로 임베딩 및 저장되었습니다.")
    
    return vectorstore


# ChromaDB 리트리버 객체를 반환하는 함수
def get_retriever(k: int = 3):
    # 인덱스 초기화 및 저장소 객체 획득
    vectorstore = initialize_vector_db()
    
    # 상위 k개 유사 문서를 반환하는 리트리버 반환
    return vectorstore.as_retriever(search_kwargs={"k": k})
