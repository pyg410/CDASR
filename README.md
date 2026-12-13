# Context-Aware Diversity-Preserving Adaptive Schema Retrieval

금융 스키마 검색을 비교하는 실행 가능한 Python 3.12 연구 PoC. 실제 금융 데이터·개인정보·유료 API 없이 실행한다. 기본은 **TF-IDF fallback / heuristic reranker / deterministic mock**이며 실모델 성능과 구분한다.

## 실행

```bash
make setup
make generate-small        # 500 tables, 1,050 evaluation queries
make test
make benchmark-quick       # test split 350 questions, 14 strategies / fixed K variants
make ablation              # 11 feature removals
make robustness            # 9 perturbation conditions, 60 test questions
make latency               # concurrency 1/10/50, cache on/off
make report
make api                   # http://127.0.0.1:8000/docs
make dashboard             # http://127.0.0.1:8501
```

`uv`와 Python 3.12가 필요하다. requirements.lock은 실제 검증 환경의 패키지 버전이다. `.env.example`는 설정 참고용이며 자동 로딩하지 않는다. 환경변수는 `export CDASR_...`로 설정한다. `make setup`은 다운로드가 필요하지만 설치 후 기본 실행에는 네트워크가 필요 없다.

```bash
make generate-medium       # 3,000
make generate-large        # 10,000, 이체 관련 3,000개 이상
make generate-xl           # 30,000
.venv/bin/python -m app.cli benchmark --size large --out reports/large
.venv/bin/python -m app.cli tune --limit 60 --out reports
.venv/bin/python -m app.cli ablation --settings reports/selected_settings.json --no-resume
.venv/bin/python -m app.cli tune --full-sweep --out reports/sweep
make benchmark-full
```

`make benchmark-quick`과 `make ablation`은 reports의 주 비교 결과를 새로 실행한다. 중단된 동일 설정 실행을 재개하려면 `--no-resume` 없이 해당 CLI를 실행한다. 전체 재현 절차는 `scripts/reproduce.sh`에 있다.

`--limit`는 split별 문항 수 제한, `--seed`는 재현 seed, `--out`은 결과 디렉터리다. code/data/settings fingerprint가 변경되면 기존 checkpoint 재개를 거부한다. 새 out 또는 `--no-resume`으로 재실행한다. JSONL은 문항마다 flush한다.

## API 예시

```bash
curl http://127.0.0.1:8000/search -H 'Content-Type: application/json' \
  -d '{"query":"다온 연령대별 오픈뱅킹 이체 금액","session_id":"demo","retrieval_strategy":"full","token_budget":8192}'
```

`POST /search`, `/clarify`, `/benchmark`, `GET /catalog/tables`, `/catalog/tables/{id}`, `/catalog/graph/{id}`, `/benchmark/results`, `/health`, `DELETE /sessions/{id}`. 상세 계약은 Swagger에서 확인한다. 14개 strategy는 app/models.py의 STRATEGIES 참조.

## 실모델 선택

```bash
uv pip install --python .venv/bin/python -e '.[models]'
export CDASR_EMBEDDING_BACKEND=sentence_transformers
export CDASR_MODEL_ID=intfloat/multilingual-e5-base
export CDASR_RERANKER_BACKEND=cross_encoder
export CDASR_RERANKER_MODEL=BAAI/bge-reranker-v2-m3
export CDASR_DEVICE=cpu
# CDASR_MODEL_REVISION에 검증한 commit revision을 지정한다.
# CDASR_TOKENIZER_ID에 downstream 모델 tokenizer를 지정하면 실제 token count 사용.
make benchmark-quick
```

