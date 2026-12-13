# v3 알려진 한계

전체 요청은 PARTIAL이며 아래 공백을 완료로 표시하지 않는다.

1. **데이터 독립성**: 22개 compositional group, test 7개다. 50개 독립 template 및 unseen-domain/schema/intent/conversation/paraphrase 5종 별도 검증을 충족하지 못했다.
2. **편향**: core fact와 noise의 unit/scope 차이가 쉬운 단서다. 품질 메타데이터를 균형화해도 모든 편향이 사라지지 않는다. ambiguous catalog 조건은 balanced와 동일해 독립 stress 조건이 아니다.
3. **ambiguity**: runtime 3축 규칙만 구현했고 9종 모델 비교와 양성 test 검증이 없다. calibration 수치가 작아도 판별력이 검증된 것이 아니다.
4. **알고리즘**: adaptive allocation은 가중 순서, beam은 단어 휴리스틱이다. 독립 coverage cutoff/xQuAD/일반 beam 또는 ILP set optimizer는 없다. lambda 개선 근거도 없다.
5. **모델**: pinned E5/BGE 실행은 작은 합성 smoke다. full pipeline·전체 규모·공정한 real model 비교와 truncation sensitivity는 미검증이다.
6. **SQL**: readonly validator와 fixture 계약 실행만 검증했다. LLM SQL 생성, execution accuracy 및 실제 금융 DB 일반화는 SKIPPED다.
7. **OpenSearch**: transport 계약 테스트만 있다. 실제 daemon 실행, incremental/delete一致성 및 remote index generation cache 무효화는 미검증이다.
8. **성능**: 일부 stage latency가 겹친다. 모델 호출을 중단하는 hard deadline은 없다. 성능 측정에는 초기화 및 자원 경합이 개입할 수 있다.
9. **서비스**: 메모리 세션, demo identity, 단일 프로세스 PoC다. TTL/분산 세션/실제 인증/운영 부하·보안 검증은 없다. catalog 내용 변경 시 index는 재생성해야 한다.
10. **공정한 비교**: legacy와 v3의 context serialization 및 contract 단계가 다르다. v3 우위 전체를 그룹 검색이나 MMR 한 요소의 효과로 귀속할 수 없다. 동일 contract를 가진 단순 baseline에서는 full v3와 동일 결과였다. matched-budget/recall 분석은 추가로 필요하다.

구체적 증거와 잔여 범위는 [추적표](v3_requirements_traceability.md), 실패는 [failure analysis](../reports/v3/failure_analysis.md)를 참조한다.

## 추가 공정성 점검

`reports/v3/contract_baseline/`는 최초 holdout 실행 이후 추가한 진단이다. 동일 구조화 문맥과 semantic contract를 유지하고 그룹 검색/routing/가상 스키마/MMR/fallback을 비활성화한 simple_contract@2가 full_v3와 동일한 Recall 1.0, 후보 1.142857, 충분성 1.0을 보였다. 따라서 이 holdout에서 복잡한 검색 구성의 추가 효과는 입증되지 않았다. 사전 등록 비교로 취급하지 않으며 matched-recall sweep은 여전히 부족하다.
