import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
import pandas as pd
from app.models import SearchRequest
from app.pipeline import Engine
from benchmark.runner import run
from benchmark.robustness import corrupt, corrupt_queries

def robustness(engine,queries,out):
    rows=[]
    for condition in ['missing_description','missing_domain','wrong_domain','missing_fk','missing_column_description','similar_tables','hard_negatives','long_context','wrong_previous']:
        e=Engine(corrupt(engine.tables,condition),engine.settings.model_copy(update={'cache_enabled':False}));e.prepare()
        folder=Path(out)/'robustness'/condition
        run(e,corrupt_queries(queries,condition),folder,[{'name':'full@20','strategy':'full','top_k':20,'flags':{}}],resume=False)
        summary=pd.read_csv(folder/'benchmark_summary.csv');summary['condition']=condition;rows.extend(summary.to_dict('records'))
        e.retriever.executor.shutdown()
    pd.DataFrame(rows).to_csv(Path(out)/'robustness_results.csv',index=False)

def latency(engine,queries,out):
    requests=[SearchRequest(query=q.current_query,conversation_history=q.conversation_history) for q in queries if q.split=='test'][:50]
    engine.prepare();rows=[]
    for cached in [False,True]:
        engine.settings.cache_enabled=cached
        if cached:
            for req in requests:engine.search(req)
        for concurrency in [1,10,50]:
            start=time.perf_counter()
            with ThreadPoolExecutor(max_workers=concurrency) as ex:results=list(ex.map(engine.search,requests))
            elapsed=time.perf_counter()-start;values=[r['total_latency_ms'] for r in results]
            rows.append({'cache':cached,'concurrency':concurrency,'requests':len(results),'elapsed_s':elapsed,'throughput':len(results)/elapsed,'p50_ms':float(np.percentile(values,50)),'p95_ms':float(np.percentile(values,95)),'p99_ms':float(np.percentile(values,99)),'index_build_s':engine.retriever.build_seconds,'cache_hits':sum(r['cache_hit'] for r in results)})
    pd.DataFrame(rows).to_csv(Path(out)/'latency_results.csv',index=False)

SWEEPS={'mmr_lambda':[0,.25,.5,.75,1.], 'rrf_k':[20,60,100], 'reranker_count':[20,50,100], 'ambiguity_threshold':[.4,.55,.8], 'group_count':[1,3,12], 'graph_depth':[0,1,2], 'min_k':[1,2,5], 'max_k':[10,20,50], 'token_budget':[512,1024,2048,4096,8192], 'adaptive_method':['absolute','relative','drop','knee','cluster','calibrated','coverage'], 'adaptive_threshold':[.4,.65,.8], 'routing':['hard','soft'], 'hierarchy':['metadata','kmeans','agglomerative','density'], 'diversity':['embedding','domain','data_type','granularity','family'], 'domain_aggregation':['max','top_mean','logsumexp','normalized']}
def tune(tables,queries,settings,out,full=False):
    """Validation-only selection. No test labels consulted; return frozen selected settings."""
    folder=Path(out)/'validation';rows=[]
    sweeps=SWEEPS if full else {k:SWEEPS[k] for k in ['mmr_lambda','adaptive_threshold','ambiguity_threshold']}
    for parameter,values in sweeps.items():
        for value in values:
            if parameter=='min_k' and value>settings.max_k:continue
            s=settings.model_copy(update={parameter:value,'cache_enabled':False});e=Engine(tables,s);e.prepare()
            method='fixed_mmr' if parameter=='mmr_lambda' else 'full'
            path=folder/f'{parameter}_{value}';run(e,queries,path,[{'name':method+'@20','strategy':method,'top_k':20,'flags':{}}],split='validation',resume=False)
            row=pd.read_csv(path/'benchmark_summary.csv').iloc[0].to_dict();row.update(parameter=parameter,value=value);rows.append(row);e.retriever.executor.shutdown()
    df=pd.DataFrame(rows);df.to_csv(Path(out)/'hyperparameter_results.csv',index=False)
    selected=settings.model_copy()
    for parameter,g in df.groupby('parameter'):
        best=g.sort_values(['recall','valid_set_success','candidate_count'],ascending=[False,False,True]).iloc[0]
        setattr(selected,parameter,best['value'])
    (Path(out)/'selected_settings.json').write_text(json.dumps(selected.model_dump(),indent=2))
    return selected
