# CDASR 합성 연구 PoC 실행 보고서

## 결론과 실행 범위

500개 테이블, 전체 평가 1,050문항 중 테스트 350문항. 41개 설정을 실행했다.
실행은 **TF-IDF fallback + heuristic reranker**다. 실제 multilingual embedding/Cross-Encoder/LLM 성능으로 해석하면 안 된다.
검증 세트로 선택한 고정 K surrogate baseline은 **reranker@50**다. 기준 설정 파일이 없으면 @100을 보수적인 사전 기준으로 사용한다.

- Baseline Table Recall: **0.5825**, Full: **0.9293**, 차이 **+34.68%p**.
- 전체 유효 정답 집합 성공률: baseline **0.5825**, Full **0.9226**.
- 평균 후보 수: **50.00 → 1.39**, 감소율 **97.2%**.
- metadata 비용 감소율: **97.4%**. 토큰 측정 방식은 `utf8_byte_upper_bound_estimate`로 실제 tokenizer 측정이 아니다.
- Recall 손실 1%p 이내: **PASS**. 후보 50% 감소: **PASS**. metadata 비용 50% 감소: **PASS**.

위 목표는 합성 surrogate 조건에서만 판정한다. 운영 적용 성공을 의미하지 않는다.

## 문제와 가설

공통 금융 업무 용어로 수천 개 후보가 검색될 때 정답 전체 집합을 유지하며 LLM 컨텍스트를 줄이는 문제다. 관련성, 해석 다양성, JOIN 연결성, granularity, 중복 거래 범위를 함께 고려한다. Full이 항상 최선이라는 가정 없이 모듈을 하나씩 제거한다.

## 데이터와 평가 방법

seed=42, 데이터 버전 synthetic-finance-v1. 가온/누리/다온 사업부의 분리된 테이블 계열을 train/validation/test에 배정한다. 20개 질의 유형에 기간·도메인·표현 변형을 적용했다. 실제 개인정보는 없다.
**제약:** template_group 식별자는 split별로 분리했지만 의미적 생성 패턴을 공유한다. 따라서 엄격한 paraphrase/template leakage 방지 요건은 부분 충족이며 실세계 일반화 평가가 아니다. 1,050개 문항을 1,050개의 독립 의도라고 간주하지 않는다. 깨끗한 정답 테이블과 낮은 품질의 distractor가 구분되어 인증·상태 휴리스틱에 유리한 편향도 존재한다.

명확하고 답변 가능한 질문만 Table Recall에 포함한다. 대체 정답은 가장 많이 회수한 유효 집합 기준 Recall과 어떤 완전한 집합이라도 포함하는 valid_set_success를 분리한다. 모호한 질문은 해석별 전체 집합 회수율로 평가하며 임의 정답을 만들지 않는다. unanswerable은 별도 정확도로 측정한다. 모든 본 실험은 public 권한 조건이며 전체 권한 검색과 동일하다고 주장하지 않는다.

## 아키텍처와 알고리즘

`docs/architecture.md`, `docs/research.md`, `docs/metrics.md` 참조. 원 질의/문맥 → hybrid/multi-path → soft group routing → reranking → ambiguity → MMR → adaptive cutoff → 검증된 FK 확장 → greedy semantic cover → prompt budget.
표준 BM25, RRF, MMR 외 결합은 Inspired Implementation / Proposed Method다. UTF-8 byte 수의 보수적 비용 추정치는 실제 tokenizer가 아니다. Level 1로 내려간 테이블에는 JOIN/집계 규칙이 부족할 수 있으므로 실제 SQL 생성 전에 상세 스키마를 다시 로드해야 한다.

## 실험 환경

- Python 3.12.13; macOS-15.3-arm64-arm-64bit; arm64.
- Index build 0.109s; sparse TF-IDF 저장 배열 2011076 bytes (전체 프로세스/전체 index 크기 아님).
- 프로세스 누적 peak RSS 288358400 bytes. 모델 로딩 비용과 warm search를 혼동하지 않는다.
- 패키지 버전·설정·dataset/code fingerprint는 manifest.json, requirements.lock에 저장.

## Baseline 비교

