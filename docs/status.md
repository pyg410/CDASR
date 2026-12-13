# Phase별 상태와 미완료 항목

각 Phase에 구현/검증을 연결했다. 기본 실행 경로는 CPU fallback이고 optional provider의 실행 가능성을 실험 완료와 동일시하지 않는다.

| Phase | 상태 | 코드 / 검증 |
|---|---|---|
| 1 저장소/아키텍처 | 완료 | 기존 LICENSE 외 소스 없음 확인; architecture.md |
| 2 데이터 | 부분 완료 | data.py, 500/3k/10k/30k 생성·1,050 질문. seed/대형 transfer count 검증. v2 엄격 프로토콜에서 실제 참조 테이블 계열·의미 템플릿 계열·현재 질문 중복 격리 감사 통과. 전체 유형 diagnostic은 격리되지 않음 |
| 3 Baselines | 로컬 완료 / 실모델 미검증 | BM25, TF-IDF fallback, RRF, model adapters. 전략·수식 테스트 |
| 4 Metrics/runner | 완료 | set-aware metrics, question-type/stage metrics, checkpoint, fingerprints. 대체 정답 평가 테스트 |
| 5 Context | 규칙 완료 / LLM 미검증 | inheritance/switch/correction/stale user window. JSON provider. 문맥 테스트 |
| 6 Hierarchy/multipath | 부분 완료 | 7 paths, metadata/3 cluster 선택, soft/hard routing. 전체 6-level DAG 미구현 |
| 7 Diversity | 부분 완료 | 5 similarity, MMR λ, dynamic λ, max quota, adaptive 대표 보존. 일반 최소 quota 미구현 |
| 8 Ambiguity/clarification | 부분 완료 | 4 states, entropy/domain aggregates, rule/LLM adapter/uniform-entropy question heuristic. 모든 slot 대화 처리·LLM 성능 미검증 |
| 9 Adaptive K | 완료(근사 알고리즘) | 7 modes, tie/empty/single/min-max 테스트. calibrated는 validation cutoff이며 intent 확률 아님 |
| 10 Graph/coverage | 부분 완료 | validated FK/lineage/family, 1/2 hop, greedy semantic cover. semantic/SQL co-occurrence edge·실행 의미 검증 미구현 |
| 11 Budget | 완료(추정 경로) | 3 levels, full prompt 비용/overflow 테스트. real tokenizer adapter 미실행 |
| 12 Full pipeline | 부분 완료 | flags, bounded 1 pool retry, actual stage count. wall-clock deadline/global requery 미구현 |
| 13 API/dashboard | 로컬 검증 | FastAPI TestClient, session isolation/clarify; Streamlit AppTest. Compose config 검증, daemon unavailable로 서비스 NOT RUN |
| 14 Tests/security | 완료(로컬 범위) | algorithms/ACL/graph/prompt-data/session/generation/dashboard 테스트. production auth 및 actual LLM adversarial safety 미검증 |
| 15 Benchmarks | 실행 | 350 test × 41 configs; validation 350 baseline sweep 및 60 parameter sweep; robustness 60×9; scale 60×4×3; seeds 7/19 추가 표본; concurrency 1/10/50 |
| 16 Report | 생성 스크립트 및 실행 결과 | final_report.md, failure_analysis.md, CSV/JSONL/PNG. 실모델/SQL 결과 생성하지 않음 |

## 추가 요청 중 NOT RUN / 미구현

- 실제 BGE/E5/CrossEncoder 및 tokenizer: 모델을 다운로드하지 않았으며 adapter만 있다. CPU fallback 결과와 동일시하지 않는다.
- OpenSearch: 독립 backend adapter와 Compose 구성. Engine 통합 선택 및 서비스 실행 미검증.
- LLM rewrite/clarify: JSON adapter가 있지만 실제 endpoint 미설정으로 NOT RUN.
- End-to-end SQL: 실모델 미설정, SKIPPED. Mock SQL 실행 정확도는 생성하지 않는다.
- 전체 하이퍼파라미터 조합/full sweep: CLI 지원, 이번에는 λ/adaptive threshold/ambiguity threshold의 일부 검증 sweep만 실행. 이외 값들은 설정 기본값이다.
- 독립/실제 금융 질의 데이터: 없음. 합성 문항·정답·distractor 구조 편향을 보고서에 명시.
- 실제 tenant auth, metadata row/column security, persistent session store, distributed index/cache invalidation: 운영 보강 필요.
- α/β/ε 제약 최적화 solver: 미구현. 경험적 recall/candidate Pareto frontier만 제공.

정확한 완료 판정은 코드와 파일별 manifest의 표본 수·설정에 따른다. 모든 요청 사항을 완전 구현했다고 주장하지 않는다.

추가 검증: SQLite의 작은 synthetic row fixture로 `COUNT(ledger)=3`, `COUNT(daily)=2`, `SUM(daily.txn_count)=3`, 중복 request `COUNT=6`과 `COUNT DISTINCT=3`의 차이를 테스트했다. 이는 데이터 집계 계약 테스트이며 LLM SQL execution accuracy는 아니다. 전체 테스트는 v2 추가 후 44개다. 마지막 API 수정은 세션별 lock을 적용하여 서로 다른 세션 검색이 전역 lock에 의해 직렬화되지 않게 했다.

Checkpoint 재개, 마지막 JSONL 불완전 쓰기 복구, 설정 변경 시 재개 거부, 표준 JSON null 직렬화도 자동 테스트로 검증했다.

## v2 후속 보완

`app/splitting.py`가 그룹 이름과 독립적으로 split 중복을 검사한다. 동일한 현재 문장을 쓰는 명시 질문과 문맥 override 유형을 한 계열로 묶었다. 엄격 시험에는 후속 질문·업무 모호성·차원 조인의 3개 계열만 있어 분포가 전체 유형 진단과 다르다.

`preserve_interpretations`는 모호한 질문의 검색된 업무/집계 해석별 최소 스키마를 먼저 토큰 예산에 배정한다. 모든 최소 표현을 담지 못하면 `interpretation_preservation.overflow`를 반환하고 재질문한다. 이 최소 보장은 검색 풀에만 적용된다. `compatible_fact`는 통합 테이블의 태그 집합만으로 개별 업무 집계/비교의 의미 충족을 판단하던 문제를 제한한다.

재현: `.venv/bin/python scripts/v2_benchmark.py`. 결과는 `reports/v2/`, 데이터는 `datasets/v2/`에 저장한다. 기존 보고서/대형 카탈로그 측정은 수정 전 v1 결과이며 v2 성능으로 간주하지 않는다.
