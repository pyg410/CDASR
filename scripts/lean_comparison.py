"""Exploratory combinations motivated by the main test; NOT a new held-out claim."""
import json
from pathlib import Path
import pandas as pd
from app.data import load_jsonl
from app.models import Table,Evaluation,Settings
from app.pipeline import Engine
from benchmark.runner import run
s=Settings.model_validate_json(Path('reports/selected_settings.json').read_text());e=Engine(load_jsonl('datasets/catalog-small.jsonl',Table),s);e.prepare();queries=load_jsonl('datasets/evaluation.jsonl',Evaluation)
specs=[{'name':'lean_adaptive','strategy':'rewrite','top_k':20,'flags':{'adaptive':True,'graph':True,'ambiguity':True,'budget':True}}, {'name':'lean_cover','strategy':'rewrite','top_k':20,'flags':{'coverage':True,'graph':True,'ambiguity':True,'budget':True}}, {'name':'lean_top5','strategy':'rewrite','top_k':5,'flags':{'graph':True,'ambiguity':True,'budget':True}}]
for split in ['validation','test']:run(e,queries,Path('reports/exploratory')/split,specs,split=split,resume=False)
print(pd.read_csv('reports/exploratory/test/benchmark_summary.csv')[['experiment','recall','candidate_count','interpretation_coverage']].to_string(index=False))
