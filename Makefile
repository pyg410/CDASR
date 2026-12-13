PY = .venv/bin/python
UV_CACHE_DIR ?= /private/tmp/cdasr-uv-cache
export UV_CACHE_DIR
export MPLCONFIGDIR = /private/tmp/cdasr-matplotlib
.PHONY: setup generate-small generate-medium generate-large generate-xl index test benchmark-quick benchmark-full ablation robustness latency tune dashboard api report
setup:
	uv venv --python 3.12 .venv
	uv pip install --python $(PY) -r requirements.lock
	uv pip install --python $(PY) --no-deps --no-build-isolation -e .
generate-small:
	$(PY) -m app.cli generate --size small
generate-medium:
	$(PY) -m app.cli generate --size medium
generate-large:
	$(PY) -m app.cli generate --size large
generate-xl:
	$(PY) -m app.cli generate --size xl
index:
	$(PY) -m app.cli index
test:
	$(PY) -m pytest -q
benchmark-quick:
	$(PY) -m app.cli benchmark --no-resume
benchmark-full:
	$(PY) -m app.cli ablation --out reports/full
	$(PY) -m app.cli scale --out reports/full
ablation:
	$(PY) -m app.cli ablation --out reports --no-resume
robustness:
	$(PY) -m app.cli robustness --limit 60
latency:
	$(PY) -m app.cli latency
tune:
	$(PY) -m app.cli tune --limit 60
dashboard:
	$(PY) -m streamlit run dashboard/app.py --server.address 127.0.0.1
api:
	$(PY) -m uvicorn app.api:app --host 127.0.0.1 --port 8000
report:
	$(PY) -m app.cli report

.PHONY: benchmark-v3-quick benchmark-v3-full benchmark-v3-models benchmark-v3-scale benchmark-v3-ablation benchmark-v3-robustness benchmark-v3-sql report-v3
benchmark-v3-quick:
	$(PY) scripts/v3_benchmark.py quick
benchmark-v3-full:
	$(PY) scripts/v3_benchmark.py full
	$(PY) scripts/v3_diagnostics.py
	$(PY) scripts/v3_contract_baseline.py
benchmark-v3-models:
	$(PY) scripts/v3_models.py
	$(PY) scripts/v3_tokens.py
benchmark-v3-scale:
	$(PY) scripts/v3_benchmark.py scale
benchmark-v3-ablation:
	$(PY) scripts/v3_benchmark.py ablation
benchmark-v3-robustness:
	$(PY) scripts/v3_benchmark.py robustness
benchmark-v3-sql:
	$(PY) scripts/v3_benchmark.py sql
report-v3:
	$(PY) scripts/v3_benchmark.py report
