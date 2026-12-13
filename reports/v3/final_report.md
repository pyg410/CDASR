# CDASR v3 측정 보고서

전체 상태: **PARTIAL**. 실제 실행 결과와 미검증 가설을 분리한다. 모든 수치는 해당 manifest의 코드/설정에 한정된다. v1/v2 결과는 별도 보존했다.

## 주요 비교

49 질문 / 7 작업 그룹. Recall 유효 분모42, ambiguity test 양성0. 95% bootstrap은 작업 그룹 단위이며 일반화 독립성은 확보되지 않았다.

| experiment | queries | recall | recall_ci_low | recall_ci_high | candidate_count | schema_sufficiency | schema_sufficiency_n |
| --- | --- | --- | --- | --- | --- | --- | --- |
| current_bm25 | 49 | 0.4286 | 0.1429 | 0.7381 | 20.0000 | 0.3571 | 42 |
| current_dense | 49 | 0.4167 | 0.0833 | 0.7500 | 20.0000 | 0.3333 | 42 |
| current_hybrid_reranker | 49 | 0.3333 | 0.0833 | 0.5854 | 20.0000 | 0.1667 | 42 |
| conversation_concat | 49 | 0.6667 | 0.3333 | 0.9167 | 20.0000 | 0.5000 | 42 |
| rule_rewrite | 49 | 0.8333 | 0.6667 | 1.0000 | 20.0000 | 0.6667 | 42 |
| structured_fixed@1 | 49 | 0.8333 | 0.6667 | 1.0000 | 0.8571 | 0.6667 | 42 |
| structured_fixed@2 | 49 | 0.8333 | 0.6667 | 1.0000 | 1.7143 | 0.6667 | 42 |
| structured_fixed@5 | 49 | 0.8333 | 0.6667 | 1.0000 | 4.2857 | 0.6667 | 42 |
| structured_fixed@10 | 49 | 0.6667 | 0.3333 | 0.9167 | 7.1429 | 0.5000 | 42 |
| structured_fixed@20 | 49 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 42 |
| structured_domain | 49 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 42 |
| structured_per_group | 49 | 0.8333 | 0.6667 | 1.0000 | 2.5714 | 0.6667 | 42 |
| full_v2 | 49 | 0.9167 | 0.7500 | 1.0000 | 1.0000 | 0.6667 | 42 |
| full_v3 | 49 | 1.0000 | 1.0000 | 1.0000 | 1.1429 | 1.0000 | 42 |

### Paired recall 차이

| experiment | reference | recall_delta | ci_low | ci_high |
| --- | --- | --- | --- | --- |
| conversation_concat | structured_fixed@2 | -0.1667 | -0.5000 | 0.0000 |
| current_bm25 | structured_fixed@2 | -0.4048 | -0.8214 | 0.0714 |
| current_dense | structured_fixed@2 | -0.4167 | -0.8333 | 0.0833 |
| current_hybrid_reranker | structured_fixed@2 | -0.5000 | -0.8333 | -0.1667 |
| full_v2 | structured_fixed@2 | 0.0833 | 0.0000 | 0.2500 |
| full_v3 | structured_fixed@2 | 0.1667 | 0.0000 | 0.3333 |
| rule_rewrite | structured_fixed@2 | 0.0000 | 0.0000 | 0.0000 |
| structured_domain | structured_fixed@2 | -0.8333 | -1.0000 | -0.6667 |
| structured_fixed@1 | structured_fixed@2 | 0.0000 | 0.0000 | 0.0000 |
| structured_fixed@10 | structured_fixed@2 | -0.1667 | -0.5000 | 0.0000 |
| structured_fixed@2 | structured_fixed@2 | 0.0000 | 0.0000 | 0.0000 |
| structured_fixed@20 | structured_fixed@2 | -0.8333 | -1.0000 | -0.6667 |
| structured_fixed@5 | structured_fixed@2 | 0.0000 | 0.0000 | 0.0000 |
| structured_per_group | structured_fixed@2 | 0.0000 | 0.0000 | 0.0000 |

