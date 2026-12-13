# 평가 지표

명확하고 답변 가능한 질문을 Q, 예측 집합을 P, required set을 R, 유효 대체 집합들을 A라 한다.

- Recall: max over a∈A |P∩a|/|a|. A가 없으면 R 사용. ambiguity/unanswerable는 NA.
- Precision: |P∩union(A)|/|P|. 가능한 유효 테이블은 모두 relevant로 인정한다.
- F1: 2PR/(P+R), MRR: 첫 relevant rank의 역수.
- NDCG: binary relevance DCG / ideal DCG. Hit: relevant 하나 이상 존재.
- All-table recall: 명시적 required_tables가 모두 포함된 비율. 대체 집합만 있는 질문은 NA.
- Valid-set success: ∃a∈A, a⊆P. Exact: ∃a∈A, a=P.
- Interpretation coverage: 각 해석의 대체 정답 집합 중 하나가 완전히 포함된 해석 수 / 전체 해석 수.
- Domain recall: |predicted domains∩expected domains|/|expected domains|.
- Domain coverage: 맞게 포함된 고유 domain 수. Irrelevant domain ratio: 예상 외 domain / 검색 domain.
- Semantic coverage: expected concepts와 필요한 dimension 속성의 합집합 중 회수한 비율. SQL 의미 정합성 보장은 아니다.
- Intra-list diversity: domain Jaccard 거리의 모든 pair 평균. Redundancy: 1−고유 family 수/후보 수.
- Context resolution: 추출된 domain set과 expected domain set 일치. Multi-turn: 해당 subset의 valid-set success. switch/correction/stale는 by_question_type.csv의 동일 지표를 사용.
- Ambiguity precision/recall/F1: 실제 ambiguity 라벨에 대한 binary 측정. False clarification은 명확한 질문에서의 비율, missed clarification은 모호한 질문에서의 비율.
- Clarification accuracy: retrieve/clarify/abstain action 일치율. Unanswerable accuracy는 unanswerable subset의 탐지율(전체 정확도로 오해하지 않음).
- Candidate reduction baseline: 1−mean(final count)/mean(baseline count). Catalog reduction: 1−final count/catalog count. 두 분모를 구분한다.
- Token reduction: 1−mean(final metadata cost)/mean(baseline metadata cost). system/query/history/metadata를 별도 기록한다. fallback은 UTF-8 bytes이며 actual tokenizer token 수가 아니다.
- p50/p95/p99는 실제 요청 wall time. 초기 인덱스 구성은 별도 기록. serial throughput는 1000/평균 ms; concurrency 실측 throughput는 requests/전체 elapsed다.
- Peak memory는 프로세스 high-water RSS, index bytes는 sparse TF-IDF 배열만의 크기다. embeddings/graph/BM25 전체 메모리 크기라고 부르지 않는다.
- 단계 recall/count는 같은 gold를 매 단계 ID 집합에 적용하여 기록한다.

95% CI: test의 template_group별 block bootstrap 1,000회, 동일 query_id에 대한 paired differences. 같은 생성 규칙·사업부를 공유하는 데이터이므로 이 CI는 실제 사용자 질문 모집단의 신뢰구간이 아니다. 여러 seed의 catalog 잡음 변경은 질문 의도의 독립 표본을 늘리지 않는다.

## v2 평가 프로토콜과 분모

두 프로토콜은 같은 500개 합성 테이블에서 실행하지만 질문 분포가 다르다. 결과를 합쳐 하나의 평균으로 해석하지 않는다. v2는 기본 파라미터와 비교 구성을 시험 실행 전에 고정했으며, validation split을 이용한 추가 튜닝은 수행하지 않았다.

| 프로토콜 | train / validation / test | 시험 범위 | 해석 |
|---|---|---|---|
| strict | 204 / 420 / 426 | 후속 질문·업무 모호성·차원 조인의 3개 템플릿 계열 | 감사 기준상 템플릿·참조 계열 분리, 분포 이동 시험 |
| diagnostic | 350 / 350 / 350 | 기존 20개 질문 유형 | 템플릿 중복이 있는 전체 유형 회귀 진단 |

감사는 required/optional/hard-negative 및 모든 대체 정답·해석 집합의 실제 테이블 계열을 확인한다. 질문 유형의 의미 계열과 사업부·업무·날짜·요청 어미를 정규화한 현재 질문도 split 간 겹치지 않아야 한다. strict는 이 검사를 통과했고 diagnostic은 통과하지 않았다. 표면 감사는 현재 질문에 적용하며 전체 대화의 임의 의미 동등성을 보장하지 않는다. [감사 결과](../reports/v2/split_audit.json)에 충돌과 분할별 유형을 기록했다.

7개 구성 × (426 + 350)문항 = 5,432건의 검색을 실행했다. Recall 평균은 비모호하고 정답이 있는 문항, interpretation coverage 평균은 정답 해석 집합이 있는 문항, candidate count 평균은 전체 시험 문항이 분모다. CSV의 `queries`는 전체 실행 문항 수이며 모든 지표의 유효 표본 수가 아니다. 결측 지표는 JSON에서 null로 저장하고 평균에서 제외한다.

strict 시험에는 템플릿 계열이 3개뿐이고 Recall에는 모호성 계열이 제외되어 더 적은 계열이 기여한다. 따라서 block bootstrap 구간만으로 일반화나 유의성을 강하게 주장할 수 없다. paired bootstrap 파일의 기준은 `reranker@100`이며, 해석 예약 ablation의 커버리지 차이에 대한 별도 유의성 검정은 수행하지 않았다.

## 해석 보존 진단

API의 `interpretation_preservation.requested_groups`와 `retained_groups`는 검색 풀에서 선택한 대표 그룹 수다. 이 값이 같아도 정답 해석을 검색 풀에서 놓쳤다면 gold 기반 interpretation coverage는 1보다 작을 수 있다. 예산 부족으로 최소 대표를 모두 담지 못한 경우 `interpretation_preservation.overflow`가 true이며 후보 없이 재질문한다. 이는 clarification action 정확도와 별도로 평가해야 한다.

`interpretation_failures.json`은 full 구성의 누락된 정답 해석별로 다음 원인을 기록한다.

- `missing_from_reranked_pool`: 해당 해석의 유효 정답 집합 중 어느 것도 rerank 풀에 완전히 포함되지 않았다. retrieval/routing/rerank 중 어느 단계가 원인인지는 이 분류만으로 구분하지 않는다.
- `selection_or_budget`: rerank 풀에는 유효 집합이 있었지만 최종 후보에서 사라졌다.

v2에서 strict는 전자 94건·후자 0건, diagnostic은 전자 4건·후자 0건이었다. 이는 **누락된 해석 수**이며 실패 문항 수가 아니다. 검사 설정에서 후자 0건이라는 관측은 모든 예산·모든 카탈로그에 대한 보장이 아니다.

재현 명령은 `.venv/bin/python scripts/v2_benchmark.py`다. [실행 구성](../reports/v2/protocol.json), [측정 결과](../reports/v2/report.md), [실패 상세](../reports/v2/interpretation_failures.json)를 함께 확인한다. 실제 토크나이저·LLM·SQL 평가는 NOT RUN이며 v1의 30,000개 규모 측정은 v2 검증으로 전용하지 않는다.
