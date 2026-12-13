import pandas as pd
from pathlib import Path
from app.data import generate_catalog, generate_evaluation
from app.models import Settings
from app.pipeline import Engine
from benchmark.runner import run
rows=[]
for seed in [7,19]:
    tables=generate_catalog(500,seed);e=Engine(tables,Settings(seed=seed,cache_enabled=False));e.prepare();q=[x for x in generate_evaluation(tables,1050,seed) if x.split=='test'][:60]
    out=Path('reports/seeds')/str(seed)
    run(e,q,out,[{'name':s+'@20','strategy':s,'top_k':20,'flags':{}} for s in ['reranker','rewrite','full']],resume=False)
    df=pd.read_csv(out/'benchmark_summary.csv');df['seed']=seed;rows.extend(df.to_dict('records'));e.retriever.executor.shutdown()
pd.DataFrame(rows).to_csv('reports/multi_seed_results.csv',index=False)
