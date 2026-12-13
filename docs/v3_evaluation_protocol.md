# v3 평가 프로토콜

Frozen protocol: `reports/v3/evaluation_protocol.json`. 실행 당시 정확한 설정은 각 디렉터리의 manifest가 기준이다. 기본값 변경과 오류 수정은 test tuning과 구별하며 최신 실행의 해시를 기록한다.

- 총 154개, train 56 / validation 49 / test 49. 22개 수작업 operation group이 공통 primitives를 공유한다.
- test는 7개 작업 그룹, answerable 42개와 unanswerable 7개다. 모호성 양성 표본은 없다.
- source/schema cohort 및 정확/정규화 문장·template·family·conversation·paraphrase 충돌을 감사한다. 50개 독립 semantic family 또는 5종 unseen protocol 달성으로 해석하지 않는다.
- gold는 `benchmark/v3_dataset.py`의 명시 요구 테이블·컬럼·join label이다. runtime retrieval에 gold를 전달하지 않는다.
- 기본 backend는 TF-IDF + BM25 및 heuristic reranker. 모델 smoke와 혼합하지 않는다.
- 비교는 현재 질문, 대화 연결, 규칙 rewrite, structured fixed K=1/2/5/10/20, domain/per-group, full v2/v3다. structured K=2 reference를 사전 지정했다.
- root 실험의 8192 예산은 tokenizer 미설정 시 UTF-8 추정 단위다. Fixed K=20의 overflow를 retrieval 열세로 주장하지 않는다. `actual_tokens/`는 동일 pinned Qwen tokenizer와 8192 input+generation 포함 예산, 512 generation reserve를 사용한다.
- Recall/precision은 동일 acceptable set을 기준으로 계산한다. 충분성은 실제 직렬화 context에서 컬럼/join을 읽는다. 정의되지 않은 지표는 null과 유효 분모를 남긴다.
- bootstrap은 template group 단위다. 그룹 7개에서 CI가 좁거나 퇴화해도 일반화 증거가 강해지는 것은 아니다. paired CSV의 reference는 structured_fixed@2다.
- 규모 500/3k/10k/30k, seed 42/61/79, ablation, 조건별 robustness를 실행한다. 동일 질문을 재사용하므로 seed 반복은 독립 질문 재현이 아니다.
- latency는 관측값이며 모델 다운로드/다른 실험과 자원 경합 가능성이 있다. 통제된 운영 p95 또는 downstream 비용 효용 검증으로 주장하지 않는다.

SQL fixture의 semantic contract 검증과 LLM이 생성한 SQL execution accuracy는 별도다. 후자는 LLM이 구성되지 않아 SKIPPED다. 실제 OpenSearch 프로세스 연동은 NOT_RUN이다.

## 추가 공정성 점검

`reports/v3/contract_baseline/`는 최초 holdout 실행 이후 추가한 진단이다. 동일 구조화 문맥과 semantic contract를 유지하고 그룹 검색/routing/가상 스키마/MMR/fallback을 비활성화한 simple_contract@2가 full_v3와 동일한 Recall 1.0, 후보 1.142857, 충분성 1.0을 보였다. 따라서 이 holdout에서 복잡한 검색 구성의 추가 효과는 입증되지 않았다. 사전 등록 비교로 취급하지 않으며 matched-recall sweep은 여전히 부족하다.
