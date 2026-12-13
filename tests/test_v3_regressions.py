import pytest
from app.context import extract
from app.models import Turn
from app.selection import adaptive
from app.graph import build_graph
from app.data import generate_catalog

def test_metric_dimension_status_survive_domain_change():
    intent=extract('전자금융 기준으로 바꿔줘',[Turn(role='user',content='지난달 연령대별 오픈뱅킹 실패 이체 금액')])
    assert (intent.metric,intent.entity,intent.filters['status'])==('amount',['연령대'],'failed')

def test_adaptive_can_preserve_mmr_order():
    result=adaptive([0,2,1],[1,.8,.9],min_k=3,max_k=3,preserve_order=True)
    assert result['selected_candidates']==[0,2,1]

def test_join_rejects_type_mismatch():
    tables=generate_catalog();lookup={t.table_id:i for i,t in enumerate(tables)}
    i,j=lookup['다온_1_ledger'],lookup['다온_customer']
    next(c for c in tables[i].columns if c.physical_column_name=='customer_id').data_type='INTEGER'
    assert not build_graph(tables)[1].has_edge(i,j)


def test_composite_foreign_key_requires_entire_unique_key():
    tables=generate_catalog();lookup={t.table_id:i for i,t in enumerate(tables)}
    i,j=lookup['다온_1_ledger'],lookup['다온_customer']
    source,target=tables[i],tables[j]
    source_col=next(c for c in source.columns if c.physical_column_name=='customer_id')
    target_col=next(c for c in target.columns if c.physical_column_name=='id')
    source.columns.append(source_col.model_copy(update={'physical_column_name':'tenant_id'}))
    target.columns.append(target_col.model_copy(update={'physical_column_name':'tenant_id'}))
    target.primary_keys=['id','tenant_id']
    assert not build_graph(tables)[1].has_edge(i,j)
    source.foreign_keys=[{'columns':['customer_id','tenant_id'],'table':target.table_id,
                         'reference_columns':['id','tenant_id'],'cardinality':'many_to_one'}]
    assert build_graph(tables)[1].has_edge(i,j)
    source.foreign_keys[0]['cardinality']='many_to_many'
    assert not build_graph(tables)[1].has_edge(i,j)


@pytest.mark.parametrize('query,expected',[
    ('요청 로그 말고 완료된 실제 거래 건수','거래 원장'),
    ('거래 건수가 아니라 요청 건수','거래 요청 로그'),
])
def test_rejected_data_type_is_not_selected(query,expected):
    from app.conversation import resolve
    assert resolve(query).intent().filters['data_type']==expected
