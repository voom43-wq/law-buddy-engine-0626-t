import fitz  # PyMuPDF 라이브러리
import logging

# 로깅 설정
logger = logging.getLogger("law-buddy.pdf_parser")


# 업로드된 PDF 파일 바이트를 입력받아 내부의 원본 텍스트를 추출하는 함수
def extract_text_from_pdf(pdf_bytes: bytes) -> str:
    # PDF 문서 객체를 바이너리 스트림 형태로 오픈
    try:
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        text_list = []
        
        # 각 페이지를 순회하며 텍스트 추출
        for page_num in range(len(doc)):
            page = doc.load_page(page_num)
            text_list.append(page.get_text())
            
        # 모든 페이지의 텍스트를 하나의 문자열로 결합
        full_text = "\n".join(text_list)
        return full_text.strip()
        
    except Exception as e:
        logger.error(f"PDF 텍스트 추출 오류 발생: {e}")
        raise ValueError("PDF 파일을 파싱하는 도중 에러가 발생했습니다.")
