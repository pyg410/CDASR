#!/bin/sh
set -eu
make setup
make generate-small
make test
.venv/bin/python -m app.cli tune --limit 60 --out reports
PYTHONPATH=. .venv/bin/python scripts/validate_baseline.py
.venv/bin/python -m app.cli ablation --settings reports/selected_settings.json --no-resume
.venv/bin/python -m app.cli robustness --limit 60 --out reports
PYTHONPATH=. .venv/bin/python scripts/robustness_control.py
.venv/bin/python -m app.cli scale --limit 60 --out reports --no-resume
.venv/bin/python -m app.cli latency --out reports
PYTHONPATH=. .venv/bin/python scripts/multi_seed.py
PYTHONPATH=. .venv/bin/python scripts/lean_comparison.py
.venv/bin/python scripts/finalize_artifacts.py
make report
