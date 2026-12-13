import math
import hashlib
import importlib.metadata
import json
import platform
import resource
import time
from pathlib import Path
import numpy as np
import pandas as pd
from app.models import SearchRequest, STRATEGIES
from benchmark.metrics import evaluate, bootstrap, pareto
from app.data import VERSION

def clean_json(value):
    if isinstance(value,float) and not math.isfinite(value):return None
    if isinstance(value,dict):return {k:clean_json(v) for k,v in value.items()}
    if isinstance(value,list):return [clean_json(v) for v in value]
    return value

BASELINE_K=[5,10,20,50,100]
def experiment_specs(mode='quick'):
    specs=[]
    for strategy in STRATEGIES:
        for k in BASELINE_K if strategy in ['bm25','dense','hybrid','reranker'] else [20]:
            specs.append({'name':f'{strategy}@{k}','strategy':strategy,'top_k':k,'flags':{}})
    if mode in ['ablation','full']:
        from app.pipeline import FEATURES
        for feature in FEATURES:specs.append({'name':'without_'+feature,'strategy':'full','top_k':20,'flags':{feature:False}})
    return specs

def run(engine,examples,out='reports',specs=None,split='test',resume=True):
    out=Path(out);out.mkdir(parents=True,exist_ok=True);specs=specs or experiment_specs()
    examples=[x for x in examples if x.split==split];lookup={t.table_id:t for t in engine.tables}
    fingerprint=hashlib.sha256(json.dumps({'settings':engine.settings.model_dump(),'data':[t.model_dump() for t in engine.tables],'queries':[q.model_dump() for q in examples],'specs':specs,'code':[(str(p),p.read_text()) for root in ['app','benchmark'] for p in sorted(Path(root).glob('*.py'))]},sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    manifest_path=out/'manifest.json';details_path=out/'benchmark_details.jsonl';old=[]
    if resume and manifest_path.exists() and details_path.exists():
        manifest=json.loads(manifest_path.read_text())
        if manifest['fingerprint']!=fingerprint:raise ValueError('Checkpoint differs from code/data/settings; use fresh output directory or --no-resume')
        for line in details_path.read_text().splitlines():
            try:old.append(json.loads(line))
            except json.JSONDecodeError:break
        # Recover an interrupted final JSONL write before appending.
        details_path.write_text(''.join(json.dumps(clean_json(r),ensure_ascii=False,allow_nan=False)+'\n' for r in old))
    else:details_path.write_text('')
    done={(r['experiment'],r['query_id']) for r in old};rows=old
    manifest={'fingerprint':fingerprint,'dataset_version':VERSION,'settings':engine.settings.model_dump(),'python':platform.python_version(),'platform':platform.platform(),'machine':platform.machine(),'packages':{x:importlib.metadata.version(x) for x in ['numpy','pandas','scikit-learn','pydantic','fastapi','networkx']},'split':split,'query_count':len(examples),'catalog_count':len(lookup),'index_build_seconds':engine.retriever.build_seconds,'index_bytes':int(engine.retriever.lexical.data.nbytes+engine.retriever.lexical.indices.nbytes+engine.retriever.lexical.indptr.nbytes),'token_mode':engine.counter.mode,'sql_evaluation':'SKIPPED: no real SQL generation model configured','model_revision':engine.settings.model_revision or 'NOT PINNED / TFIDF','baseline_kind':'heuristic reranker surrogate' if engine.settings.reranker_backend=='heuristic' else 'cross encoder'}
    manifest_path.write_text(json.dumps(manifest,ensure_ascii=False,indent=2))
    for spec in specs:
        start=time.perf_counter()
        with details_path.open('a') as f:
            for q in examples:
                if (spec['name'],q.query_id) in done:continue
                result=engine.search(SearchRequest(query=q.current_query,conversation_history=q.conversation_history,retrieval_strategy=spec['strategy'],top_k=spec['top_k'],token_budget=engine.settings.token_budget,feature_flags=spec['flags']))
                metrics,failure=evaluate(q,result,lookup)
                row={'experiment':spec['name'],'query_id':q.query_id,'question_type':q.question_type,'template_group':q.template_group,'family_group':q.family_group,**metrics,'predicted':[t['table_id'] for t in result['selected_tables']],'expected_domains':q.expected_domains,'detected_intent':result['extracted_intent'],'status':result['ambiguity_status'],'expected_action':q.expected_action,**failure}
                f.write(json.dumps(clean_json(row),ensure_ascii=False,allow_nan=False)+'\n');f.flush();rows.append(row)
        print(f"{spec['name']}: {len(examples)} queries, {time.perf_counter()-start:.1f}s",flush=True)
    manifest['peak_process_rss_bytes']=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*(1 if platform.system()=='Darwin' else 1024)
    manifest_path.write_text(json.dumps(manifest,ensure_ascii=False,indent=2));summarize(rows,out,engine.settings.seed)
    return rows

def summarize(rows,out,seed=42):
    out=Path(out);df=pd.DataFrame(rows);summaries=[]
    for name,g in df.groupby('experiment',sort=False):
        r=g.select_dtypes(include='number').mean().to_dict();r['experiment']=name;r['queries']=len(g)
        for metric in ['latency_ms','candidate_count']:
            for p in [50,95,99]:r[f'{metric}_p{p}']=float(np.percentile(g[metric],p))
        tp,fp,fn=g[['ambiguity_tp','ambiguity_fp','ambiguity_fn']].sum()
        r.update(ambiguity_precision=tp/max(1,tp+fp),ambiguity_recall=tp/max(1,tp+fn),ambiguity_f1=2*tp/max(1,2*tp+fp+fn),throughput_serial=1000/g.latency_ms.mean())
        r['recall_ci_low'],r['recall_ci_high']=bootstrap(g.recall,seed,groups=g.template_group)
        summaries.append(r)
    summary=pd.DataFrame(summaries);summary.to_csv(out/'benchmark_summary.csv',index=False)
    df.groupby(['experiment','question_type']).mean(numeric_only=True).to_csv(out/'by_question_type.csv')
    stages=[{'experiment':r['experiment'],'query_id':r['query_id'],**s} for r in rows for s in r['stages']]
    pd.DataFrame(stages).to_csv(out/'stage_metrics.csv',index=False)
    failures=[r for r in rows if r['missing'] or r['expected_action']=='clarify' and r['status']!='AMBIGUOUS']
    (out/'failure_cases.jsonl').write_text(''.join(json.dumps(clean_json(r),ensure_ascii=False,allow_nan=False)+'\n' for r in failures))
    pd.DataFrame(pareto(summaries)).to_csv(out/'pareto_frontier.csv',index=False)
    summary[summary.experiment.str.startswith('without_')|summary.experiment.eq('full@20')].to_csv(out/'ablation_results.csv',index=False)
    # Paired resampling by template, preserving within-template correlation.
    paired=[];base=df[df.experiment=='reranker@100'].set_index('query_id')
    for name,g in df.groupby('experiment'):
        aligned=g.set_index('query_id').join(base[['recall']],rsuffix='_baseline',how='inner')
        if len(aligned):
            delta=aligned.recall-aligned.recall_baseline;ci=bootstrap(delta,seed,groups=aligned.template_group)
            paired.append({'experiment':name,'reference':'reranker@100','recall_delta':delta.mean(),'ci_low':ci[0],'ci_high':ci[1]})
    pd.DataFrame(paired).to_csv(out/'paired_bootstrap.csv',index=False)
