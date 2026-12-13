# 관련 연구 조사

조사일: 2026-12-13. 아래 공식 논문/저자 페이지를 확인했다. 이 프로젝트는 원 논문의 벤치마크를 재현한 것이 아니다. MMR/RRF 수식 구현을 제외한 결합 알고리즘은 **Inspired Implementation / Proposed Method**다. 초록·공식 소개만 확인한 논문은 학습 절차/세부 수치 재현을 주장하지 않는다.

| 연구·연도/학회 | 공식 출처와 확인 범위 | 문제 / 핵심 알고리즘 | 적용 / 원 논문과 차이 | 기대 효과 / 한계 |
|---|---|---|---|---|
| CRUSH4SQL, 2023 EMNLP | [논문](https://aclanthology.org/2023.emnlp-main.868/), [저자 코드](https://github.com/imayk/crush4sql), 공식 소개 확인 | 큰 스키마에서 집합 회수; 필요한 가상 스키마를 생성하고 실제 요소를 검색 | multi-path의 가상 컬럼 질의; 여기서는 규칙 생성, LLM collective retrieval 재현 아님 | 의미 경로 확대; 가상 이름은 실제 ID로 사용하지 않음 |
| CQR-SQL, 2022 Findings EMNLP | [논문](https://aclanthology.org/2022.findings-emnlp.150/), 본문 CQR 학습 부분 확인 | 대화 의존성 해소; schema-enhanced reformulation과 consistency 학습 | 최근 사용자 문맥 및 명시적 정정 우선; 학습 없는 규칙 + 선택적 JSON LLM | 생략 질의 개선; 장거리 추론/학습 기반 parser 없음 |
| CORE-T, 2026 EMNLP (저자 페이지 표기) | [저자 페이지](https://ukplab.github.io/emnlp2026-core-t/), [arXiv](https://arxiv.org/abs/2601.13111), 방법 소개 확인 | pooled tables의 coherent set; 목적 metadata, compatibility cache, LLM selection, additive recovery | purpose metadata + FK graph expansion; LLM selection과 row-based compatibility 미구현 | JOIN 차원 복구; 관측된 FK가 없는 관계 추론은 하지 않음 |
| Rethinking Schema Linking, 2026 Findings EACL | [공식 논문](https://aclanthology.org/2026.findings-eacl.236/), 초록/서론 확인 | table-first/column-first 양방향 retrieval, 질문 분해 | 이름·컬럼·설명 경로 fusion; 양방향 반복 전체 재현 아님 | 어휘 불일치 완화; 합성 템플릿 편향 |
| Efficient Context Selection … Adaptive-k, 2025 EMNLP | [논문](https://aclanthology.org/2025.emnlp-main.1017/), [저자 코드](https://github.com/megagonlabs/adaptive-k-retrieval), 공식 설명 확인 | fixed context 낭비; 유사도 분포 기반 단일 패스 threshold | relative/absolute/drop 등 독립 비교; 원 논문의 최적 threshold 재현으로 부르지 않음 | 후보 수 절감; tail 정답 손실 |
| Cluster-based Adaptive Retrieval, 2025 arXiv | [논문](https://arxiv.org/abs/2511.14769), 초록 확인 | 정렬된 query-document 거리의 군집 전환 검출 | score 1차원 agglomerative 2-cluster cutoff; CAR 세부 전환 절차 미재현 | 동적 K; 타이·완만한 분포의 불안정성 |
| Tail-Aware Adaptive-k, 2026 ECML PKDD (arXiv 표기) | [논문](https://arxiv.org/abs/2606.11907), 초록 확인 | knee로 국소 구간을 고른 뒤 EVT goodness-of-fit로 tail onset 검증 | knee만 구현, EVT 검증은 NOT IMPLEMENTED | 분포 기반 cutoff 참고; TAA-k라고 결과를 표기하지 않음 |
| RAPTOR, 2024 arXiv | [논문](https://arxiv.org/abs/2401.18059), [저자 코드](https://github.com/parthsarthi03/raptor), 공식 설명 확인 | embedding→clustering→summary를 재귀 구성, 다층 retrieval | metadata multi-tag + cluster representative; LLM 재귀 요약 없음 | 그룹 탐색; RAPTOR tree 재현 아님 |
| LongLLMLingua, 2023 arXiv | [논문](https://arxiv.org/abs/2310.06839), [Microsoft](https://www.microsoft.com/en-us/research/project/llmlingua/longllmlingua/), 공식 소개 확인 | 긴 프롬프트의 비용·위치 편향, 질의 인지 압축 | metadata level packing만 적용; LM 기반 token deletion 미구현 | 비용 감소; 중요한 JOIN 정보가 level 1에서 빠질 수 있음 |
| AmbiQT, 2023 EMNLP | [논문](https://aclanthology.org/2023.emnlp-main.436/), 본문 ambiguity 유형 확인 | lexical/structural ambiguity에 복수 SQL; LogicalBeam 계획 다양화 | 해석별 table sets 및 interpretation coverage; SQL decoder 없음 | 단일 정답 강제 방지; SQL 결과의 의미 차이 검증 없음 |
| PRACTIQ, 2024 arXiv | [논문](https://arxiv.org/abs/2410.11076), 초록 확인; 학회 판본 미확인 | ambiguous/unanswerable 질의와 clarification 후 SQL 대화 | 4-state 탐지·세션 clarification; 데이터셋 복제/SQL generation 없음 | 무리한 검색 방지; 규칙의 표현 범위 좁음 |
| Probing Ambiguity / AIR, 2026 arXiv | [논문](https://arxiv.org/abs/2610.24248), 초록 확인 | 경쟁 해석을 SQL 실행으로 검증한 후 targeted clarification | metadata-grounded options만 적용; multi-agent 및 SQL adversarial 검증 없음 | 구별 질문의 필요성; 실제 intent resolution 성능은 미검증 |
| Schema Retrieval with Embeddings and Vector Stores…, 2026 Applied Sciences 16(2),586 | [출판사 본문](https://www.mdpi.com/2076-3417/16/2/586), 초록/방법 개요 확인 | hierarchical clustering cutoff, 다국어 query, sample-row enrichment, SQL repair | 다국어 모델 adapter와 cluster cutoff; 터키어/영어 concatenation·SQL repair 없음 | 모델 교체 경로 제공; 한국어 모델 실험은 별도 필요 |
| Finding the Right Tables and Columns, 2026 arXiv | [논문](https://arxiv.org/abs/2607.13311), 초록 확인 | table/column retrieval benchmark; corpus-synthetic query와 hard negatives로 contrastive adaptation | 독립 retrieval metrics 및 hard negatives; fine-tuning 없음 | 학습 데이터 품질의 중요성; 제안된 recall 개선을 본 PoC에 전용하지 않음 |
| MMR, 1998 SIGIR | [저자 PDF](https://www.cs.cmu.edu/~jgc/publication/The_Use_MMR_Diversity_Based_LTMIR_1998.pdf), 수식/본문 확인 | relevance − selected-set 최대 redundancy, greedy 선택 | 표준 수식 + relevance min-max 및 metadata Jaccard; ambiguity-dependent λ는 자체 가설 | 중복 감소; λ와 정규화 민감도 |
| RRF, 2009 SIGIR | [저자 PDF](https://cormack.uwaterloo.ca/cormack/cormacksigir09-rrf.pdf), 수식 확인 | 서로 다른 ranker의 순위 역수 합, k=60 | 동일 수식, configurable k, 1-based ranks | score scale 차이 제거; relevance 확률 아님 |

## 추가 검색 분야

- **Search Result Diversification / Subtopic Retrieval**: [Microsoft diversification survey](https://www.microsoft.com/en-us/research/publication/result-diversification-in-search-and-recommendation-a-survey/) 및 [Multi-dimensional Search Result Diversification](https://www.microsoft.com/en-us/research/publication/multi-dimensional-search-result-diversification/). 다양한 의도와 여러 차원의 중복을 분리한다. 이 PoC의 domain/type/grain/family Jaccard 비교는 간소화된 적용이며 survey의 모든 알고리즘을 구현하지 않는다.
- **Query Intent Disambiguation / Conversational IR**: [Asking Clarifying Questions in Open-Domain Information-Seeking Conversations, SIGIR 2019](https://arxiv.org/abs/1907.06554), 사용자 질의·대화 기반 질문 선택과 facet 평가. 여기서는 rule/metadata options 사용; neural question ranking 미구현.
- **Information Gain-based Clarification**: [ASK, ACL Industry 2025](https://aclanthology.org/2025.acl-industry.63/), retrieval와 aspect를 연결한 clarification. 여기서는 선택지 수의 log를 uniform-prior entropy 대용으로 사용. 실제 사용자 답변 확률이나 기대 retrieval utility를 학습하지 않아 정확한 information gain이라고 주장하지 않는다.
- **Faceted Search**: domain/type/granularity를 facet으로 노출한다. 특정 원전의 알고리즘/연도는 **UNVERIFIED**; 해당 분야의 사용자 탐색 원칙을 적용했으며 논문 재현이 아니다.
- **Learning to Rank**: [Burges, From RankNet to LambdaRank to LambdaMART, MSR TR 2010-82](https://www.microsoft.com/en-us/research/wp-content/uploads/2016/02/MSR-TR-2010-82.pdf). pairwise/listwise relevance 학습과 metric gradient. 본 PoC는 학습 없는 surrogate 또는 optional cross-encoder이므로 LambdaMART 미구현.
- **Hierarchical IR**: RAPTOR 참조. 본 구현은 concept/domain tags와 그룹 대표 TF-IDF 벡터의 soft boost이며 완전한 6단계 DAG 탐색은 미구현.
- **Schema Linking**: 위 bidirectional retrieval 및 corpus-adaptive embedding 연구 참조. FK 검증이 semantic similarity와 별개임을 구현에서 강제한다.
- **Budget-Constrained Retrieval**: Adaptive-k, LongLLMLingua 참조. 실제 전체 prompt 직렬화 비용을 측정하고 metadata를 넣는다. 비용/coverage 전역 최적해가 아닌 greedy packing이다.

## 재현 수준

공식 자료를 확인한 사실과 구현의 재현 수준을 구분한다. 위 외부 연구의 발표 수치를 실험 결과 CSV에 복사하지 않았다. 본 연구 보고서는 현재 저장소에서 실행한 합성 실험만 인용한다. 실모델이 없는 결과는 dense embedding 성능 또는 Cross-Encoder 성능의 근거가 아니다.

## v2 구현에서 확인한 가설과 한계

이 절은 저장소의 후속 실험을 반영한다. 위 문헌의 추가 원문 검증이나 외부 논문의 재현 결과를 뜻하지 않는다. 해석별 최소 메타데이터 예약과 업무 범위 필터는 이 PoC의 자체 규칙이며 AmbiQT·Adaptive-k·LongLLMLingua 등의 원 알고리즘으로 부르지 않는다.

v1에서 다양성을 고려한 후보 선택만으로는 마지막 예산 단계의 해석 보존을 보장하지 못했다. v2는 검색된 해석별 대표의 최소 표현을 먼저 예약하고 남은 예산으로 상세 정보를 채운다. 해석 예약 flag만 끈 구성과 비교한 결과는 다음과 같다. 같은 행의 두 수치는 같은 v2 코드·데이터에서 측정했다.

| 평가 | 해석 커버리지: 예약 꺼짐 → 켜짐 | 평균 후보: 예약 꺼짐 → 켜짐 | full Recall |
|---|---|---|---|
| strict, 426문항 | 56.08% → 75.13% | 1.64 → 1.89 | 98.39% |
| diagnostic, 350문항 | 74.40% → 98.41% | 1.50 → 1.63 | 99.33% |

해석 커버리지와 Recall의 분모는 다르다. 정의와 통계 한계는 [평가 지표](metrics.md)에 명시했다. 이 결과는 최소 표현 예약이 해당 합성 설정에서 해석 손실을 줄였다는 근거다. strict의 누락 해석 94건과 diagnostic의 4건은 모두 rerank 풀에서 정답 집합을 찾지 못한 사례였다. 예산 예약으로 상위 검색 단계의 누락을 복구할 수는 없다.

또한 여러 업무 태그가 있는 테이블을 개별 업무 집계의 유효 원천으로 취급하면 의미 커버리지를 과대평가할 수 있었다. v2는 개별 업무·비교와 전체 업무 집계의 scope/grain 계약을 구분한다. 메타데이터 계약 검사는 실제 행의 중복·업무 귀속·JOIN 의미를 증명하지 않으므로 실데이터 또는 실행 가능한 SQL 검증이 후속 과제다.

엄격 분리는 생성기에서 정의한 의미 계열·참조 테이블 계열·정규화 질문의 교차 split 중복을 차단한다. 그러나 strict 시험은 독립 템플릿 계열 3개에 한정되며, diagnostic은 템플릿 중복이 남는다. 5,432건의 검색 실행을 독립 사용자 의도 5,432개의 검증으로 해석하지 않는다. 평가 프로토콜은 [고정 구성](../reports/v2/protocol.json)과 [분할 감사](../reports/v2/split_audit.json), 상세 결과는 [v2 보고서](../reports/v2/report.md)에 있다.

v2 실험은 CPU TF-IDF·heuristic reranker·UTF-8 바이트 비용 추정 경로다. 실제 임베딩·cross-encoder·토크나이저·LLM·SQL 정확도는 NOT RUN이다. 이 실험만으로 Dynamic MMR의 우월성, 실제 LLM 토큰 절감, 대형 실카탈로그 일반화를 주장하지 않는다. v1의 규모·robustness 결과와 v2의 선택/예산 변경 효과는 구분한다.
