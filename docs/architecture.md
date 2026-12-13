# 아키텍처와 구현 범위

## 설계

비어 있는 저장소에서 시작했다. 요청의 디렉터리별 단일 클래스 구조 대신 `app`의 기능별 Python 모듈로 구성했다. 공통 계약은 Pydantic v2이고 BM25/TF-IDF/실모델·selection·pipeline을 분리하여 실험과 API가 같은 구현을 사용한다. 작은 모듈을 다수의 forwarding 파일로 분리하지 않았다.

```mermaid
flowchart LR
    Q[Query + user session] --> I[Intent and rewrite]
    ACL[Server-side access policy] --> R
    I --> R[BM25 + vector + field paths]
    R --> H[Soft or hard group routing]
    H --> RR[Reranker]
    RR --> A[Ambiguity and interpretation]
    A --> M[MMR and adaptive K]
    M --> G[Validated FK expansion]
    G --> C[Greedy semantic coverage]
    C --> P[Reserve retrieved interpretations when ambiguous]
    P --> B[Minimum metadata then detail budget]
    B --> O[Candidates or clarification]
    C -->|one bounded fallback| R
```

fallback의 실제 구현은 저장된 global retrieval pool을 1회 재검토한다. 새 전체 검색 재실행이나 wall-clock deadline은 아직 구현하지 않았다. 따라서 화살표는 후보 확장 의미이며 반복 질의 생성이 아니다.

## 모듈

- models.py: catalog/columns/evaluation/request/settings/session 계약.
- data.py: seed 기반 500/3k/10k/30k 카탈로그와 1,050개 기본 질문.
- splitting.py: 의미 템플릿 계열·실제 참조 테이블 계열·정규화된 현재 질문의 split 중복 감사와 strict cohort 재배치.
- context.py: 약어 정규화, 최근 사용자 발화 상속, 명시적 수정·제외·전체 범위 처리.
- retrieval.py: BM25, char TF-IDF fallback / SentenceTransformer, RRF, multi-path, metadata tags 또는 kmeans/agglomerative/DBSCAN, CrossEncoder 또는 heuristic rerank.
- selection.py: MMR, score cutoff 7개 모드, ambiguity/clarification, scope/grain 계약을 검사하는 semantic set cover, 해석 대표 선택, 직렬화 prompt budget.
- graph.py: FK 검증·lineage·family 관계; JOIN 확장은 FK graph만 사용.
- providers.py: deterministic mock, OpenAI-compatible/vLLM/Ollama JSON HTTP adapter, OpenSearch BM25 adapter, catalog ID 검증.
- pipeline.py: 14개 전략, feature flags, actual stage counts, ACL filtered results, bounded result cache.
- api.py: search/clarify/catalog/graph/benchmark/health/session reset.
- benchmark: set metrics, checkpoints, sweep, ablation, robustness, concurrency, CI, report/plots.
- dashboard: 7개 연구 화면.

## 신뢰와 권한

API가 받는 X-User-ID는 **로컬 데모 식별자**이고 인증 증명이 아니다. production에는 검증된 OIDC/session subject를 주입해야 한다. 클라이언트가 access level을 보낼 수 없고 공개 API는 public 테이블만 반환한다. 내부 Python `Engine.search(access=...)`는 신뢰된 호출자 전용이다. PK/FK/graph/context 및 domain summary에서 권한 없는 ID를 제거한다. 별도 권한의 cache key를 사용한다. 글로벌 인덱스 통계에는 전체 문서의 빈도 영향이 남으며 테넌트별 물리 인덱스 격리는 미구현이다.

LLM metadata는 JSON 데이터이고 시스템 지시와 분리한다. Mock은 문자열을 실행하지 않으며 외부 호출은 기본 비활성이다. 실제 LLM prompt-injection 성공률을 시험한 것은 아니다. SQL 실행 경로는 없으므로 쓰기 SQL이나 실제 금융 데이터를 다루지 않는다.

## 알려진 구현 한계