## 동일 계약 단순 baseline (추가 진단)

최초 holdout 이후 공정성 점검을 위해 추가한 비교다. 재튜닝 없이 동일 문맥·contract를 유지하고 그룹 검색/routing/가상 스키마/MMR/fallback을 끈다. 해석 index는 공통 상태 판단에만 유지한다. 단순 baseline과 full v3의 Recall·후보 수·충분성이 동일하다. 이 holdout에서 복잡한 검색 구성의 추가 효용은 입증되지 않았다.

| experiment | queries | recall | recall_ci_low | recall_ci_high | candidate_count | schema_sufficiency | schema_sufficiency_n |
| --- | --- | --- | --- | --- | --- | --- | --- |
| structured_fixed@2 | 49 | 0.8333 | 0.6667 | 1.0000 | 1.7143 | 0.6667 | 42 |
| simple_contract@2 | 49 | 1.0000 | 1.0000 | 1.0000 | 1.1429 | 1.0000 | 42 |
| full_v3 | 49 | 1.0000 | 1.0000 | 1.0000 | 1.1429 | 1.0000 | 42 |

## 실제 tokenizer 측정

| experiment | recall | candidate_count | tokens | metadata_tokens | schema_sufficiency |
| --- | --- | --- | --- | --- | --- |
| structured_fixed@2 | 0.8333 | 1.7143 | 426.4694 | 358.8571 | 0.6667 |
| structured_fixed@20 | 0.8690 | 17.1429 | 3442.5102 | 3374.8980 | 0.7381 |
| simple_contract@2 | 1.0000 | 1.1429 | 275.3265 | 207.7143 | 1.0000 |
| full_v3 | 1.0000 | 1.1429 | 275.3265 | 207.7143 | 1.0000 |

## Diagnostic 구성요소

| experiment | recall | candidate_count | interpretation_coverage | scored_table_count |
| --- | --- | --- | --- | --- |
| structured_fixed@2 | 0.9412 | 1.9000 | 0.3929 | 473.0000 |
| full_v3 | 0.9412 | 1.4000 | 1.0000 | 37.7667 |
| retrieval_global | 0.9412 | 1.4000 | 1.0000 | 37.7667 |
| retrieval_global_plus | 0.9412 | 1.4000 | 1.0000 | 37.7667 |
| retrieval_group_rrf | 0.9412 | 1.4000 | 1.0000 | 37.7667 |
| retrieval_adaptive | 0.9412 | 1.4000 | 1.0000 | 37.7667 |
| rerank_global | 0.9412 | 1.4000 | 1.0000 | 37.7667 |
| rerank_group | 0.9412 | 1.4000 | 1.0000 | 37.7667 |
| rerank_fusion | 0.9412 | 1.4000 | 1.0000 | 37.7667 |
| rerank_reserve | 0.9412 | 1.4000 | 1.0000 | 37.7667 |
| rerank_threshold | 0.9412 | 1.4000 | 1.0000 | 37.7667 |
| routing_flat | 0.9412 | 1.4000 | 1.0000 | 473.0000 |
| routing_post | 0.9412 | 1.4000 | 1.0000 | 473.0000 |
| routing_hard | 0.9412 | 1.4000 | 1.0000 | 37.7667 |
| routing_soft | 0.9412 | 1.4000 | 1.0000 | 473.0000 |
| routing_beam | 0.9412 | 1.2000 | 0.7143 | 11.0167 |
| routing_hybrid | 0.9412 | 1.4000 | 1.0000 | 473.0000 |
| order_adaptive_mmr | 0.9412 | 1.4000 | 1.0000 | 37.7667 |
| order_mmr_adaptive | 0.9412 | 1.4000 | 1.0000 | 37.7667 |
| order_dynamic_stop | 0.9412 | 1.4000 | 1.0000 | 37.7667 |
| order_constrained | 0.9412 | 1.4000 | 1.0000 | 37.7667 |
| order_coverage | 0.9412 | 1.4000 | 1.0000 | 37.7667 |
| order_fixed | 0.9412 | 1.4000 | 1.0000 | 37.7667 |
| lambda_fixed | 0.9412 | 1.4000 | 1.0000 | 37.7667 |
| lambda_linear | 0.9412 | 1.4000 | 1.0000 | 37.7667 |
| lambda_piecewise | 0.9412 | 1.4000 | 1.0000 | 37.7667 |

