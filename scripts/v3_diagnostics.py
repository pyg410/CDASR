"""Predefined component comparisons on legacy regression data, not new holdout."""
import json,csv
from pathlib import Path
import pandas as pd
from app.data import load_jsonl,generate_catalog
from app.models import Evaluation,Settings,SearchRequest,Turn
from app.pipeline import Engine
from app.conversation import resolve,ConversationState
from benchmark.v3_runner import run

out=Path('reports/v3/diagnostics');out.mkdir(parents=True,exist_ok=True)
queries=[q for q in load_jsonl('datasets/v2/evaluation.jsonl',Evaluation)] if Path('datasets/v2/evaluation.jsonl').exists() else load_jsonl('datasets/v2/evaluation-diagnostic.jsonl',Evaluation)
# All original types; deterministic first three per type, 60 regression questions.
chosen=[]
for kind in sorted({q.question_type for q in queries}):chosen.extend([q for q in queries if q.split=='test' and q.question_type==kind][:3])
settings=Settings(cache_enabled=False,token_budget=8192,search_deadline_ms=10000)
experiments=[{'name':'structured_fixed@2','strategy':'structured_baseline','k':2},{'name':'full_v3','strategy':'full_v3'},
             *[{'name':'retrieval_'+m,'strategy':'full_v3','settings':{'initial_retrieval':m}} for m in ['global','global_plus','group_rrf','adaptive']],
             *[{'name':'rerank_'+m,'strategy':'full_v3','settings':{'group_reranking':m}} for m in ['global','group','fusion','reserve','threshold']],
             *[{'name':'routing_'+m,'strategy':'full_v3','settings':{'v3_routing':m}} for m in ['flat','post','hard','soft','beam','hybrid']],
             *[{'name':'order_'+m,'strategy':'full_v3','settings':{'selection_order':m}} for m in ['adaptive_mmr','mmr_adaptive','dynamic_stop','constrained','coverage','fixed']],
             *[{'name':'lambda_'+m,'strategy':'full_v3','settings':{'lambda_mode':m}} for m in ['fixed','linear','piecewise']]]
run(generate_catalog(),chosen,out,settings,experiments)
engine=Engine(generate_catalog(),settings);engine.prepare();rows=[]
for unit in ['가온','누리','다온']:
    original=SearchRequest(query=unit+' 이체 처리 현황',retrieval_strategy='full_v3',token_budget=8192)
    result=engine.search(original);state=resolve(original.query)
    for turn,answer in enumerate(['오픈뱅킹','거래 건수'],1):
        state.update(answer,result.get('clarification_slot'))
        result=engine.search(original.model_copy(update={'query':answer}),conversation=state)
        rows.append({'unit':unit,'turn':turn,'slot':result.get('clarification_slot'),'status':result['response_status'],
                     'selected_k':result['selected_k'],'correct_ledger':unit+'_1_ledger' in [t['table_id'] for t in result['selected_tables']]})
engine.close();pd.DataFrame(rows).to_csv('reports/v3/clarification_results.csv',index=False)
