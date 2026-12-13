import argparse
import json
from pathlib import Path
from app.models import Table, Evaluation, Settings
from app.data import generate_catalog, generate_evaluation, save_jsonl, load_jsonl
from app.pipeline import Engine

SIZES={'small':500,'medium':3000,'large':10000,'xl':30000}
def main():
    parser=argparse.ArgumentParser();parser.add_argument('command',choices=['generate','index','benchmark','ablation','robustness','latency','tune','report','scale'])
    parser.add_argument('--size',choices=SIZES,default='small');parser.add_argument('--questions',type=int,default=1050);parser.add_argument('--seed',type=int,default=42);parser.add_argument('--out',default='reports');parser.add_argument('--limit',type=int);parser.add_argument('--no-resume',action='store_true');parser.add_argument('--full-sweep',action='store_true');parser.add_argument('--settings');args=parser.parse_args()
    settings=Settings.from_env().model_copy(update={'seed':args.seed,'cache_enabled':False})
    if args.settings:settings=Settings.model_validate_json(Path(args.settings).read_text())
    if args.command=='report':
        from benchmark.report import report
        report(args.out);return
    path=Path('datasets')/f'catalog-{args.size}.jsonl'
    if args.command=='generate':
        tables=generate_catalog(SIZES[args.size],args.seed);save_jsonl(path,tables);queries=generate_evaluation(tables,args.questions,args.seed);save_jsonl('datasets/evaluation.jsonl',queries)
        Path('datasets/manifest.json').write_text(json.dumps({'catalog_size':len(tables),'questions':len(queries),'seed':args.seed,'splits':{s:sum(q.split==s for q in queries) for s in ['train','validation','test']}},indent=2));print(f'Generated {len(tables)} tables / {len(queries)} queries');return
    tables=load_jsonl(path,Table) if path.exists() else generate_catalog(SIZES[args.size],args.seed)
    engine=Engine(tables,settings);engine.prepare()
    if args.command=='index':
        if settings.retrieval_backend=='opensearch':
            engine.retriever.backend.index_tables(tables);engine.close();print('OpenSearch index updated; remote cache disabled');return
        Path('artifacts').mkdir(exist_ok=True);Path('artifacts/index.json').write_text(json.dumps({'tables':len(tables),'build_s':engine.retriever.build_seconds,'backend':settings.embedding_backend}));print('Index validated; serving process rebuilds in memory');return
    queries=load_jsonl('datasets/evaluation.jsonl',Evaluation) if Path('datasets/evaluation.jsonl').exists() else generate_evaluation(tables,args.questions,args.seed)
    if args.limit:queries=[q for split in ['train','validation','test'] for q in [x for x in queries if x.split==split][:args.limit]]
    from benchmark.runner import run, experiment_specs
    from benchmark.experiments import robustness, latency, tune
    if args.command in ['benchmark','ablation']:run(engine,queries,args.out,experiment_specs('ablation' if args.command=='ablation' else 'quick'),resume=not args.no_resume)
    elif args.command=='robustness':robustness(engine,queries,args.out)
    elif args.command=='latency':latency(engine,queries,args.out)
    elif args.command=='tune':tune(tables,queries,settings,args.out,args.full_sweep)
    elif args.command=='scale':
        for name,size in SIZES.items():
            e=Engine(generate_catalog(size,args.seed),settings);e.prepare();run(e,queries,Path(args.out)/'scale'/name,[{'name':s+'@20','strategy':s,'top_k':20,'flags':{}} for s in ['hybrid','reranker','full']],resume=not args.no_resume);e.retriever.executor.shutdown()
if __name__=='__main__':main()
