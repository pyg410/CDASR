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
