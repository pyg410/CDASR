"""Same structured state and semantic completion, without v3 retrieval extras."""
from app.data_v3 import catalog
from app.models import Settings
from benchmark.v3_dataset import build
from benchmark.v3_runner import run

if __name__=='__main__':
    queries,_=build()
    flags={'v3_'+name:False for name in ['interpretation_index','per_group','routing','group_rerank','hypothetical_schema','selection','fallback','preservation']}
    # Keep interpretation discovery for answerability decisions while disabling
    # per-group retrieval/routing/reservations. Shared decision code needs groups.
    flags['v3_interpretation_index']=True
    run(catalog(),queries,'reports/v3/contract_baseline',Settings(cache_enabled=False,token_budget=8192,search_deadline_ms=10000),[
        {'name':'structured_fixed@2','strategy':'structured_baseline','k':2},
        {'name':'simple_contract@2','strategy':'full_v3','k':2,'flags':flags},
        {'name':'full_v3','strategy':'full_v3'}])
