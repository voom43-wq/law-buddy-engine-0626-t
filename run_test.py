import os
import json
import logging
from app.services.analyzer import analyze_contract_text

# 로깅 설정 (분석 중 로그를 자세히 보기 위함)
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("test-runner")

# 수동으로 RAG 및 LLM 파이프라인을 실행하는 메인 스크립트
def run():
    input_path = "data/02_pipeline_input.json"
    output_path = "data/output_result_actual.json"
    
    if not os.path.exists(input_path):
        print(f"오류: 입력 파일({input_path})이 없습니다.")
        return
        
    print(f"입력 데이터 파일({input_path})을 읽어옵니다...")
    with open(input_path, "r", encoding="utf-8") as f:
        input_data = json.load(f)
        
    contract_text = input_data.get("raw_text", "")
    print(f"계약서 전문 크기: {len(contract_text)}자")
    
    print("\n--- 분석 파이프라인 시작 (OpenAI Embeddings & GPT-5.4-mini 호출) ---")
    try:
        # 분석 실행
        response = analyze_contract_text(contract_text)
        
        # 결과를 예쁘게 포맷팅된 JSON 딕셔너리로 변환
        result_dict = response.model_dump()
        
        print("\n--- 분석 완료! 결과 요약 ---")
        print(f"상태: {result_dict.get('analysis_status')}")
        summary = result_dict.get("summary", {})
        print(f"종합 위험도: {summary.get('overall_risk')}")
        print(f"한 줄 요약: {summary.get('one_line')}")
        print(f"위험 조항 개수 (높음/중간): {summary.get('high_count')}개 / {summary.get('medium_count')}개")
        
        print(f"\n실제 상세 탐지된 조항 개수: {len(result_dict.get('clauses', []))}개")
        for clause in result_dict.get("clauses", []):
            print(f"- [{clause.get('risk_level')}] Category: {clause.get('category')} / Rule: {clause.get('rule_id')} / ID: {clause.get('clause_id')}")
            print(f"  원문: {clause.get('original_text')[:60]}...")
            print(f"  쉬운설명: {clause.get('plain_explanation')}")
            print(f"  시나리오: {clause.get('scenario')}")
            print(f"  협상문구: {clause.get('negotiation_text')}")
            print("  " + "-"*50)
            
        # 결과를 실제 파일로 기록
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(result_dict, f, ensure_ascii=False, indent=2)
        print(f"\n상세 분석 결과가 {output_path} 파일에 영속 저장되었습니다.")
        
    except Exception as e:
        print(f"분석 도중 치명적 오류 발생: {e}")
        logger.exception("실패 디테일:")

if __name__ == "__main__":
    run()
