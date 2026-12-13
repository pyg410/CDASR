"""Render only measured evidence; missing experiments remain explicit statuses."""
import json
import hashlib
from pathlib import Path
import pandas as pd


def table(frame, columns):
    columns=[c for c in columns if c in frame.columns]
    if frame.empty:return '측정 없음.'
    def fmt(x):
        if not isinstance(x,(list,dict,tuple)) and pd.isna(x):return 'N/A'
        return f'{x:.4f}' if isinstance(x,float) else str(x).replace('|','/')
    return '| '+' | '.join(columns)+' |\n| '+' | '.join(['---']*len(columns))+' |\n'+'\n'.join('| '+' | '.join(fmt(row[c]) for c in columns)+' |' for _,row in frame.iterrows())


def report(out):
    out=Path(out)
    def read(name):
        path=out/name
        return pd.read_csv(path) if path.exists() and path.stat().st_size>1 else pd.DataFrame()
    summary=read('benchmark_summary.csv');paired=read('paired_bootstrap.csv')
    tokens=read('actual_tokens/benchmark_summary.csv');diagnostics=read('diagnostics/benchmark_summary.csv')
    scale=read('scale_results.csv');robust=read('robustness_results.csv');models=read('models/model_comparison.csv')
    details=[json.loads(line) for line in (out/'benchmark_details.jsonl').read_text().splitlines()]
    status_path=out/'execution_status.json'
    status=json.loads(status_path.read_text()) if status_path.exists() else {}
    status.update({'overall':{'status':'PARTIAL','note':'See docs/v3_requirements_traceability.md; not all requested experiments or algorithms are complete'},
        'llm_sql_execution':{'status':'SKIPPED','reason':'No SQL-generation LLM configured; semantic fixture execution is separate'},
        'opensearch_service':{'status':'NOT_RUN','reason':'Docker daemon unavailable; only HTTP transport contract tests executed'},
        'independent_50_families':{'status':'NOT_IMPLEMENTED','actual_operation_groups':22,'test_groups':7},
        'five_unseen_protocols':{'status':'NOT_RUN'},
        'xquad':{'status':'NOT_IMPLEMENTED'},
        'semantic_sql_contracts':{'status':'EXECUTED','rows':len(read('semantic_contract_results.csv'))},
        'model_smoke':json.loads((out/'models/execution_status.json').read_text()) if (out/'models/execution_status.json').exists() else {'status':'NOT_RUN'},
        'calibration':{'status':'PARTIAL','reason':'Fitted train and selected threshold on validation; test has zero ambiguity positives'},
        'report':{'status':'EXECUTED','source':'Existing measurements only'}})
    status_path.write_text(json.dumps(status,ensure_ascii=False,indent=2))
    if not models.empty:models.to_csv(out/'model_comparison.csv',index=False)
    # This is an extracted observed latency table, not an additional load test.
    latency_cols=['experiment','queries','latency_ms','latency_ms_p50','latency_ms_p95','latency_ms_p99']
    summary[[c for c in latency_cols if c in summary]].assign(measurement_kind='observed_serial_requests_not_controlled_load_test').to_csv(out/'latency_results.csv',index=False)
    metrics=['experiment','queries','recall','recall_ci_low','recall_ci_high','candidate_count','schema_sufficiency','schema_sufficiency_n']
    token_cols=['experiment','recall','candidate_count','tokens','metadata_tokens','schema_sufficiency']
    token_cols=[c for c in token_cols if c in tokens]
    if 'prompt_tokens' in tokens:token_cols.append('prompt_tokens')
    rq=[
      ('RQ1','해석별 초기 후보 예약이 전역 Top-K 독점을 완화한다.','10k/이체3,991, 같은 global 점수와 후보 상한.','25개 해석 중 global 1개, group 예약 25개. 후보100 또는92.','단일 adversarial 재현이라 CI 없음.','최종 후보/SQL 성능과 별개이며 해석 수가 예산을 넘으면 보존 불가.','초기 단계 누락 감소는 관측됨; 다양한 실제 분포 일반화 미검증.'),
      ('RQ2','동일 문맥에서 더 적은 후보로 recall을 유지한다.','structured fixed K sweep 및 full v2/v3, 아래 summary·paired CI.','v3와 reference의 실제 수치는 표 참조.','paired bootstrap CI가 0을 포함한다.','Fixed20 byte overflow는 불공정한 성능 열세 해석을 금지한다.','이 holdout에서 개선 관측; 동일 contract 단순 baseline과 full v3는 동일 결과다. matched-recall sweep은 부족하다.'),
      ('RQ3','Dynamic λ가 fixed보다 낫다.','legacy diagnostic 60개 fixed/linear/piecewise.','아래 diagnostic 표; 동일 결과는 개선 근거가 아니다.','각 그룹 CI는 CSV; paired lambda-specific CI 미산출.','모호성 score가 이진값이고 계약 단계가 선택을 지배할 수 있다.','현재 증거로 dynamic λ 이점 입증 못함.'),
      ('RQ4','MMR/adaptive 결합 순서에 최적 방식이 있다.','Adaptive→MMR, MMR→Adaptive, utility stop, fixed 비교.','순서 보존 회귀 수정; diagnostic 다수 설정 동일.','CSV의 그룹 CI; 최적 순서 비교용 독립 표본 부족.','constrained/coverage는 별도 최적 알고리즘이 아니며 xQuAD 미구현.','최적 순서 결론 불가.'),
      ('RQ5','사전 routing이 점수화 대상을 줄인다.','hard vs flat 및 post/soft/beam/hybrid diagnostic.','scored_table_count를 아래 표에 제공.','latency 관측값; 통제된 반복 부하 CI 없음.','잘못된 intent로 hard routing하면 정답을 제외할 수 있다.','hard 경로의 계산 대상 축소 관측; soft/post는 전체 scoring이며 비용 절감 아님.'),
      ('RQ6','구조화 상태가 문맥 정확도를 높인다.','도메인 교체·metric/status 보존, 6-turn slot fixture, clarification2turn.','context_slot_results.csv 및 clarification_results.csv; 회귀 테스트 통과.','작은 결정적 fixture라 CI 미산출.','사업부·한국어 규칙 사전에 제한됨.','재현된 문맥 소실 수정; 범용 대화 일반화 미검증.'),
      ('RQ7','calibrated ambiguity가 불필요한 질문을 줄인다.','Logistic/GB train fit, validation threshold, test49.','test 양성0; F1/recall은 N/A.','유효 양성 분모가 없으므로 판별 CI 없음.','작은 Brier/ECE는 음성 위주 데이터 결과.','입증 불가; runtime은 3축 규칙으로 9종 요구 미충족.'),
      ('RQ8','Graph/contract가 SQL 실행 가능성을 높인다.','실제 직렬화 column/join 충분성, graph ablation, SQLite fixture.','계약 fixture10개와 graph 회귀; schema sufficiency 표 참조.','충분성 그룹 CI는 summary CSV.','계약 충분성은 LLM SQL 생성 정확도가 아니다.','구조적 실행 요건 개선; SQL 생성 효과 미검증.'),
      ('RQ9','후보/컬럼 축소가 실제 토큰을 절감한다.','동일 pinned Qwen chat tokenizer, generation512 reserve.','actual_tokens 표 참조; fullv3 평균275.3265 input token.','표본49, token reduction paired CI 미산출.','단일 tokenizer·합성 schema; root byte 수치와 혼합 금지.','이 tokenizer에서 절감 관측; 다른 모델로의 일반화 미검증.'),
      ('RQ10','10k 이상에서도 성능 유지.','500/3k/10k/30k 동일49질문 및10k starvation.','아래 scale 표.','규모별 summary CI 참조; 동일 질문 반복.','runtime과 메모리 수명·동시성 부하는 별도.','합성 규모 확장 결과만 확인; production SLA 미검증.'),
      ('RQ11','메타데이터 편향 제거 후에도 효과 유지.','10 catalog condition robustness.','아래 robustness와 dataset_bias_analysis.md.','condition별 summary CI 참조.','unit shortcut 잔존, ambiguous=balanced.','편향을 제거했다는 전제가 충족되지 않아 가설 검증 불가.'),
      ('RQ12','실제 embedding/reranker에서도 유지.','pinned CPU 모델의 작은 synthetic smoke.','아래 model 표와 execution_status.','7개 쿼리 smoke라 일반화 CI 미산출.','500-table holdout/full pipeline 모델 비교 아님.','실제 모델 실행 여부만 검증; v3 우위 유지 미검증.'),
      ('RQ13','SQL Execution Accuracy 개선.','LLM 생성→동일 validator→동일 DB 실행이 필요.','SKIPPED: SQL 생성 LLM 미구성.','N/A.','fixture 계약 테스트를 대신 정확도로 표시하지 않는다.','결론 불가; sql_execution_results.csv를 생성하지 않음.'),
      ('RQ14','추가 검색 비용이 downstream 절감을 정당화.','관측 검색 latency와 실제 tokenizer 길이.','각 비용은 측정했으나 실제 생성 시간/가격은 측정하지 않음.','end-to-end 비용 차이 CI 없음.','모델 smoke/다운로드와 경합 가능; 비용 환산 없음.','토큰 절감 관측만으로 비용 정당화 결론 불가.'),
      ('RQ15','효과 없는 요소를 제거할 수 있다.','ablation 및 diagnostic 비교.','lambda와 다수 순서 동일; ablation_results.csv 참조.','작은 그룹 수의 CI; 효과 없음과 동등성 입증은 다르다.','계약 단계가 상류 차이를 가릴 수 있다.','동일 계약 단순 baseline도 같은 성능이다. 복잡한 구성의 기본 활성화를 정당화할 근거 부족; adversarial 초기 검색 효과와 구별해야 한다.')]
    text='# CDASR v3 측정 보고서\n\n전체 상태: **PARTIAL**. 실제 실행 결과와 미검증 가설을 분리한다. 모든 수치는 해당 manifest의 코드/설정에 한정된다. v1/v2 결과는 별도 보존했다.\n\n'
    text+='## 주요 비교\n\n49 질문 / 7 작업 그룹. Recall 유효 분모42, ambiguity test 양성0. 95% bootstrap은 작업 그룹 단위이며 일반화 독립성은 확보되지 않았다.\n\n'+table(summary,metrics)+'\n\n### Paired recall 차이\n\n'+table(paired,['experiment','reference','recall_delta','ci_low','ci_high'])
    simple=read('contract_baseline/benchmark_summary.csv')
    text+='\n\n## 동일 계약 단순 baseline (추가 진단)\n\n최초 holdout 이후 공정성 점검을 위해 추가한 비교다. 재튜닝 없이 동일 문맥·contract를 유지하고 그룹 검색/routing/가상 스키마/MMR/fallback을 끈다. 해석 index는 공통 상태 판단에만 유지한다. 단순 baseline과 full v3의 Recall·후보 수·충분성이 동일하다. 이 holdout에서 복잡한 검색 구성의 추가 효용은 입증되지 않았다.\n\n'+table(simple,metrics)
    text+='\n\n## 실제 tokenizer 측정\n\n'+table(tokens,token_cols)+'\n\n## Diagnostic 구성요소\n\n'+table(diagnostics,['experiment','recall','candidate_count','interpretation_coverage','scored_table_count'])
    text+='\n\n## 규모 및 조건\n\n'+table(scale,['catalog_count','experiment','recall','candidate_count','schema_sufficiency','latency_ms_p95'])+'\n\n'+table(robust,['condition','recall','candidate_count','schema_sufficiency'])
    text+='\n\n## 실제 모델 smoke\n\n'
    text+=table(models.groupby(['model','catalog_count']).agg(queries=('query','count'),recall_at_5=('recall_at_5','mean'),query_ms=('query_ms','mean')).reset_index(),['model','catalog_count','queries','recall_at_5','query_ms']) if not models.empty else 'NOT_RUN'
    for name,hyp,conditions,result,ci,fail,conclusion in rq:
        text+=f'\n\n## {name}\n\n- 가설: {hyp}\n- 비교 조건: {conditions}\n- 결과: {result}\n- 신뢰구간: {ci}\n- 실패·한계: {fail}\n- 결론·미검증: {conclusion}\n'
    text+='\n## 재현과 상태\n\n`make test`, `make benchmark-v3-quick`, `make report-v3`. 전체 명령은 README에 있다. [요구사항 추적](../../docs/v3_requirements_traceability.md), [한계](../../docs/v3_known_limitations.md), [실행 상태](execution_status.json)를 함께 읽는다.\n'
    if not simple.empty and not tokens.empty:
        import os
        os.environ.setdefault('MPLCONFIGDIR','/private/tmp/cdasr-matplotlib')
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        fig,axes=plt.subplots(1,3,figsize=(13,4))
        labels=simple.experiment.str.replace('structured_fixed@2','Fixed K=2').str.replace('simple_contract@2','Simple + contract').str.replace('full_v3','Full v3')
        for ax,metric,title in zip(axes[:2],['recall','candidate_count'],['Recall (42 answerable queries)','Mean selected tables (49 queries)']):
            ax.bar(labels,simple[metric],color=['#9ca3af','#14b8a6','#2563eb'])
            ax.set_title(title);ax.tick_params(axis='x',rotation=18)
        axes[0].set_ylim(0,1.1)
        axes[2].bar(tokens.experiment.str.replace('structured_fixed@','K=').str.replace('simple_contract@2','Simple + contract').str.replace('full_v3','Full v3'),tokens.tokens,color=['#9ca3af','#cbd5e1','#14b8a6','#2563eb'])
        axes[2].set_title('Actual Qwen input tokens');axes[2].tick_params(axis='x',rotation=18)
        fig.suptitle('Synthetic holdout: 7 operation groups; no ambiguity positives')
        fig.tight_layout();fig.savefig(out/'comparison.png',dpi=160);plt.close(fig)
        text+='\n![Observed comparisons; synthetic holdout only](comparison.png)\n'
    (out/'final_report.md').write_text(text)
    failures=[r for r in details if r.get('recall') is not None and r['recall']<1 or r.get('schema_sufficiency') is not None and r['schema_sufficiency']<1]
    examples=pd.DataFrame(failures)
    (out/'failure_analysis.md').write_text('# 실패 분석\n\n주요 원인은 현재 질문만 사용한 문맥 누락, dimension join 누락, fixed K context overflow다. 아래 사례는 실제 출력의 일부이며 v3 성공만 선별하지 않았다.\n\n'+table(examples.head(30),['experiment','query_id','question_type','recall','schema_sufficiency','predicted'])+'\n\nRoot test에는 ambiguity 양성이 없다. legacy diagnostic의 실패는 `diagnostics/interpretation_failures.jsonl`에 별도로 남긴다. 전체 v3 1.0은 작은 합성 test에 한정된다.\n')
    diagnostic_path=out/'diagnostics/benchmark_details.jsonl'
    if diagnostic_path.exists():
        diagnostic_failures=[r for r in map(json.loads,diagnostic_path.read_text().splitlines()) if r['experiment']=='full_v3' and r.get('recall') is not None and r['recall']<1]
        with (out/'failure_analysis.md').open('a') as stream:
            stream.write('\n## Full v3 diagnostic 실패\n\n'+table(pd.DataFrame(diagnostic_failures),['query_id','question_type','recall','schema_sufficiency','predicted'])+'\n\nLegacy exclusion gold는 domain 필터 컬럼 없는 union을 정답으로 표시한다. v3는 이 집합을 실행 가능하다고 인정하지 않으므로 label/contract 불일치로 남긴다. 요청/거래 negation 오인식은 별도 회귀 수정했다.\n')
    (out/'dataset_bias_analysis.md').write_text('# 데이터 편향 분석\n\n품질 필드(active/certified/complete metadata)를 noise와 core에 맞췄으나 unit/scope와 source lineage가 여전히 정답의 쉬운 단서다. 따라서 metadata-balanced는 완전한 편향 제거를 뜻하지 않는다. ambiguous 조건은 balanced와 동일하며 별도 stress가 아니다. 22 operation group의 공통 primitives, source/schema cohort 분할, test 7그룹·ambiguity 양성0이라는 설계 한계를 유지해 보고한다.\n\nExact/normalized/template/family collision audit 통과는 의미적 독립성을 증명하지 않는다. 50개 독립 family와 5 unseen protocol은 미완료다. 현 성능으로 RQ11에 긍정 답변할 수 없다.\n')
    # Verify original versioned data/results against the pre-change snapshot.
    baseline=json.loads((out/'baseline_fingerprint.json').read_text())['files']
    protected={p:d for p,d in baseline.items() if p.startswith(('reports/v2/','datasets/v2/'))}
    changed=[p for p,d in protected.items() if not Path(p).exists() or hashlib.sha256(Path(p).read_bytes()).hexdigest()!=d]
    (out/'preservation_check.json').write_text(json.dumps({'checked_files':len(protected),'changed':changed,'passed':not changed},indent=2))
    if changed:raise RuntimeError('Protected v2 artifacts changed: '+str(changed))