## 규모 및 조건

| catalog_count | experiment | recall | candidate_count | schema_sufficiency | latency_ms_p95 |
| --- | --- | --- | --- | --- | --- |
| 500 | structured_fixed@2 | 0.8333 | 1.7143 | 0.6667 | 4.0630 |
| 500 | full_v3 | 1.0000 | 1.1429 | 1.0000 | 3.7273 |
| 500 | full_v2 | 0.9167 | 1.0000 | 0.6667 | 33.2638 |
| 3000 | structured_fixed@2 | 0.8333 | 1.7143 | 0.6667 | 14.0377 |
| 3000 | full_v3 | 1.0000 | 1.1429 | 1.0000 | 20.8970 |
| 3000 | full_v2 | 0.9167 | 1.0000 | 0.6667 | 85.9854 |
| 10000 | structured_fixed@2 | 0.8333 | 1.7143 | 0.6667 | 42.7562 |
| 10000 | full_v3 | 1.0000 | 1.1429 | 1.0000 | 47.8909 |
| 10000 | full_v2 | 0.9167 | 1.0000 | 0.6667 | 221.1059 |
| 30000 | structured_fixed@2 | 0.8333 | 1.7143 | 0.6667 | 139.6921 |
| 30000 | full_v3 | 1.0000 | 1.1429 | 1.0000 | 172.1815 |
| 30000 | full_v2 | 0.9167 | 1.0000 | 0.6667 | 635.5725 |

| condition | recall | candidate_count | schema_sufficiency |
| --- | --- | --- | --- |
| clean | 1.0000 | 1.1429 | 1.0000 |
| balanced | 1.0000 | 1.1429 | 1.0000 |
| ambiguous | 1.0000 | 1.1429 | 1.0000 |
| skewed | 1.0000 | 1.1429 | 1.0000 |
| sparse | 1.0000 | 1.1429 | 1.0000 |
| noisy | 1.0000 | 1.1429 | 1.0000 |
| overlap | 1.0000 | 1.1429 | 1.0000 |
| multi_hop | 1.0000 | 1.1837 | 0.9524 |
| unanswerable | 0.0000 | 0.0000 | 0.0000 |
| near_duplicate | 1.0000 | 1.1429 | 1.0000 |

## 실제 모델 smoke

| model | catalog_count | queries | recall_at_5 | query_ms |
| --- | --- | --- | --- | --- |
| BAAI/bge-m3 | 16 | 7 | 1.0000 | 171.4461 |
| BAAI/bge-reranker-v2-m3 | 16 | 7 | 1.0000 | 3962.1121 |
| intfloat/multilingual-e5-base | 16 | 7 | 1.0000 | 54.0861 |

## RQ1

- 가설: 해석별 초기 후보 예약이 전역 Top-K 독점을 완화한다.
- 비교 조건: 10k/이체3,991, 같은 global 점수와 후보 상한.
- 결과: 25개 해석 중 global 1개, group 예약 25개. 후보100 또는92.
- 신뢰구간: 단일 adversarial 재현이라 CI 없음.
- 실패·한계: 최종 후보/SQL 성능과 별개이며 해석 수가 예산을 넘으면 보존 불가.
- 결론·미검증: 초기 단계 누락 감소는 관측됨; 다양한 실제 분포 일반화 미검증.


