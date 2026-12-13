"""Reproduce the audited v2 protocol without overwriting v1 artifacts.

Run from repository root: .venv/bin/python scripts/v2_benchmark.py
Parameters and comparisons are fixed before test execution; no test tuning.
"""
import json
from pathlib import Path
import pandas as pd
from app.data import generate_catalog, generate_evaluation, save_jsonl
from app.models import Settings, SearchRequest
from app.pipeline import Engine
from app.splitting import strict_split, audit_splits
from benchmark.runner import run


def main():
    out=Path('reports/v2');out.mkdir(parents=True,exist_ok=True)
    data=Path('datasets/v2');data.mkdir(parents=True,exist_ok=True)
    tables=generate_catalog(500,42)
    diagnostic=generate_evaluation(tables,1050,42)
    strict=strict_split(diagnostic,tables)
    save_jsonl(data/'catalog-small.jsonl',tables)
    save_jsonl(data/'evaluation-diagnostic.jsonl',diagnostic)
    save_jsonl(data/'evaluation-strict.jsonl',strict)
    audits={'strict':audit_splits(strict,tables),'diagnostic':audit_splits(diagnostic,tables)}
    (out/'split_audit.json').write_text(json.dumps(audits,ensure_ascii=False,indent=2))
    settings=Settings(cache_enabled=False)
    specs=[{'name':s+'@'+str(k),'strategy':s,'top_k':k,'flags':{}}
           for s,k in [('reranker',20),('reranker',50),('reranker',100),('rewrite',20),('full',20)]]
    specs += [{'name':'without_'+f,'strategy':'full','top_k':20,'flags':{f:False}}
              for f in ['preserve_interpretations','coverage']]
    protocol={'version':'synthetic-finance-v2-strict','seed':42,'settings':settings.model_dump(),
              'specs':specs,'selection':'Fixed defaults; no v2 test-driven tuning',
              'limitations':['Only three independent template families in strict test',
                             'Strict test omits training/validation question types',
                             'CPU TF-IDF and heuristic reranker; byte-based token estimate',
                             'No real LLM or SQL accuracy evaluation']}
    (out/'protocol.json').write_text(json.dumps(protocol,ensure_ascii=False,indent=2))
    engine=Engine(tables,settings);engine.prepare()
    try:
        for name,rows in [('strict',strict),('diagnostic',diagnostic)]:
            run(engine,rows,out/name,specs)
        failures=[]
        for protocol_name,queries in [('strict',strict),('diagnostic',diagnostic)]:
            for q in queries:
                if q.split!='test' or not q.is_ambiguous:continue
                result=engine.search(SearchRequest(query=q.current_query,conversation_history=q.conversation_history))
                pool=set(next(s['table_ids'] for s in result['stage_metrics'] if s['stage']=='rerank'))
                selected={t['table_id'] for t in result['selected_tables']}
                for interpretation in q.acceptable_interpretations:
                    sets=[set(ids) for ids in interpretation['table_sets']]
                    if any(ids<=selected for ids in sets):continue
                    failures.append({'protocol':protocol_name,'query_id':q.query_id,
                                     'cause':'selection_or_budget' if any(ids<=pool for ids in sets) else 'missing_from_reranked_pool',
                                     'interpretation':interpretation,
                                     'preservation':result['interpretation_preservation']})
        (out/'interpretation_failures.json').write_text(json.dumps(failures,ensure_ascii=False,indent=2))
    finally:
        engine.retriever.executor.shutdown()
    sections=['# v2: 분할 감사와 해석 보존 검증',
              '기존 v1 결과를 보존한 별도 실험이다. 기본 파라미터와 7개 비교 구성을 시험 실행 전에 protocol.json에 기록했으며, v2 시험 결과로 튜닝하지 않았다.',
              '## 평가 범위',
              f"엄격 분리 감사 통과: {audits['strict']['passed']}. 분할별 문항 수: {audits['strict']['counts']}. 참조 테이블 계열, 의미 템플릿 계열, 정규화된 현재 질문의 중복을 각각 검사했다.",
              '엄격 시험은 후속 질문·업무 모호성·차원 조인의 3개 독립 템플릿 계열만 포함한다. 426개 문항을 426개 독립 표본으로 해석하면 안 된다. 전체 유형 진단은 기존 20개 유형을 포함하지만 템플릿 분리 평가가 아니다.',
              '## 변경 사항',
              '- 모호한 질문은 검색된 해석마다 최소 메타데이터를 먼저 배정한다. 전부 담을 수 없으면 일부만 남기지 않고 명시적 예산 초과 상태와 재질문을 반환한다.',
              '- 여러 업무 태그가 달린 통합 테이블을 개별 업무의 집계 근거로 간주하지 않는다. 비교 질문은 업무별 원천을 유지한다.',
              '- 감사는 사용자가 붙인 그룹 이름 대신 질문 유형 계열과 실제 참조 테이블 계열을 확인한다.',
              '## 측정 결과']
    cols=['experiment','queries','recall','candidate_count','interpretation_coverage','latency_ms']
    for name in ['strict','diagnostic']:
        df=pd.read_csv(out/name/'benchmark_summary.csv')
        chosen=[c for c in cols if c in df]
        table=df[chosen].round(4)
        markdown='| '+' | '.join(chosen)+' |\n| '+' | '.join(['---']*len(chosen))+' |\n'
        markdown+='\n'.join('| '+' | '.join(str(v) for v in row)+' |' for row in table.itertuples(index=False,name=None))
        full=df.set_index('experiment').loc['full@20']
        control=df.set_index('experiment').loc['without_preserve_interpretations']
        sections += [f'### {name}',markdown,
                     f"해석 예약 단독 비교: 커버리지 {control.interpretation_coverage:.2%} → {full.interpretation_coverage:.2%}, 평균 후보 {control.candidate_count:.2f} → {full.candidate_count:.2f}. 비모호한 정답 가능 질문의 Recall은 {full.recall:.2%}."]
    counts={name:{cause:sum(f['protocol']==name and f['cause']==cause for f in failures)
                  for cause in ['missing_from_reranked_pool','selection_or_budget']}
            for name in ['strict','diagnostic']}
    sections += ['## 누락 해석의 원인',
                 '문항 수가 아닌 누락된 해석 수를 집계했다. rerank 풀에 정답 해석 후보가 없던 경우와 이후 선택/예산 단계에서 빠진 경우를 구분했다.',
                 '```json\n'+json.dumps(counts,ensure_ascii=False,indent=2)+'\n```',
                 '상세 사례는 interpretation_failures.json에 저장했다. 해석 예약만으로 검색 풀의 누락은 복구할 수 없다. 이 결과를 보고 v2 설정을 추가 튜닝하지 않았다.']
    sections += ['## 해석 한계',
                 '실제 임베딩·cross-encoder·LLM·SQL 정확도는 NOT RUN이다. 토큰 값은 실제 모델 토크나이저가 아닌 UTF-8 바이트 추정이다. 해석 보존은 검색 풀에서 찾은 해석에 한정되며 카탈로그 전체의 해석 완전성을 보장하지 않는다. 500개 합성 테이블에서 수행했으며 이전 30,000개 결과는 이 수정 버전을 검증하지 않는다.',
                 '전체 유형 진단은 사후 개선 효과의 회귀 검사이며 독립적인 일반화 증거가 아니다. 새 의미 필터는 명시적인 업무·데이터 유형 규칙을 사용한다. 실데이터 검증이 필요하다.']
    (out/'report.md').write_text('\n\n'.join(sections)+'\n')
    print('Saved reports/v2/report.md',flush=True)

if __name__=='__main__':main()