모델 실패를 조용히 TF-IDF로 치환하지 않는다. 설정을 명시적으로 변경하고 별도 out으로 실행한다. OpenAI-compatible/vLLM은 `CDASR_LLM_PROVIDER=openai` 또는 `vllm`, base URL은 `/v1`까지 지정. Ollama는 provider `ollama`. `llm_rewrite`, `llm_clarify` feature flag로 선택한다. 외부 endpoint는 기본 차단이고 합성 데이터 전송을 명시적으로 허용할 때만 설정한다. 키는 `LLM_API_KEY` 환경변수로만 읽는다.

## Docker / OpenSearch

```bash
docker compose up --build
```

OpenSearch는 loopback으로 제한한 개발 서비스다. `app.providers.OpenSearchBackend`는 bulk index 및 ACL-filtered BM25를 제공한다. 현재 Engine은 local backend이고 OpenSearch와 자동 연결되지 않는다. Docker/서비스 통합은 이 실행에서 NOT RUN이다.

## 결과 및 제약

- [최종 보고서](reports/final_report.md), [단계별 구현 상태](docs/status.md)
- [아키텍처·보안 경계](docs/architecture.md), [관련 연구](docs/research.md), [지표 정의](docs/metrics.md)
- benchmark_summary.csv, benchmark_details.jsonl, stage_metrics.csv, by_question_type.csv, ablation_results.csv, robustness_results.csv, latency_results.csv, paired_bootstrap.csv, failure_cases.jsonl 및 PNG 6종.

이 PoC는 운영 서비스가 아니다. API identity는 인증 없는 로컬 데모이며 session은 프로세스 메모리에 저장된다. metadata/graph/context ACL 필터 테스트를 제공하지만 실제 신경망 prompt-injection 안전성을 보증하지 않는다. SQL 실행 정확도는 실모델 없이 SKIPPED 처리한다. 합성 template의 의미적 중복과 깨끗한 정답 metadata 편향 때문에 실제 금융권 일반화 성능으로 해석할 수 없다. 미구현 항목을 status.md에 명시했다.

## v2 평가 신뢰도 보완

```bash
.venv/bin/python -m pytest -q
.venv/bin/python scripts/v2_benchmark.py
```

[후속 보고서](reports/v2/report.md), [분할 감사](reports/v2/split_audit.json), [사전 고정 구성](reports/v2/protocol.json). 500개 테이블의 엄격 분리 시험과 전체 유형 진단을 따로 기록한다. 모호한 해석별 최소 메타데이터 예약과 개별 업무 집계 범위 검증을 추가했다. 기존 `reports/final_report.md`는 수정 전 v1 결과다.

## v3 연구 개선 경로

v1/v2 결과를 보존하고 `full_v3` 및 `structured_baseline` 경로를 추가했다. v3는 구조화 문맥, 해석별 초기 후보, 사전 routing, semantic contract 및 실제 직렬화 예산을 사용한다. 전체 v3 요청의 구현 상태는 **PARTIAL**이며 모델 smoke와 SQL 계약 실행을 end-to-end SQL 정확도로 해석하지 않는다.

- [검토](docs/v3_review.md) · [아키텍처](docs/v3_architecture.md) · [알고리즘](docs/v3_algorithm_design.md)
- [평가 프로토콜](docs/v3_evaluation_protocol.md) · [한계](docs/v3_known_limitations.md) · [요구사항 추적](docs/v3_requirements_traceability.md)
- [측정 보고서](reports/v3/final_report.md) · [실행 상태](reports/v3/execution_status.json)

```bash
make setup
make test
make benchmark-v3-quick
make benchmark-v3-full
make benchmark-v3-scale
make benchmark-v3-ablation
make benchmark-v3-robustness
make benchmark-v3-sql    # fixture semantic contracts; LLM SQL generation 아님
make report-v3
# 선택: .venv에 pip/uv로 '.[models]' 설치 후 공개 모델 다운로드 필요
make benchmark-v3-models
```

모든 새 결과는 `reports/v3/`에 저장한다. 실제 모델은 pinned revision을 사용하며 CPU 실행이 오래 걸릴 수 있다. 실험별 코드/설정은 해당 manifest를 확인한다.