```csv
experiment,recall,valid_set_success,candidate_count,tokens,latency_ms_p95,interpretation_coverage
bm25@5,0.0808,0.0606,5.0,4178.9771,0.6161,0.0
bm25@10,0.096,0.0808,10.0,8186.5829,0.6702,0.125
bm25@20,0.2559,0.2424,20.0,16459.5371,0.8756,0.5
bm25@50,0.4916,0.4579,50.0,42899.1971,2.0516,0.5
bm25@100,0.5825,0.5825,100.0,86690.9171,5.1177,1.0
dense@5,0.0808,0.064,5.0,4329.06,1.0226,0.0
dense@10,0.1465,0.1313,10.0,8465.7971,1.0516,0.0
dense@20,0.2256,0.2121,20.0,16931.7543,1.3732,0.0
dense@50,0.4158,0.3771,50.0,43791.18,2.3648,0.5
dense@100,0.5707,0.5657,100.0,87976.7086,5.9733,0.5714
hybrid@5,0.0825,0.064,5.0,4289.2143,1.4493,0.0
hybrid@10,0.0993,0.0808,10.0,8370.82,1.5465,0.0
hybrid@20,0.2593,0.2458,20.0,16679.6,1.7458,0.1944
hybrid@50,0.4764,0.4411,50.0,43333.4657,2.8325,0.5
hybrid@100,0.5825,0.5825,100.0,86798.0771,6.2581,1.0
reranker@5,0.5539,0.5253,5.0,5122.34,1.6384,0.6071
reranker@10,0.5539,0.5253,10.0,9719.7143,1.7897,1.0
reranker@20,0.5673,0.5522,20.0,19021.9486,2.0138,1.0
reranker@50,0.5825,0.5825,50.0,44943.5971,3.3046,1.0
reranker@100,0.5825,0.5825,100.0,86798.0771,6.2352,1.0
rewrite@20,0.9848,0.9697,20.0,20595.8314,2.2845,1.0
multi_path@20,0.5976,0.5791,20.0,19429.2086,4.3178,0.9286
hierarchical@20,0.5673,0.5522,20.0,19096.8114,15.0951,0.9286
fixed_mmr@20,0.5825,0.5825,20.0,17262.3657,8.8093,1.0
adaptive@20,0.5539,0.5253,3.2057,3709.7829,1.639,0.75
dynamic_mmr@20,0.569,0.5556,19.0286,17627.8686,8.4265,1.0
ambiguity@20,0.5673,0.5522,19.0286,18040.32,1.9825,1.0
graph@20,0.5825,0.5825,20.1114,19072.0457,2.3928,1.0
coverage@20,0.5118,0.5051,1.2943,1571.2257,1.7175,0.3214
full@20,0.9293,0.9226,1.3914,1431.8371,31.3535,0.5913
without_rewrite,0.5623,0.5556,3.1371,2286.6943,30.7227,0.6071
without_multi_path,0.9293,0.9226,1.3314,1409.8371,30.2741,0.6071
without_hierarchical,0.9293,0.9226,1.4771,1443.6029,15.8405,0.6071
without_reranker,0.0623,0.0606,1.4057,1331.3257,31.3388,0.0278
without_ambiguity,0.9293,0.9226,1.0371,1193.9514,32.1347,0.3214
without_dynamic_mmr,0.9293,0.9226,1.3914,1431.8371,17.9588,0.5913
without_adaptive,0.9293,0.9226,1.4171,1448.1543,27.7194,0.6071
without_graph,0.9293,0.9226,1.3914,1431.8371,32.4745,0.5913
without_coverage,1.0,1.0,2.84,2616.6657,32.0587,0.5913
without_metadata_enrichment,0.9293,0.9226,1.3257,1405.3057,57.4265,0.6071
without_budget,0.9293,0.9226,1.9571,2386.68,32.1637,0.7341
```

## 질문 유형별 실패

Full 중 낮은 Recall 유형:

```csv
question_type,recall,valid_set_success,candidate_count
comparison,0.0,0.0,1.0
alternative,0.8823529411764706,0.8823529411764706,1.0
multi_table,0.8823529411764706,0.7647058823529411,1.7647058823529411
all_domains,1.0,1.0,1.0
stale_conflict,1.0,1.0,1.0
single,1.0,1.0,1.0
reuse,1.0,1.0,1.0
old_context,1.0,1.0,1.0
```

failure_cases.jsonl에는 누락/추가 후보, 추론된 domain, 단계별 Recall이 있다. 단계 Recall 하락을 따라 초기 검색 누락, reranking 절단, adaptive cutoff, semantic cover의 대체 테이블 오선택, budget 제거를 구별할 수 있다.

## Ablation / robustness / 지연

ablation_results.csv의 without_*는 한 모듈씩 비활성화한 실측이다. metadata_enrichment ablation은 text 표현 변경도 동반하므로 완전히 통제된 enrichment-only 효과가 아니다. robustness_results.csv가 있으면 9개 조건의 부분 표본 실측이며 각 하위 manifest의 질문 수를 확인해야 한다. latency_results.csv는 concurrency 1/10/50과 cache on/off 실측이다. 없는 파일은 NOT RUN이다.