## RQ2

- 가설: 동일 문맥에서 더 적은 후보로 recall을 유지한다.
- 비교 조건: structured fixed K sweep 및 full v2/v3, 아래 summary·paired CI.
- 결과: v3와 reference의 실제 수치는 표 참조.
- 신뢰구간: paired bootstrap CI가 0을 포함한다.
- 실패·한계: Fixed20 byte overflow는 불공정한 성능 열세 해석을 금지한다.
- 결론·미검증: 이 holdout에서 개선 관측; 동일 contract 단순 baseline과 full v3는 동일 결과다. matched-recall sweep은 부족하다.


## RQ3

- 가설: Dynamic λ가 fixed보다 낫다.
- 비교 조건: legacy diagnostic 60개 fixed/linear/piecewise.
- 결과: 아래 diagnostic 표; 동일 결과는 개선 근거가 아니다.
- 신뢰구간: 각 그룹 CI는 CSV; paired lambda-specific CI 미산출.
- 실패·한계: 모호성 score가 이진값이고 계약 단계가 선택을 지배할 수 있다.
- 결론·미검증: 현재 증거로 dynamic λ 이점 입증 못함.


## RQ4

- 가설: MMR/adaptive 결합 순서에 최적 방식이 있다.
- 비교 조건: Adaptive→MMR, MMR→Adaptive, utility stop, fixed 비교.
- 결과: 순서 보존 회귀 수정; diagnostic 다수 설정 동일.
- 신뢰구간: CSV의 그룹 CI; 최적 순서 비교용 독립 표본 부족.
- 실패·한계: constrained/coverage는 별도 최적 알고리즘이 아니며 xQuAD 미구현.
- 결론·미검증: 최적 순서 결론 불가.


## RQ5

- 가설: 사전 routing이 점수화 대상을 줄인다.
- 비교 조건: hard vs flat 및 post/soft/beam/hybrid diagnostic.
- 결과: scored_table_count를 아래 표에 제공.
- 신뢰구간: latency 관측값; 통제된 반복 부하 CI 없음.
- 실패·한계: 잘못된 intent로 hard routing하면 정답을 제외할 수 있다.
- 결론·미검증: hard 경로의 계산 대상 축소 관측; soft/post는 전체 scoring이며 비용 절감 아님.


## RQ6

- 가설: 구조화 상태가 문맥 정확도를 높인다.
- 비교 조건: 도메인 교체·metric/status 보존, 6-turn slot fixture, clarification2turn.
- 결과: context_slot_results.csv 및 clarification_results.csv; 회귀 테스트 통과.
- 신뢰구간: 작은 결정적 fixture라 CI 미산출.
- 실패·한계: 사업부·한국어 규칙 사전에 제한됨.
- 결론·미검증: 재현된 문맥 소실 수정; 범용 대화 일반화 미검증.


## RQ7

- 가설: calibrated ambiguity가 불필요한 질문을 줄인다.
- 비교 조건: Logistic/GB train fit, validation threshold, test49.
- 결과: test 양성0; F1/recall은 N/A.
- 신뢰구간: 유효 양성 분모가 없으므로 판별 CI 없음.
- 실패·한계: 작은 Brier/ECE는 음성 위주 데이터 결과.
- 결론·미검증: 입증 불가; runtime은 3축 규칙으로 9종 요구 미충족.


## RQ8

- 가설: Graph/contract가 SQL 실행 가능성을 높인다.
- 비교 조건: 실제 직렬화 column/join 충분성, graph ablation, SQLite fixture.
- 결과: 계약 fixture10개와 graph 회귀; schema sufficiency 표 참조.
- 신뢰구간: 충분성 그룹 CI는 summary CSV.
- 실패·한계: 계약 충분성은 LLM SQL 생성 정확도가 아니다.
- 결론·미검증: 구조적 실행 요건 개선; SQL 생성 효과 미검증.


