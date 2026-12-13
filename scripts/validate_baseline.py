from pathlib import Path
import json
import pandas as pd
from app.models import Table, Evaluation, Settings
from app.data import load_jsonl
from app.pipeline import Engine
from benchmark.runner import run
p=Path('reports');s=Settings.model_validate_json((p/'selected_settings.json').read_text())
e=Engine(load_jsonl('datasets/catalog-small.jsonl',Table),s)
run(e,load_jsonl('datasets/evaluation.jsonl',Evaluation),p/'baseline_validation',[{'name':f'reranker@{k}','strategy':'reranker','top_k':k,'flags':{}} for k in [5,10,20,50,100]],split='validation',resume=False)
df=pd.read_csv(p/'baseline_validation/benchmark_summary.csv');best=df.sort_values(['recall','valid_set_success','candidate_count'],ascending=[False,False,True]).iloc[0]
(p/'selected_baseline.json').write_text(json.dumps({'experiment':best.experiment,'selection_split':'validation','criterion':'max recall, max valid-set success, min candidates'},indent=2))
print(best[['experiment','recall','valid_set_success']])
