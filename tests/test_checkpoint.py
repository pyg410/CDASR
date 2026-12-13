import json
import pytest
from app.data import generate_catalog,generate_evaluation
from app.models import Settings
from app.pipeline import Engine
from benchmark.runner import run

def test_resume_and_configuration_mismatch(tmp_path):
    tables=generate_catalog();engine=Engine(tables,Settings(cache_enabled=False))
    queries=[q for q in generate_evaluation(tables) if q.split=='test'][:2]
    specs=[{'name':'bm25@5','strategy':'bm25','top_k':5,'flags':{}}]
    run(engine,queries,tmp_path,specs)
    original=(tmp_path/'benchmark_details.jsonl').read_text()
    assert len(original.splitlines())==2
    # Partial final write is repaired; previously completed rows are not rerun.
    with (tmp_path/'benchmark_details.jsonl').open('a') as f:f.write('{"broken":')
    run(engine,queries,tmp_path,specs)
    assert (tmp_path/'benchmark_details.jsonl').read_text()==original
    for line in original.splitlines():json.loads(line,parse_constant=lambda x:pytest.fail('Non-standard JSON constant'))
    engine.settings.seed=7
    with pytest.raises(ValueError,match='Checkpoint differs'):run(engine,queries,tmp_path,specs)
