# v3 아키텍처

```mermaid
flowchart TD
  A[Search / Clarify / Dashboard] --> B[Structured Conversation State]
  B --> C[Intent + query-specific schema terms]
  C --> D[ACL-filtered interpretation index]
  D --> E[Six-level metadata DAG routing]
  E --> F[Subset BM25 + TF-IDF or embedding scoring]
  F --> G[Interpretation reservations and reranking]
  G --> H[Ambiguity decision]
  H --> I[MMR and selection]
  I --> J[Semantic contracts and validated FK paths]
  J --> K[Atomic serialized chat context budget]
  K --> L[Clarification / Ready / Abstain]
  G --> M[Bounded missing-group retrieval]
  M --> G
```

`Engine.search`는 `full_v3`, `structured_baseline`만 `pipeline_v3.py`로 보낸다. 이전 전략은 legacy context extractor로 유지한다. 공유 graph/backend/cache 안전성 수정은 양쪽에 적용된다.

InterpretationIndex는 concept→domain→type→grain→family→table postings를 만들고, 다중 도메인 테이블을 여러 경로에 등록한다. ACL view는 허용 테이블만으로 멤버와 대표 벡터를 만든다. 현재 routing은 메타데이터 기반이며 저장된 대표 벡터를 신경망 beam scoring에 사용하지 않는다.

대화 상태는 slot별 값·출처 turn·신뢰도·갱신 시각·상태와 delta를 저장한다. API는 사용자/session별 lock으로 갱신을 직렬화한다. clarification은 원래 검색 설정과 미해결 slot을 보존한다. `/search`와 `/clarify` 모두 debug가 꺼져 있으면 상세 trace를 숨긴다. 세션은 프로세스 메모리에 있으며 만료·분산 저장·실제 인증은 제공하지 않는다.

Local/OpenSearch backend는 lexical retrieval을 담당하며 dense fusion은 로컬이다. OpenSearch에는 ACL/filter를 전달하고 로컬 허용 집합을 재검사한다. 실제 서버 통합은 NOT_RUN이다. v3 검색 캐시는 비활성화해 요청별 비용을 분리한다. Engine.close가 executor/backend를 닫는다.
