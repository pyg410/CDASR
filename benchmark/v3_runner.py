"""Versioned v3 measurements with explicit valid denominators and provenance."""
import hashlib
import json
import platform
import resource
import time
from pathlib import Path
import pandas as pd
from app.models import SearchRequest,Settings
from app.pipeline import Engine
from benchmark.runner import clean_json
from benchmark.metrics import bootstrap
from benchmark.v3_metrics import evaluate_v3


def specs():
    return [
      {'name':'current_bm25','strategy':'bm25'},
      {'name':'current_dense','strategy':'dense'},
      {'name':'current_hybrid_reranker','strategy':'reranker'},
      {'name':'conversation_concat','strategy':'reranker','concat':True},
      {'name':'rule_rewrite','strategy':'rewrite'},
      *[{'name':f'structured_fixed@{k}','strategy':'structured_baseline','k':k} for k in [1,2,5,10,20]],
      {'name':'structured_domain','strategy':'structured_baseline','flags':{'v3_routing':True}},
      {'name':'structured_per_group','strategy':'structured_baseline','flags':{'v3_interpretation_index':True,'v3_per_group':True}},
      {'name':'full_v2','strategy':'full'},
      {'name':'full_v3','strategy':'full_v3'},
    ]


def run(tables,queries,out,settings=None,experiments=None,split='test'):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    settings=settings or Settings(cache_enabled=False,token_budget=8192,search_deadline_ms=10000)
    experiments=experiments or specs();queries=[q for q in queries if q.split==split]
    code={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for folder in ['app','benchmark','scripts'] for p in Path(folder).glob('*.py')}
    provenance={'settings':settings.model_dump(),'specs':experiments,'code':code,'queries':[q.model_dump() for q in queries],
                'catalog':[t.model_dump() for t in tables]}
    fingerprint=hashlib.sha256(json.dumps(provenance,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    (out/'manifest.json').write_text(json.dumps({'fingerprint':fingerprint,'python':platform.python_version(),'catalog_count':len(tables),
                                              'query_count':len(queries),'independent_operation_groups':len({q.template_group for q in queries}),
                                              'split':split,'settings':settings.model_dump(),'specs':experiments,'code':code},indent=2))
    engine=Engine(tables,settings);engine.prepare();rows=[];stages=[]
    try:
        with (out/'benchmark_details.jsonl').open('w') as stream:
            for spec in experiments:
                engine.settings=settings.model_copy(update=spec.get('settings',{}));engine.retriever.settings=engine.settings
                tick=time.perf_counter()
                for q in queries:
                    query=q.current_query
                    if spec.get('concat'):query=' '.join(t.content for t in q.conversation_history if t.role=='user')+' '+query
                    result=engine.search(SearchRequest(query=query,conversation_history=q.conversation_history,retrieval_strategy=spec['strategy'],
                                                       top_k=spec.get('k',20),token_budget=settings.token_budget,feature_flags=spec.get('flags',{}),debug=True))
                    metrics,detail=evaluate_v3(q,result,{t.table_id:t for t in tables})
                    row=clean_json({'experiment':spec['name'],'query_id':q.query_id,'question_type':q.question_type,'template_group':q.template_group,
                                    'predicted':[t['table_id'] for t in result['selected_tables']],**metrics,**detail})
                    stream.write(json.dumps(row,ensure_ascii=False,allow_nan=False)+'\n');stream.flush();rows.append(row)
                    stages.extend({'experiment':spec['name'],'query_id':q.query_id,**stage} for stage in detail['stage_interpretations'])
                print(spec['name'],len(queries),round(time.perf_counter()-tick,2),'seconds',flush=True)
    finally:engine.close()
    df=pd.DataFrame(rows);summary=[]
    for column in ['recall','interpretation_coverage','schema_sufficiency','serialized_column_recall','serialized_join_recall']:
        df[column]=pd.to_numeric(df[column],errors='coerce')
    for name,g in df.groupby('experiment',sort=False):
        row={'experiment':name,'queries':len(g),'groups':g.template_group.nunique()}
        for col in g.select_dtypes(include='number'):
            row[col]=g[col].mean();row[col+'_n']=int(g[col].count());row[col+'_variance']=g[col].var()
        for col in ['recall','interpretation_coverage','schema_sufficiency']:
            row[col+'_ci_low'],row[col+'_ci_high']=bootstrap(g[col],settings.seed,groups=g.template_group)
        for quantile in [.5,.95,.99]:row['latency_ms_p'+str(int(quantile*100))]=g.latency_ms.quantile(quantile)
        summary.append(row)
    pd.DataFrame(summary).to_csv(out/'benchmark_summary.csv',index=False)
    df.groupby(['experiment','question_type']).mean(numeric_only=True).to_csv(out/'by_question_type.csv')
    pd.DataFrame(stages).to_csv(out/'stage_interpretation_metrics.csv',index=False)
    pd.DataFrame(stages).drop(columns=['table_ids'],errors='ignore').to_csv(out/'stage_metrics.csv',index=False)
    df[['experiment','query_id','schema_sufficiency','serialized_column_recall','serialized_join_recall']].to_csv(out/'schema_sufficiency_results.csv',index=False)
    failures=[r for r in rows if r.get('recall') is not None and r['recall']<1 or r.get('interpretation_coverage') is not None and r['interpretation_coverage']<1]
    (out/'interpretation_failures.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in failures))
    paired=[];baseline=df[df.experiment=='structured_fixed@2'].set_index('query_id')
    for name,g in df.groupby('experiment'):
        if baseline.empty:continue
        frame=g.set_index('query_id');delta=frame.recall-baseline.recall
        lo,hi=bootstrap(delta,settings.seed,groups=frame.template_group)
        paired.append({'experiment':name,'reference':'structured_fixed@2','recall_delta':delta.mean(),'ci_low':lo,'ci_high':hi,'queries':len(frame),'groups':frame.template_group.nunique()})
    pd.DataFrame(paired).to_csv(out/'paired_bootstrap.csv',index=False)
    summaries=pd.DataFrame(summary)
    frontier=[]
    for _,r in summaries.iterrows():
        if not any(o.recall>=r.recall and o.candidate_count<=r.candidate_count and (o.recall>r.recall or o.candidate_count<r.candidate_count) for _,o in summaries.iterrows()):frontier.append(r.to_dict())
    pd.DataFrame(frontier).to_csv(out/'pareto_frontier.csv',index=False)
    return summaries
