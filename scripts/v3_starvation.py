"""Regression stress test: 10k catalog with 3k+ near-duplicate transfer facts."""
import json,time
from pathlib import Path
from app.data_v3 import catalog
from app.models import Settings,SearchRequest
from app.pipeline import Engine
from app.context import extract
from app.interpretations import InterpretationIndex,retrieve_groups
from app.retrieval import ranks

def main():
    tables=catalog(10000,42,'skewed');engine=Engine(tables,Settings(cache_enabled=False,group_max=20));engine.prepare()
    try:
        index=InterpretationIndex(engine.retriever);allowed=engine.allowed(('public',));q='이체 건수를 알려줘';intent=extract(q)
        global_scores=engine.retriever.retrieve(q,'hybrid',allowed)
        global_ids=[int(i) for i in ranks(global_scores,allowed,100)]
        groups=index.discover(intent,allowed)
        rows=[]
        for mode in ['global','global_plus','group_rrf','adaptive']:
            tick=time.perf_counter();ids,_,_,cost=retrieve_groups(engine.retriever,index,q,intent,allowed,mode,100,1,20,'flat')
            covered=sum(bool(set(g['ids'])&set(ids)) for g in groups)
            rows.append({'strategy':mode,'groups':len(groups),'covered_groups':covered,'group_recall':covered/max(1,len(groups)),
                         'candidate_count':len(ids),'latency_ms':(time.perf_counter()-tick)*1000,'scored_tables':cost['scored_table_count']})
        result={'catalog':len(tables),'transfer_tables':sum('이체' in t.business_concepts for t in tables),
                'legacy_top100_domains':sorted({d for i in global_ids for d in tables[i].business_domains}),
                'results':rows}
        Path('reports/v3/starvation_reproduction.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
        assert result['transfer_tables']>=3000
        assert rows[0]['group_recall']<1
        assert rows[-1]['group_recall']==1
        ids,*_=retrieve_groups(engine.retriever,index,'오픈뱅킹 이체 건수',extract('오픈뱅킹 이체 건수'),allowed,'adaptive',100,1,20,'hard')
        assert all(tables[i].business_domains==['오픈뱅킹'] for i in ids)
        print(json.dumps(result,ensure_ascii=False,indent=2))
    finally:engine.close()
if __name__=='__main__':main()
