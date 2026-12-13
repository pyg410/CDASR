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
