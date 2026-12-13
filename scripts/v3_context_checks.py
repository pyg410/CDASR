import pandas as pd
from pathlib import Path
from app.models import Turn,Intent
from app.conversation import resolve
from app.data import generate_catalog
from app.graph import build_graph
from app.contracts import exact_small_pool,choose_set

out=Path('reports/v3');rows=[];history=[]
queries=['지난달 연령대별 오픈뱅킹 실패 이체 금액','전자금융 기준으로 바꿔줘','연령대 구분 없이','이번 달 기준으로','금액 말고 건수로','새 주제 날씨']
expected=[('amount',['연령대'],'오픈뱅킹','지난달'),('amount',['연령대'],'전자금융','지난달'),('amount',[],'전자금융','지난달'),('amount',[],'전자금융','이번달'),('count',[],'전자금융','이번달'),('count',[],None,None)]
for q,e in zip(queries,expected):
 intent=resolve(q,history).intent();actual=(intent.metric,intent.entity,next(iter(intent.business_domains),None),intent.time_range)
 rows.append({'query':q,'correct':actual==e,'expected':str(e),'actual':str(actual)})
 history.append(Turn(role='user',content=q))
pd.DataFrame(rows).to_csv(out/'context_slot_results.csv',index=False)
tables=generate_catalog();lookup={t.table_id:i for i,t in enumerate(tables)};_,joins=build_graph(tables)
ids=[lookup['다온_1_ledger'],lookup['다온_1_daily'],lookup['다온_customer'],lookup['다온_account'],lookup['다온_bank']]
intent=Intent(metric='amount',aggregation='SUM',business_domains=['오픈뱅킹'],entity=['연령대'],filters={'unit':'다온'})
exact=exact_small_pool(ids,intent,tables,joins,list(range(len(tables))))
greedy,missing=choose_set(ids,{i:1 for i in ids},intent,tables,joins,list(range(len(tables))))
pd.DataFrame([{'pool_size':len(ids),'exact_count':len(exact),'greedy_count':len(greedy),'same_cost':len(exact)==len(greedy),'missing':str(missing),'scope':'single small synthetic pool; no global optimality claim'}]).to_csv(out/'exact_comparison.csv',index=False)
assert all(r['correct'] for r in rows)
assert len(exact)==2 and set(exact)==set(greedy)