## 통계

paired_bootstrap.csv는 동일 질의를 정렬하여 recall 차이를 template group 단위로 1,000회 bootstrap한 CI다. 사전 보수적 비교 기준은 reranker@100이다. 단일 사업부 test family이고 독립 template 다양성도 제한적이므로 CI가 실제 금융 질의 모집단의 불확실성을 나타내지는 않는다. 작은 차이만으로 유의미한 개선을 주장하지 않는다. 복수 seed 실험은 reports/seeds 아래 존재하는 실행만 인정한다.

## 14개 연구 질문에 대한 판정

1. 적은 후보로 정답 회수: Full 평균 1.39개, Recall 0.9293. 후보/Recall 목표 충족(현재 surrogate 조건).
2. 다양성: 모호한 질문 Interpretation Coverage가 baseline 1.0000 → Full 0.5913로 감소했다. **해석 커버리지 개선 목표 FAIL**. 압축 과정에서 대안 해석이 손실되므로 Full을 전면 적용하지 않는다.
3. 문맥: reranker@20 Recall 0.5673 → rewrite@20 0.9848; multi-turn 집합 성공률 0.3312 → 1.0000. 합성 대화의 영향은 크지만 실제 사용자 대화로 일반화할 수 없다.
4. Dynamic MMR: Fixed Recall 0.5825, Dynamic 0.5690. Full에서 dynamic MMR 제거 시 0.9293. 이 실험에서는 복잡도를 정당화할 개선 근거가 없다.
5. Adaptive-K: reranker@20 후보 20.00/Recall 0.5673, adaptive 후보 3.21/Recall 0.5539. 작은 K에는 회수율 손실이 있다.
6. Hierarchy: 실행한 soft routing에서 retrieval→hierarchical 단계 Recall 감소 문항 비율 0.00%. domain 자체 탈락 확률과는 다르다. Full에서 hierarchy 제거 Recall 0.9293, p95 15.84ms. Hard routing 전체 평가 NOT RUN.
7. Graph: multi_table valid-set success 0.4706 → 1.0000. Full에서 graph 제거는 0.7647로 동일/상이 여부를 CSV에서 확인한다. Full의 다른 검색 경로가 이미 차원을 회수하면 graph 이득이 사라질 수 있다.
8. Semantic coverage: Full Recall 0.9293, without_coverage 1.0000. 후보는 1.39 → 2.84. Greedy coverage가 거래 업무 범위를 혼동하여 정답을 제거하는 실패가 있으므로 기본 운영 선택기로 권하지 않는다.
9. Clarification: Full ambiguity precision 1.0000, recall 1.0000, false clarification 0.0000. 사용자 답변의 실제 정보 효용은 미측정이며 규칙에 맞춰 생성된 데이터라는 한계가 크다.
10. 토큰: 추정 비용은 감소 여부를 측정했으나 실제 LLM tokenizer/호출 비용은 NOT RUN.
11. 추가 연산 비용: reranker@20 p95 2.01ms, rewrite@20 2.28ms, Full 31.35ms. Full의 복잡성이 항상 정당화되지 않는다. 측정 중 다른 실험 프로세스도 실행되어 절대 지연값에는 자원 경합 영향이 있다.
12. Full vs simple: rewrite@20 Recall 0.9848가 Full 0.9293보다 높다. Full은 비용을 크게 줄이지만 정확도/해석 커버리지 trade-off가 있어 전체 모듈 결합을 최선이라고 결론내릴 수 없다.
13. 실패 유형: 위 질문 유형별 표와 failure_cases.jsonl 참조.
14. 금융권 적용: 인증/정책 엔진, 신뢰 가능한 data contracts·overlap/dedup 규칙, 기간별 유효 범위, 실제 schema·질의의 수작업 라벨, 한국어 embedding/reranker calibration, 권한 변경 시 cache invalidation, 외부 전송 정책 및 SQL read-only 검증이 추가로 필요하다.

## 권장 조합과 다음 단계

이 실행에서는 **Hybrid + 문맥 재작성 + reranker**를 우선 권장한다. Full에서 **semantic coverage 제거**는 후보 2.84개/Recall 1.0000로 더 나은 회수율을 보였지만 모호 해석 보존 문제는 남는다. 이를 후속 검증 대상으로 삼고, multi-table 질의에 FK 확장을 적용한다. Adaptive-K와 metadata packing은 검증 세트에서 recall 제약을 통과하는 경우에만 적용한다. ambiguity일 때는 해석별 후보를 보존하고 clarification을 요청한다. Full의 실패가 확인된 유형에 일괄 semantic cover를 적용하지 않는다. Pareto frontier는 recall/후보 수의 2차원 경험적 frontier이며 α/β를 포함한 최적화 솔버가 아니다.