## RQ9

- 가설: 후보/컬럼 축소가 실제 토큰을 절감한다.
- 비교 조건: 동일 pinned Qwen chat tokenizer, generation512 reserve.
- 결과: actual_tokens 표 참조; fullv3 평균275.3265 input token.
- 신뢰구간: 표본49, token reduction paired CI 미산출.
- 실패·한계: 단일 tokenizer·합성 schema; root byte 수치와 혼합 금지.
- 결론·미검증: 이 tokenizer에서 절감 관측; 다른 모델로의 일반화 미검증.


## RQ10

- 가설: 10k 이상에서도 성능 유지.
- 비교 조건: 500/3k/10k/30k 동일49질문 및10k starvation.
- 결과: 아래 scale 표.
- 신뢰구간: 규모별 summary CI 참조; 동일 질문 반복.
- 실패·한계: runtime과 메모리 수명·동시성 부하는 별도.
- 결론·미검증: 합성 규모 확장 결과만 확인; production SLA 미검증.


## RQ11

- 가설: 메타데이터 편향 제거 후에도 효과 유지.
- 비교 조건: 10 catalog condition robustness.
- 결과: 아래 robustness와 dataset_bias_analysis.md.
- 신뢰구간: condition별 summary CI 참조.
- 실패·한계: unit shortcut 잔존, ambiguous=balanced.
- 결론·미검증: 편향을 제거했다는 전제가 충족되지 않아 가설 검증 불가.


## RQ12

- 가설: 실제 embedding/reranker에서도 유지.
- 비교 조건: pinned CPU 모델의 작은 synthetic smoke.
- 결과: 아래 model 표와 execution_status.
- 신뢰구간: 7개 쿼리 smoke라 일반화 CI 미산출.
- 실패·한계: 500-table holdout/full pipeline 모델 비교 아님.
- 결론·미검증: 실제 모델 실행 여부만 검증; v3 우위 유지 미검증.


## RQ13

- 가설: SQL Execution Accuracy 개선.
- 비교 조건: LLM 생성→동일 validator→동일 DB 실행이 필요.
- 결과: SKIPPED: SQL 생성 LLM 미구성.
- 신뢰구간: N/A.
- 실패·한계: fixture 계약 테스트를 대신 정확도로 표시하지 않는다.
- 결론·미검증: 결론 불가; sql_execution_results.csv를 생성하지 않음.


## RQ14

- 가설: 추가 검색 비용이 downstream 절감을 정당화.
- 비교 조건: 관측 검색 latency와 실제 tokenizer 길이.
- 결과: 각 비용은 측정했으나 실제 생성 시간/가격은 측정하지 않음.
- 신뢰구간: end-to-end 비용 차이 CI 없음.
- 실패·한계: 모델 smoke/다운로드와 경합 가능; 비용 환산 없음.
- 결론·미검증: 토큰 절감 관측만으로 비용 정당화 결론 불가.


## RQ15

- 가설: 효과 없는 요소를 제거할 수 있다.
- 비교 조건: ablation 및 diagnostic 비교.
- 결과: lambda와 다수 순서 동일; ablation_results.csv 참조.
- 신뢰구간: 작은 그룹 수의 CI; 효과 없음과 동등성 입증은 다르다.
- 실패·한계: 계약 단계가 상류 차이를 가릴 수 있다.
- 결론·미검증: 동일 계약 단순 baseline도 같은 성능이다. 복잡한 구성의 기본 활성화를 정당화할 근거 부족; adversarial 초기 검색 효과와 구별해야 한다.

## 재현과 상태

`make test`, `make benchmark-v3-quick`, `make report-v3`. 전체 명령은 README에 있다. [요구사항 추적](../../docs/v3_requirements_traceability.md), [한계](../../docs/v3_known_limitations.md), [실행 상태](execution_status.json)를 함께 읽는다.

![Observed comparisons; synthetic holdout only](comparison.png)
