import argparse,json,hashlib
from pathlib import Path
import pandas as pd
from app.data_v3 import catalog,CONDITIONS
from app.data import save_jsonl
from app.models import Settings
from benchmark.v3_dataset import build,audit
from benchmark.v3_runner import run,specs


def main():
    parser=argparse.ArgumentParser();parser.add_argument('mode',choices=['quick','full','scale','ablation','robustness','sql','report']);parser.add_argument('--out',default='reports/v3');args=parser.parse_args()
    out=Path(args.out);out.mkdir(parents=True,exist_ok=True)
    if args.mode=='sql':
        from benchmark.sql_contracts import run as sql_run
        sql_run(out);return
    if args.mode=='report':
        from benchmark.v3_report import report
        report(out);return
    queries,stats=build();tables=catalog()
    save_jsonl('datasets/v3/catalog-500.jsonl',tables)
    (out/'dataset_statistics.json').write_text(json.dumps({**stats,'catalog_count':len(tables),'transfer_count':sum('이체' in t.business_concepts for t in tables)},ensure_ascii=False,indent=2))
    (out/'split_audit.json').write_text(json.dumps(audit(queries,tables),ensure_ascii=False,indent=2))
    settings=Settings(cache_enabled=False,token_budget=8192,search_deadline_ms=10000)
    protocol={'version':'v3-compositional-holdout-1','query_sha256':stats['sha256'],'settings':settings.model_dump(),
              'comparisons':specs(),'tuning':'No test-driven tuning; defaults frozen before first holdout execution',
              'scope':'22 authored operation groups; lexical collisions are audited, not hidden; not 50 independent families',
              'baseline_reference':'structured_fixed@2 chosen before holdout execution; fixed-K sweep also reported'}
    protocol_path=out/'evaluation_protocol.json'
    if not protocol_path.exists():protocol_path.write_text(json.dumps(protocol,ensure_ascii=False,indent=2))
    status_path=out/'execution_status.json';statuses=json.loads(status_path.read_text()) if status_path.exists() else {}
    if args.mode in ['quick','full']:
        if args.mode=='quick':run(tables,queries,out,settings)
        else:
            for seed in [42,61,79]:run(catalog(500,seed),queries,out/'seeds'/str(seed),settings.model_copy(update={'seed':seed}))
    elif args.mode=='scale':
        frames=[]
        for size in [500,3000,10000,30000]:
            frame=run(catalog(size),queries,out/'scale'/str(size),settings,[{'name':'structured_fixed@2','strategy':'structured_baseline','k':2},{'name':'full_v3','strategy':'full_v3'},{'name':'full_v2','strategy':'full'}])
            frame['catalog_count']=size;frames.append(frame)
        pd.concat(frames).to_csv(out/'scale_results.csv',index=False)
    elif args.mode=='ablation':
        experiments=[{'name':'full_v3','strategy':'full_v3'}]+[{'name':'without_'+f,'strategy':'full_v3','flags':{'v3_'+f:False}} for f in ['structured_context','interpretation_index','per_group','routing','group_rerank','hypothetical_schema','ambiguity','selection','graph','contract','fallback','preservation','column_selection']]
        run(tables,queries,out/'ablation',settings,experiments).to_csv(out/'ablation_results.csv',index=False)
    elif args.mode=='robustness':
        frames=[]
        for condition in CONDITIONS:
            frame=run(catalog(500,condition=condition),queries,out/'robustness'/condition,settings,[{'name':'full_v3','strategy':'full_v3'}]);frame['condition']=condition;frames.append(frame)
        pd.concat(frames).to_csv(out/'robustness_results.csv',index=False)
    statuses[args.mode]={'status':'EXECUTED','output':str(out),'note':'See manifests for actual sample counts; not a claim all requested comparisons ran'}
    status_path.write_text(json.dumps(statuses,indent=2))

if __name__=='__main__':main()