- 6단계 concept→domain→type→grain→family→table 전체 DAG traversal은 미완료. metadata multi-tag/cluster group routing만 동작한다.
- 그래프의 semantic/SQL co-occurrence edge 학습 및 관계 추론은 미완료. FK/lineage/family만 지원한다.
- 기간·거래 상태 추출은 제한된 규칙. 모든 clarification slot에 대한 대화 state machine은 미완료.
- information-gain 질문 선택은 uniform-prior log(option count) 근사. 실제 expected information gain 계산이 아니다.
- min/max domain quota 중 최대 quota와 adaptive 대표 보존 구현. v2의 검색된 해석별 대표 예약도 지원한다. 카탈로그 전체에 대한 일반적인 최소 quota 보장 알고리즘은 미완료.
- ambiguity는 domain entropy와 명시적 slot 위주로 구성하며 OOD detector가 아니다. raw retrieval scores를 intent probability로 간주하지 않는다.
- calibrated threshold는 validation sweep에서 선택한 cutoff를 뜻하고 확률 calibration은 아니다.
- OpenSearch는 독립 lexical adapter이며 통합 Engine 선택 backend 연결은 미완료; Compose가 실행된 것으로 주장하지 않는다.
- 모델 다운로드/실모델/CrossEncoder/LLM/실제 tokenizer 실행 검증은 NOT RUN.
- benchmark API는 bounded synchronous 연구 endpoint이고 API 작업 중 다른 사용자 요청을 보장하는 운영 job queue는 없다.
- API session memory는 single process이며 TTL/영속 저장/분산 잠금은 없다.
- RRF와 multi-path는 CPU thread 병렬화, Python GIL 때문에 성능 향상 보장 없음.
- budget packing은 byte 추정으로 보수적이다. Level 1 결과는 스키마 상세 확인 없이 SQL에 사용해서는 안 된다.

## v2 선택과 예산 처리

명확한 질문의 coverage 단계는 `selection.compatible_fact`로 사실 테이블의 활성 상태, 전체 범위 여부, 사업부, 업무 범위와 grain을 검사한다. 개별 업무·비교 질문에서는 하나의 업무 태그를 가진 사실 테이블만 허용한다. 전체 업무 질문에서는 요청 업무를 포함하고 중복 제거 계약이 있는 테이블을 요구한다. 거래 원장은 거래 건별 grain을, 일별 집계는 일별 요청·차원 속성 미요청·`SUM(txn_count)` 계약을 요구한다. 차원 테이블은 별도로 의미 속성과 검증된 FK 연결을 검사한다. 이 규칙은 선언된 메타데이터에 의존하며 실제 행 데이터의 정합성을 검증하지 않는다.

모호한 질문에서는 coverage 축소를 건너뛰고 `preserve_interpretations`가 rerank 풀에서 해석별 최고 점수 대표를 선택한다. 업무 모호성에는 단일 업무 거래 원장, 집계 모호성에는 거래 원장과 거래 요청 로그를 사용한다. 활성 상태·사업부·부분 범위 제외 조건을 적용하며 평가 정답을 참조하지 않는다. 대표를 후보 앞에 배치하고 `interpretation_reserve` 단계로 기록한다. 이 flag는 full 전략에서 기본 활성화되며 ablation으로 끌 수 있다.

예산 처리는 system/query/history 비용을 포함한다. 대표 전체의 Level 1 메타데이터를 먼저 예약한 뒤, 여유가 있으면 Level 2로 확장하고 나머지 후보를 채운다. 최소 대표 전체를 담을 수 없으면 후보 없이 기본 프롬프트와 재질문을 반환하며 `token_count.interpretation_overflow=true`로 표시한다. 기본 프롬프트 자체가 예산보다 큰 경우의 `token_count.overflow=true`와 구분한다. 응답의 `interpretation_preservation`은 요청·유지 그룹 수, 해석 예산 초과 여부, 검색 풀에 한정된 보장 범위를 제공한다. `selected_tables`는 상세 메타데이터를 반환하지만 실제 예산은 `llm_context`의 직렬화 내용에 적용된다.

## 평가 데이터 경로

`scripts/v2_benchmark.py`는 기본 생성 데이터를 diagnostic으로 보존하고 `splitting.strict_split`으로 strict 데이터를 만든다. split별 사업부로 질문·대화·참조 ID를 함께 재배치한다. 감사는 임의의 `template_group` 이름이 아니라 질문 유형의 고정 계열과 실제 참조 테이블의 `table_family`를 검사한다. 정규화된 현재 질문의 표면 중복도 별도 검사한다. 이는 합성 생성기 안에서의 격리이며 임의 자연어의 의미 중복 탐지기는 아니다.

v2 데이터는 `datasets/v2/`, 결과는 `reports/v2/`에 저장한다. 기존 v1 산출물은 유지한다. 실행 구성과 세부 지표는 [v2 프로토콜](../reports/v2/protocol.json), [지표 문서](metrics.md), [후속 보고서](../reports/v2/report.md)를 참조한다.