실모델, 실제 tokenizer, OpenSearch 서비스 연동, 외부 LLM clarification/rewrite, SQL execution accuracy는 **NOT RUN/SKIPPED**. 실제로 실행하지 않은 결과를 생성하지 않았다. 구성·adapter 코드가 있다는 사실은 운영 검증을 뜻하지 않는다.

## 데이터 규모별 실측 (각 60 test 질문)

```csv
catalog_count,experiment,recall,candidate_count,tokens,latency_ms_p95
500,hybrid@20,0.2647,20.0,16636.7,2.367
500,reranker@20,0.5784,20.0,19096.6,2.409
500,full@20,0.9412,1.45,1444.6167,176.8882
3000,hybrid@20,0.0784,20.0,15793.3,8.0069
3000,reranker@20,0.1471,20.0,16171.5833,12.4851
3000,full@20,0.6275,1.5167,1401.9333,176.2043
10000,hybrid@20,0.0196,20.0,15578.55,20.9708
10000,reranker@20,0.1176,20.0,15897.0667,19.0104
10000,full@20,0.7157,1.4333,1401.65,242.0906
30000,hybrid@20,0.0196,20.0,15417.0,59.7853
30000,reranker@20,0.0784,20.0,15613.45,65.7649
30000,full@20,0.5784,1.5167,1390.8167,714.1237
```

## 모듈 제거 실측 (각 350 test 질문)

```csv
experiment,recall,candidate_count,interpretation_coverage,latency_ms_p95
full@20,0.9293,1.3914,0.5913,31.3535
without_rewrite,0.5623,3.1371,0.6071,30.7227
without_multi_path,0.9293,1.3314,0.6071,30.2741
without_hierarchical,0.9293,1.4771,0.6071,15.8405
without_reranker,0.0623,1.4057,0.0278,31.3388
without_ambiguity,0.9293,1.0371,0.3214,32.1347
without_dynamic_mmr,0.9293,1.3914,0.5913,17.9588
without_adaptive,0.9293,1.4171,0.6071,27.7194
without_graph,0.9293,1.3914,0.5913,32.4745
without_coverage,1.0,2.84,0.5913,32.0587
without_metadata_enrichment,0.9293,1.3257,0.6071,57.4265
without_budget,0.9293,1.9571,0.7341,32.1637
```

## 메타데이터 손상 실측 (각 60 test 질문)

```csv
condition,recall,candidate_count,interpretation_coverage
clean,0.9412,1.45,0.8333
missing_description,0.9216,1.4833,0.75
missing_domain,0.6765,1.4167,0.6071
wrong_domain,0.3333,1.9167,0.6905
missing_fk,0.9314,1.4333,0.8333
missing_column_description,0.9412,1.45,0.8571
similar_tables,0.9412,1.45,0.6905
hard_negatives,0.9412,1.45,0.8571
long_context,0.9412,1.2167,0.3214
wrong_previous,0.9412,1.4333,0.7738
```

## 동시성 실측 (각 50 requests)

```csv
cache,concurrency,p50_ms,p95_ms,throughput
False,1,32.9554,34.9412,30.6214
False,10,256.6344,335.4258,38.1457
False,50,862.3699,1132.436,42.949
True,1,0.2941,0.4724,2876.5045
True,10,0.3273,1.6435,2540.204
True,50,0.3041,0.484,2573.263
```

## 추가 seed 실측 (각 60 test 질문)

```csv
seed,experiment,recall,candidate_count
7,reranker@20,0.5784,20.0
7,rewrite@20,0.9804,20.0
7,full@20,0.9412,1.45
19,reranker@20,0.5588,20.0
19,rewrite@20,0.9706,20.0
19,full@20,0.9412,1.45
```

## 사후 탐색: 단순 조합

주 실험의 테스트 결과를 본 뒤 설계한 비교이므로 새로운 held-out 증거가 아니다. 별도 validation/test 실행은 재현 가능성을 위한 것이며 사후 선택 편향을 제거하지 않는다.

```csv
experiment,recall,candidate_count,interpretation_coverage,latency_ms_p95
lean_adaptive,1.0,2.84,0.6071,1.9987
lean_cover,0.9293,1.4429,0.7183,2.0333
lean_top5,0.9865,4.7457,0.6071,2.2028
```
