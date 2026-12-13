import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import pandas as pd

def report(folder='reports'):
    p=Path(folder);df=pd.read_csv(p/'benchmark_summary.csv');manifest=json.loads((p/'manifest.json').read_text());lookup=df.set_index('experiment')
    plots=[('candidate_count','recall','recall_vs_candidates.png'),('tokens','recall','recall_vs_tokens.png'),('candidate_count','recall','pareto_frontier.png'),('ambiguity_recall','ambiguity_precision','ambiguity_analysis.png'),('candidate_count','domain_recall','domain_coverage.png')]
    plt.rcParams.update({'font.size':10})
    for x,y,name in plots:
        fig,ax=plt.subplots(figsize=(10,6));ax.scatter(df[x],df[y],alpha=.7)
        for key in ['hybrid@20','reranker@100','full@20','rewrite@20','adaptive@20','dynamic_mmr@20']:
            if key in lookup.index:
                row=lookup.loc[key];ax.annotate(key,(row[x],row[y]),xytext=(5,5),textcoords='offset points',fontsize=8)
        if name=='pareto_frontier.png':
            frontier=pd.read_csv(p/'pareto_frontier.csv').sort_values(x);ax.plot(frontier[x],frontier[y],color='tab:orange')
        ax.set(xlabel=x,ylabel=y,title='Synthetic CPU / TF-IDF + heuristic reranker');ax.grid(alpha=.2);fig.tight_layout();fig.savefig(p/name,dpi=150);plt.close(fig)
    fig,ax=plt.subplots(figsize=(11,6));sample=df[~df.experiment.str.startswith('without_')];ax.barh(sample.experiment,sample.candidate_count);ax.set_xlabel('Mean actual returned tables');fig.tight_layout();fig.savefig(p/'candidate_reduction.png',dpi=150);plt.close(fig)
    selection=p/'selected_baseline.json';base_name=json.loads(selection.read_text())['experiment'] if selection.exists() else 'reranker@100'
    b=lookup.loc[base_name];full=lookup.loc['full@20'];reduction=1-full.candidate_count/b.candidate_count;token_reduction=1-full.metadata_tokens/b.metadata_tokens;delta=full.recall-b.recall
    table=df[['experiment','recall','valid_set_success','candidate_count','tokens','latency_ms_p95','interpretation_coverage']].round(4).to_csv(index=False)
    by=pd.read_csv(p/'by_question_type.csv');fail=by[by.experiment.eq('full@20')].sort_values('recall').head(8)
    paired=pd.read_csv(p/'paired_bootstrap.csv')
    def metric(name, key='recall'):
        return float(lookup.loc[name,key]) if name in lookup.index else float('nan')
    def typed(name, kind, key='valid_set_success'):
        row=by[(by.experiment==name)&(by.question_type==kind)]
        return float(row.iloc[0][key]) if len(row) else float('nan')
    stage=pd.read_csv(p/'stage_metrics.csv')
    routed=stage[stage.experiment=='hierarchical@20'].pivot(index='query_id',columns='stage',values='recall')
    routing_loss=float((routed['hierarchical']<routed['retrieval']).mean())
    text=f'''# CDASR 합성 연구 PoC 실행 보고서

## 결론과 실행 범위

{manifest['catalog_count']}개 테이블, 전체 평가 1,050문항 중 테스트 {manifest['query_count']}문항. {len(df)}개 설정을 실행했다.
실행은 **TF-IDF fallback + heuristic reranker**다. 실제 multilingual embedding/Cross-Encoder/LLM 성능으로 해석하면 안 된다.
검증 세트로 선택한 고정 K surrogate baseline은 **{base_name}**다. 기준 설정 파일이 없으면 @100을 보수적인 사전 기준으로 사용한다.

- Baseline Table Recall: **{b.recall:.4f}**, Full: **{full.recall:.4f}**, 차이 **{delta*100:+.2f}%p**.
- 전체 유효 정답 집합 성공률: baseline **{b.valid_set_success:.4f}**, Full **{full.valid_set_success:.4f}**.
- 평균 후보 수: **{b.candidate_count:.2f} → {full.candidate_count:.2f}**, 감소율 **{reduction:.1%}**.
- metadata 비용 감소율: **{token_reduction:.1%}**. 토큰 측정 방식은 `{manifest['token_mode']}`로 실제 tokenizer 측정이 아니다.
- Recall 손실 1%p 이내: **{'PASS' if delta>=-.01 else 'FAIL'}**. 후보 50% 감소: **{'PASS' if reduction>=.5 else 'FAIL'}**. metadata 비용 50% 감소: **{'PASS' if token_reduction>=.5 else 'FAIL'}**.

위 목표는 합성 surrogate 조건에서만 판정한다. 운영 적용 성공을 의미하지 않는다.

## 문제와 가설

공통 금융 업무 용어로 수천 개 후보가 검색될 때 정답 전체 집합을 유지하며 LLM 컨텍스트를 줄이는 문제다. 관련성, 해석 다양성, JOIN 연결성, granularity, 중복 거래 범위를 함께 고려한다. Full이 항상 최선이라는 가정 없이 모듈을 하나씩 제거한다.

## 데이터와 평가 방법

seed={manifest['settings']['seed']}, 데이터 버전 {manifest['dataset_version']}. 가온/누리/다온 사업부의 분리된 테이블 계열을 train/validation/test에 배정한다. 20개 질의 유형에 기간·도메인·표현 변형을 적용했다. 실제 개인정보는 없다.
**제약:** template_group 식별자는 split별로 분리했지만 의미적 생성 패턴을 공유한다. 따라서 엄격한 paraphrase/template leakage 방지 요건은 부분 충족이며 실세계 일반화 평가가 아니다. 1,050개 문항을 1,050개의 독립 의도라고 간주하지 않는다. 깨끗한 정답 테이블과 낮은 품질의 distractor가 구분되어 인증·상태 휴리스틱에 유리한 편향도 존재한다.

명확하고 답변 가능한 질문만 Table Recall에 포함한다. 대체 정답은 가장 많이 회수한 유효 집합 기준 Recall과 어떤 완전한 집합이라도 포함하는 valid_set_success를 분리한다. 모호한 질문은 해석별 전체 집합 회수율로 평가하며 임의 정답을 만들지 않는다. unanswerable은 별도 정확도로 측정한다. 모든 본 실험은 public 권한 조건이며 전체 권한 검색과 동일하다고 주장하지 않는다.

## 아키텍처와 알고리즘

`docs/architecture.md`, `docs/research.md`, `docs/metrics.md` 참조. 원 질의/문맥 → hybrid/multi-path → soft group routing → reranking → ambiguity → MMR → adaptive cutoff → 검증된 FK 확장 → greedy semantic cover → prompt budget.
표준 BM25, RRF, MMR 외 결합은 Inspired Implementation / Proposed Method다. UTF-8 byte 수의 보수적 비용 추정치는 실제 tokenizer가 아니다. Level 1로 내려간 테이블에는 JOIN/집계 규칙이 부족할 수 있으므로 실제 SQL 생성 전에 상세 스키마를 다시 로드해야 한다.

## 실험 환경

- Python {manifest['python']}; {manifest['platform']}; {manifest['machine']}.
- Index build {manifest['index_build_seconds']:.3f}s; sparse TF-IDF 저장 배열 {manifest['index_bytes']} bytes (전체 프로세스/전체 index 크기 아님).
- 프로세스 누적 peak RSS {manifest.get('peak_process_rss_bytes',0)} bytes. 모델 로딩 비용과 warm search를 혼동하지 않는다.
- 패키지 버전·설정·dataset/code fingerprint는 manifest.json, requirements.lock에 저장.

## Baseline 비교

```csv
{table}```

## 질문 유형별 실패

Full 중 낮은 Recall 유형:

```csv
{fail[['question_type','recall','valid_set_success','candidate_count']].to_csv(index=False)}```

failure_cases.jsonl에는 누락/추가 후보, 추론된 domain, 단계별 Recall이 있다. 단계 Recall 하락을 따라 초기 검색 누락, reranking 절단, adaptive cutoff, semantic cover의 대체 테이블 오선택, budget 제거를 구별할 수 있다.

## Ablation / robustness / 지연

ablation_results.csv의 without_*는 한 모듈씩 비활성화한 실측이다. metadata_enrichment ablation은 text 표현 변경도 동반하므로 완전히 통제된 enrichment-only 효과가 아니다. robustness_results.csv가 있으면 9개 조건의 부분 표본 실측이며 각 하위 manifest의 질문 수를 확인해야 한다. latency_results.csv는 concurrency 1/10/50과 cache on/off 실측이다. 없는 파일은 NOT RUN이다.

## 통계

paired_bootstrap.csv는 동일 질의를 정렬하여 recall 차이를 template group 단위로 1,000회 bootstrap한 CI다. 사전 보수적 비교 기준은 reranker@100이다. 단일 사업부 test family이고 독립 template 다양성도 제한적이므로 CI가 실제 금융 질의 모집단의 불확실성을 나타내지는 않는다. 작은 차이만으로 유의미한 개선을 주장하지 않는다. 복수 seed 실험은 reports/seeds 아래 존재하는 실행만 인정한다.

## 14개 연구 질문에 대한 판정

1. 적은 후보로 정답 회수: Full 평균 {full.candidate_count:.2f}개, Recall {full.recall:.4f}. 후보/Recall 목표 {'충족' if delta>=-.01 and reduction>=.5 else '미충족'}(현재 surrogate 조건).
2. 다양성: 모호한 질문 Interpretation Coverage가 baseline {b.interpretation_coverage:.4f} → Full {full.interpretation_coverage:.4f}로 감소했다. **해석 커버리지 개선 목표 FAIL**. 압축 과정에서 대안 해석이 손실되므로 Full을 전면 적용하지 않는다.
3. 문맥: reranker@20 Recall {metric('reranker@20'):.4f} → rewrite@20 {metric('rewrite@20'):.4f}; multi-turn 집합 성공률 {metric('reranker@20','multi_turn_accuracy'):.4f} → {metric('rewrite@20','multi_turn_accuracy'):.4f}. 합성 대화의 영향은 크지만 실제 사용자 대화로 일반화할 수 없다.
4. Dynamic MMR: Fixed Recall {metric('fixed_mmr@20'):.4f}, Dynamic {metric('dynamic_mmr@20'):.4f}. Full에서 dynamic MMR 제거 시 {metric('without_dynamic_mmr'):.4f}. 이 실험에서는 복잡도를 정당화할 개선 근거가 없다.
5. Adaptive-K: reranker@20 후보 {metric('reranker@20','candidate_count'):.2f}/Recall {metric('reranker@20'):.4f}, adaptive 후보 {metric('adaptive@20','candidate_count'):.2f}/Recall {metric('adaptive@20'):.4f}. 작은 K에는 회수율 손실이 있다.
6. Hierarchy: 실행한 soft routing에서 retrieval→hierarchical 단계 Recall 감소 문항 비율 {routing_loss:.2%}. domain 자체 탈락 확률과는 다르다. Full에서 hierarchy 제거 Recall {metric('without_hierarchical'):.4f}, p95 {metric('without_hierarchical','latency_ms_p95'):.2f}ms. Hard routing 전체 평가 NOT RUN.
7. Graph: multi_table valid-set success {typed('reranker@20','multi_table'):.4f} → {typed('graph@20','multi_table'):.4f}. Full에서 graph 제거는 {typed('without_graph','multi_table'):.4f}로 동일/상이 여부를 CSV에서 확인한다. Full의 다른 검색 경로가 이미 차원을 회수하면 graph 이득이 사라질 수 있다.
8. Semantic coverage: Full Recall {full.recall:.4f}, without_coverage {metric('without_coverage'):.4f}. 후보는 {full.candidate_count:.2f} → {metric('without_coverage','candidate_count'):.2f}. Greedy coverage가 거래 업무 범위를 혼동하여 정답을 제거하는 실패가 있으므로 기본 운영 선택기로 권하지 않는다.
9. Clarification: Full ambiguity precision {full.ambiguity_precision:.4f}, recall {full.ambiguity_recall:.4f}, false clarification {full.false_clarification:.4f}. 사용자 답변의 실제 정보 효용은 미측정이며 규칙에 맞춰 생성된 데이터라는 한계가 크다.
10. 토큰: 추정 비용은 감소 여부를 측정했으나 실제 LLM tokenizer/호출 비용은 NOT RUN.
11. 추가 연산 비용: reranker@20 p95 {metric('reranker@20','latency_ms_p95'):.2f}ms, rewrite@20 {metric('rewrite@20','latency_ms_p95'):.2f}ms, Full {full.latency_ms_p95:.2f}ms. Full의 복잡성이 항상 정당화되지 않는다. 측정 중 다른 실험 프로세스도 실행되어 절대 지연값에는 자원 경합 영향이 있다.
12. Full vs simple: rewrite@20 Recall {metric('rewrite@20'):.4f}가 Full {full.recall:.4f}보다 높다. Full은 비용을 크게 줄이지만 정확도/해석 커버리지 trade-off가 있어 전체 모듈 결합을 최선이라고 결론내릴 수 없다.
13. 실패 유형: 위 질문 유형별 표와 failure_cases.jsonl 참조.
14. 금융권 적용: 인증/정책 엔진, 신뢰 가능한 data contracts·overlap/dedup 규칙, 기간별 유효 범위, 실제 schema·질의의 수작업 라벨, 한국어 embedding/reranker calibration, 권한 변경 시 cache invalidation, 외부 전송 정책 및 SQL read-only 검증이 추가로 필요하다.

## 권장 조합과 다음 단계

이 실행에서는 **Hybrid + 문맥 재작성 + reranker**를 우선 권장한다. Full에서 **semantic coverage 제거**는 후보 {metric('without_coverage','candidate_count'):.2f}개/Recall {metric('without_coverage'):.4f}로 더 나은 회수율을 보였지만 모호 해석 보존 문제는 남는다. 이를 후속 검증 대상으로 삼고, multi-table 질의에 FK 확장을 적용한다. Adaptive-K와 metadata packing은 검증 세트에서 recall 제약을 통과하는 경우에만 적용한다. ambiguity일 때는 해석별 후보를 보존하고 clarification을 요청한다. Full의 실패가 확인된 유형에 일괄 semantic cover를 적용하지 않는다. Pareto frontier는 recall/후보 수의 2차원 경험적 frontier이며 α/β를 포함한 최적화 솔버가 아니다.

실모델, 실제 tokenizer, OpenSearch 서비스 연동, 외부 LLM clarification/rewrite, SQL execution accuracy는 **NOT RUN/SKIPPED**. 실제로 실행하지 않은 결과를 생성하지 않았다. 구성·adapter 코드가 있다는 사실은 운영 검증을 뜻하지 않는다.
'''
    for name, title, columns in [
        ('scale_results.csv','데이터 규모별 실측 (각 60 test 질문)',['catalog_count','experiment','recall','candidate_count','tokens','latency_ms_p95']),
        ('ablation_results.csv','모듈 제거 실측 (각 350 test 질문)',['experiment','recall','candidate_count','interpretation_coverage','latency_ms_p95']),
        ('robustness_results.csv','메타데이터 손상 실측 (각 60 test 질문)',['condition','recall','candidate_count','interpretation_coverage']),
        ('latency_results.csv','동시성 실측 (각 50 requests)',['cache','concurrency','p50_ms','p95_ms','throughput']),
        ('multi_seed_results.csv','추가 seed 실측 (각 60 test 질문)',['seed','experiment','recall','candidate_count'])]:
        source=p/name
        if source.exists():
            frame=pd.read_csv(source)
            text+='\n## '+title+'\n\n```csv\n'+frame[columns].round(4).to_csv(index=False)+'```\n'
    exploratory=p/'exploratory/test/benchmark_summary.csv'
    if exploratory.exists():
        frame=pd.read_csv(exploratory)
        text+='\n## 사후 탐색: 단순 조합\n\n주 실험의 테스트 결과를 본 뒤 설계한 비교이므로 새로운 held-out 증거가 아니다. 별도 validation/test 실행은 재현 가능성을 위한 것이며 사후 선택 편향을 제거하지 않는다.\n\n```csv\n'+frame[['experiment','recall','candidate_count','interpretation_coverage','latency_ms_p95']].round(4).to_csv(index=False)+'```\n'
    (p/'final_report.md').write_text(text)
    (p/'failure_analysis.md').write_text('# 실패 분석\n\n'+fail[['question_type','recall','valid_set_success','candidate_count']].to_csv(index=False)+'\n\n상세 사례와 손실 단계: failure_cases.jsonl / stage_metrics.csv. 정답 라벨은 평가시에만 사용한다.\n')
    print(p/'final_report.md')
