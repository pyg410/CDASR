# v3 요구사항 추적표

상태는 구현 존재와 실험 범위를 분리한다. IMPLEMENTED_AND_VERIFIED도 표에 명시한 범위에 한정된다. benchmark_evidence 경로는 `reports/v3/` 기준이다.

| requirement_id | description | priority | implementation_status | implementation_files | test_files | benchmark_evidence | remaining_limitations |
|---|---|---|---|---|---|---|---|
| V3-02 | v2 감사·원본 보존 | P0 | IMPLEMENTED_AND_VERIFIED | scripts/v3_reproduce_bugs.py | tests/test_v3_regressions.py | v2_reproduction_deltas.csv; regression_before.txt | 공유 안전성 수정은 legacy에도 적용 |
| V3-05 | Interpretation index와 4 retrieval/5 rerank | P0 | PARTIAL | app/interpretations.py; app/pipeline_v3.py | tests/test_v3_retrieval.py | starvation_reproduction.json; diagnostics/ | adaptive quota는 evidence 순서; 독립 ANN 아님 |
| V3-06 | 6단계 실제 사전 routing | P0 | PARTIAL | app/interpretations.py | tests/test_v3_retrieval.py | diagnostics/; scale_results.csv | beam 단어 휴리스틱; 일부 모드 동일 |
| V3-07 | 구조화 문맥·clarification 설정 유지 | P0 | IMPLEMENTED_AND_VERIFIED | app/conversation.py; app/api.py | tests/test_v3_regressions.py; tests/test_v3_retrieval.py | context_slot_results.csv; clarification_results.csv | 합성 한국어 규칙 범위; 범용 NLP 아님 |
| V3-08 | 9종 ambiguity·모델 calibration | P0 | PARTIAL | app/pipeline_v3.py; scripts/v3_calibration.py | tests/test_v3_retrieval.py | calibration/ | 3축 runtime; test 양성 없음; 모델 미탑재 |
| V3-09 | MMR 순서·dynamic stop·λ | P0 | PARTIAL | app/selection.py; app/pipeline_v3.py | tests/test_v3_regressions.py | diagnostics/ | xQuAD 및 독립 coverage cutoff 미구현 |
| V3-10 | 질문별 hypothetical schema | P0 | PARTIAL | app/pipeline_v3.py | tests/test_v3_retrieval.py | ablation_results.csv | 규칙 기반; LLM 생성 변형 미실행 |
| V3-11 | semantic contract와 복합 FK·multi-hop | P0 | PARTIAL | app/contracts.py; app/graph.py | tests/test_v3_regressions.py; tests/test_v3_sql.py | semantic_contract_results.csv; exact_comparison.csv | bounded exact 1 pool; 일반 beam/ILP 없음 |
| V3-12 | 실제 bounded fallback | P0 | PARTIAL | app/pipeline_v3.py | tests/test_v3_retrieval.py | benchmark_details.jsonl | 동기 모델 강제 취소 없음 |
| V3-13 | 10조건 4규모 편향 통제 catalog | P1 | PARTIAL | app/data_v3.py | tests/test_v3_retrieval.py | robustness_results.csv; scale_results.csv | unit shortcut; ambiguous=balanced |
| V3-14 | 50독립 family·5 unseen 평가 | P1 | PARTIAL | benchmark/v3_dataset.py | tests/test_v3_retrieval.py | split_audit.json; dataset_statistics.json | 22그룹만; 독립50 및 5 protocol 미달 |
| V3-15 | 강한 baseline·matched 비교 | P1 | PARTIAL | benchmark/v3_runner.py | tests/test_v3_retrieval.py | benchmark_summary.csv; actual_tokens/ | 동일 contract 단순 baseline 동일 성능; matched sweep 부족 |
| V3-16 | 일관 지표·실제 직렬화 충분성 | P1 | PARTIAL | benchmark/v3_metrics.py | tests/test_v3_retrieval.py | schema_sufficiency_results.csv; paired_bootstrap.csv | ambiguity test 분모0; 전체 요청 지표 미달 |
| V3-17 | 실제 chat tokenizer·완전 집합 예산 | P0 | IMPLEMENTED_AND_VERIFIED | app/contracts.py; scripts/v3_tokens.py | tests/test_v3_retrieval.py | actual_tokens/ | 고정 Qwen tokenizer; root는 byte 추정 |
| V3-18 | 실제 embedding·reranker | P1 | PARTIAL | scripts/v3_models.py | tests/test_extra.py | models/execution_status.json; models/model_comparison.csv | 작은 smoke; full pipeline 일반화 미검증 |
| V3-19a | readonly SQL validator·fixture 실행 | P1 | IMPLEMENTED_AND_VERIFIED | app/sql_validation.py; benchmark/sql_contracts.py | tests/test_v3_sql.py | semantic_contract_results.csv | SQLite synthetic 계약 범위 |
| V3-19b | LLM SQL execution accuracy | P1 | SKIPPED | — | — | execution_status.json | 실제 SQL 생성 LLM 미구성 |
| V3-20 | OpenSearch Engine 실서비스 | P2 | NOT_RUN | app/backends.py; docker-compose.yml | tests/test_v3_backend.py | execution_status.json | transport만 테스트; daemon 이용 불가 |
| V3-21 | 응답 상태·세션 보완 | P2 | PARTIAL | app/api.py; app/models.py | tests/test_v3_retrieval.py | clarification_results.csv | TTL/분산 저장 미구현 |
| V3-22 | ACL·cache·SQL 보안 | P2 | PARTIAL | app/interpretations.py; app/pipeline.py; app/sql_validation.py | tests/test_security_api.py; tests/test_v3_sql.py | tests.log | 운영 인증 및 외부 서비스 보안 미검증 |
| V3-23 | 성능·자원 lifecycle | P2 | PARTIAL | app/pipeline.py; app/retrieval.py | tests/test_extra.py | scale_results.csv | stage 중첩; 통제 부하·memory profile 미완료 |
| V3-24 | 규모·ablation·robustness·bootstrap | P1 | PARTIAL | scripts/v3_benchmark.py; benchmark/v3_runner.py | tests/test_v3_retrieval.py | scale_results.csv; ablation_results.csv; robustness_results.csv; seeds/ | 질문 수와 독립성 제한; 일부 실험 이전 manifest |
| V3-25 | 최적화 정의 및 exact 비교 | P1 | PARTIAL | app/contracts.py; scripts/v3_context_checks.py | tests/test_v3_retrieval.py | exact_comparison.csv | 5개 pool 1건; 전역 최적성 아님 |
| V3-27 | Dashboard v3 탐색 | P2 | PARTIAL | dashboard/app.py | tests/test_extra.py | tests.log | 실제 모델 선택·DAG 시각화 미구현 |
| V3-28 | 필수 회귀 테스트 | P0 | PARTIAL | tests/test_v3_*.py | tests/test_v3_*.py | tests.log | 요청 전체 행렬 아닌 현재 구현 범위 |
| V3-29 | 연구 출처와 구현 차이 | P2 | PARTIAL | docs/v3_algorithm_design.md | — | — | 모든 원 논문 재현 아님 |
| V3-30 | 명령·문서·증거 산출물 | P1 | IMPLEMENTED_AND_VERIFIED | Makefile; benchmark/v3_report.py; docs/v3_*.md | — | final_report.md | 미실행 CSV 생성하지 않음 |
| V3-32 | RQ1–15 근거별 결론 | P1 | PARTIAL | benchmark/v3_report.py | — | final_report.md | 검증 불가 질문 명시 |
