"""Capture observed v2 defects before modifying implementation."""
import json
from pathlib import Path
from app.models import Turn,Intent
from app.context import extract
from app.selection import adaptive
from app.data import generate_catalog
from app.graph import build_graph,expand

def main():
    tables=generate_catalog();lookup={t.table_id:i for i,t in enumerate(tables)}
    source=lookup['다온_1_ledger'];target=lookup['다온_customer']
    t=tables[source]
    next(c for c in t.columns if c.physical_column_name=='customer_id').data_type='INTEGER'
    _,joins=build_graph(tables)
    history=[Turn(role='user',content='지난달 연령대별 오픈뱅킹 실패 이체 금액을 알려줘')]
    changed=extract('전자금융 기준으로 바꿔줘',history)
    observations={
      'metric_context_loss':{'observed':changed.metric,'expected':'amount'},
      'dimension_context_loss':{'observed':changed.entity,'expected':['연령대']},
      'status_context_loss':{'observed':changed.filters.get('status'),'expected':'failed'},
      'mmr_order_overwritten':{'observed':adaptive([0,2,1],[1,.8,.9],min_k=3,max_k=3)['selected_candidates'],'expected':[0,2,1]},
      'join_type_mismatch_accepted':{'observed':joins.has_edge(source,target),'expected':False},
      'coverage_cutoff_is_passthrough':{'observed':adaptive([0,1,2],[1,.8,.1],'coverage',min_k=1)['selected_candidates'],'expected':'semantic requirements needed; not an independent cutoff'},
    }
    Path('reports/v3/bug_reproduction.json').write_text(json.dumps(observations,ensure_ascii=False,indent=2))
    print(json.dumps(observations,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
