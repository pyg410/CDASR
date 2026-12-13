from pathlib import Path
import pandas as pd
from app.data import load_jsonl
from app.models import Table, Evaluation, Settings
from app.pipeline import Engine
from benchmark.runner import run
engine=Engine(load_jsonl('datasets/catalog-small.jsonl',Table),Settings(cache_enabled=False));engine.prepare()
queries=[q for q in load_jsonl('datasets/evaluation.jsonl',Evaluation) if q.split=='test'][:60]
out=Path('reports/robustness/clean')
run(engine,queries,out,[{'name':'full@20','strategy':'full','top_k':20,'flags':{}}],resume=False)
clean=pd.read_csv(out/'benchmark_summary.csv');clean['condition']='clean'
p=Path('reports/robustness_results.csv');existing=pd.read_csv(p);existing=existing[existing.condition!='clean'];pd.concat([clean,existing],ignore_index=True).to_csv(p,index=False)
