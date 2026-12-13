# v3 알고리즘 및 구현 경계

## 초기 후보와 reranking

해석 키는 concept, domain set, unit, overlap group, transaction/request semantics다. 물리 테이블 수와 해석 수를 분리한다. `global`, `global_plus`, `group_rrf`, `adaptive`를 비교한다. 그룹별 minimum/maximum과 전체 상한을 적용하고 공유 후보는 한 번 센다. adaptive는 evidence 기반 순서 조정이며 학습된 최적 예산 배분은 아니다.

`global/group/fusion/reserve/threshold` rerank를 제공한다. 그룹별 반복 rerank의 입력 수를 비용에 포함한다. 그룹 retrieval은 같은 점수 벡터에서 그룹별 후보를 예약하므로 각각 독립 ANN 검색을 수행하는 시스템과 다르다.

## Routing

hard/beam은 점수 계산 전 postings를 제한한다. flat/post/soft/hybrid는 전체 허용 카탈로그를 점수화하므로 계산 절감으로 주장하지 않는다. beam은 경로 단어 일치 휴리스틱이다. post/soft/hybrid의 차이가 약하고 일부 조건에서 같아진다.

## 문맥과 ambiguity

명시 사용자 입력을 slot delta로 적용하고 assistant 메시지를 사실로 승격하지 않는다. domain 교체가 metric/dimensions/status를 지우지 않는다. reset은 별도다. 현재 규칙은 합성 한국어 업무 표현과 알려진 사업부에 제한된다.

runtime ambiguity는 domain/data type/scope 세 축이다. 요청한 9개 모호성의 독립 판별은 미완료다. logistic/gradient boosting calibration은 별도 실험이며 runtime에 탑재하지 않았다. test에 ambiguity 양성이 없어 판별 성능은 검증되지 않았다.

## 선택과 계약

고정 λ, 선형 λ, 구간 λ와 Adaptive→MMR, MMR→Adaptive, utility stopping을 제공한다. 후자의 adaptive 단계는 MMR의 순서를 유지한다. constrained/coverage 경로는 계약 완성과 해석 예약을 활용하며 독립 xQuAD 구현은 아니다. **xQuAD는 NOT_IMPLEMENTED**다.

선택 목적은 관련도 및 해석/의미 요구 충족을 높이면서 후보 수와 직렬화 비용을 줄이는 것이다. 실행 집합은 fact의 범위·집계·dedup 계약을 만족하고 검증된 FK 경로로 필요한 dimension을 연결해야 한다. 복합 FK는 목적지 PK 전체와 타입이 일치해야 하며 many-to-many는 자동 승인하지 않는다.

Greedy는 완성 가능한 fact별 경로 집합 중 최소 테이블 수, 동률은 관련도로 고른다. weighted는 컬럼 수를 비용 대용으로 쓴다. 작은 풀의 exact는 최대 12개에서 최대 6개 조합만 탐색한다. 이는 큰 카탈로그 전역 최적성 증명이 아니다. 일반 beam/ILP optimizer는 미구현이다.

## 예산과 fallback

실제 messages(system/history/user schema)를 직렬화한 후 chat template tokenizer가 있으면 그 길이로 측정한다. 없으면 명시된 UTF-8 추정치를 사용한다. 생성 예약량을 더해 예산을 검사하고 완전한 집합이 들어가지 않으면 빈 실행 context와 BUDGET_EXCEEDED를 반환한다. 예산에서 제외된 집합은 selected_table_sets에도 남기지 않는다.

Fallback은 누락 해석의 허용 테이블에 실제 재검색을 한다. 횟수·deadline이 제한되며 재검색 비용을 기록한다. 동기 모델 호출 자체를 강제 중단하는 deadline은 아니다. 일부 단계 latency는 겹치는 구간을 포함하므로 더해서 전체 시간을 계산하지 않는다.

## 출처와 차이

- [E5 model card](https://huggingface.co/intfloat/multilingual-e5-base): query/passage prefix와 정규화 사용.
- [BGE-M3 model card](https://huggingface.co/BAAI/bge-m3): 현재 smoke는 dense embedding만 사용한다.
- [BGE reranker model card](https://huggingface.co/BAAI/bge-reranker-v2-m3): CPU CrossEncoder smoke.
- [xQuAD 논문 기록](https://eprints.gla.ac.uk/44352/): 관련 연구 참고이며 구현했다고 주장하지 않는다.
- [OpenSearch bool query](https://docs.opensearch.org/2.19/query-dsl/compound/bool/), [Bulk API](https://docs.opensearch.org/2.19/api-reference/document-apis/bulk/): backend의 metadata filter와 upsert 계약.
