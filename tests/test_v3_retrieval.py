import json
import numpy as np
import pytest
from app.models import SearchRequest,Settings,Turn
from app.data import generate_catalog
from app.pipeline import Engine
from app.conversation import resolve
from app.interpretations import InterpretationIndex,retrieve_groups,allocate
from app.context import extract

@pytest.fixture(scope='module')
def engine():
    e=Engine(generate_catalog(),Settings(cache_enabled=False));e.prepare();yield e;e.close()

def test_conversation_five_turns():
    history=[]
    for q in ['지난달 연령대별 오픈뱅킹 이체 금액','전자금융 기준으로 바꿔줘','연령대 구분 없이','이번 달 기준으로','금액 말고 건수로']:
        state=resolve(q,history);history.append(Turn(role='user',content=q))
    intent=state.intent()
    assert intent.business_domains==['전자금융'] and intent.metric=='count'
    assert intent.entity==[] and intent.time_range=='이번달' and intent.aggregation=='COUNT_DISTINCT'
    assert resolve('새 주제 날씨',history).intent().business_domains==[]
    assert not resolve('이체 건수',[Turn(role='assistant',content='오픈뱅킹 확정 SECRET')]).value('confirmed_tables')

def test_execution_context_and_overflow(engine):
    r=engine.search(SearchRequest(query='다온 연령대별 오픈뱅킹 이체 금액',retrieval_strategy='full_v3',token_budget=8192))
    assert r['response_status']=='READY_FOR_SQL'
    payload=json.loads(json.loads(r['llm_context'])[-1]['content'])
    assert {'다온_1_ledger','다온_customer'}=={t['table_id'] for t in payload['schema']}
    assert any(t['joins'] for t in payload['schema'])
    tiny=engine.search(SearchRequest(query='다온 연령대별 오픈뱅킹 이체 금액',retrieval_strategy='full_v3',token_budget=512))
    assert tiny['response_status']=='BUDGET_EXCEEDED' and not tiny['selected_tables']
    assert not tiny['schema_sufficiency']['sufficient']
    assert tiny['selected_table_sets']==[] and tiny['selected_interpretations']==[]

def test_individual_and_all_are_distinct(engine):
    r=engine.search(SearchRequest(query='다온 이체 건수',retrieval_strategy='full_v3',token_budget=8192))
    assert r['response_status']=='NEEDS_CLARIFICATION'
    assert len(r['selected_table_sets'])==8
    assert '전체 이체' in r['clarification_options']
    assert r['token_count']['total']<=8192

def test_acl_groups_and_no_evidence(engine):
    index=InterpretationIndex(engine.retriever)
    allowed=[engine.lookup['다온_1_ledger']]
    groups=index.discover(extract('이체 건수'),allowed)
    assert len(groups)==1 and groups[0]['candidate_count']==1
    assert groups[0]['candidate_table_ids']==['다온_1_ledger']
    r=engine.search(SearchRequest(query='이체 건수',retrieval_strategy='full_v3'),access=())
    assert not r['interpretation_candidates'] and not r['selected_tables']
    assert r['ambiguity_status']=='AUTHORIZED_DATA_UNAVAILABLE'

def test_multitag_quota():
    groups=[{'interpretation_id':'a','ids':[1,2]},{'interpretation_id':'b','ids':[1,3]}]
    selected,unmet=allocate(groups,{'a':[1,2],'b':[1,3]},2,1,1)
    assert selected==[1] and not unmet

def test_deadline(engine):
    old=engine.settings.search_deadline_ms
    engine.settings.search_deadline_ms=.000001
    try:
        r=engine.search(SearchRequest(query='다온 이체 건수',retrieval_strategy='full_v3'))
        assert r['response_status']=='TIMEOUT' and not r['fallback_history']
    finally:engine.settings.search_deadline_ms=old

def test_clarification_config_and_multi_turns(engine):
    from app import api
    from fastapi.testclient import TestClient
    api.engine=engine;api.sessions.clear()
    with TestClient(api.app) as c:
        first=c.post('/search',json={'query':'다온 이체 처리 현황','session_id':'v3','retrieval_strategy':'full_v3','token_budget':8192,'top_k':12,'feature_flags':{'v3_routing':False}})
        assert first.status_code==200
        assert first.json()['response_status']=='NEEDS_CLARIFICATION'
        second=c.post('/clarify',json={'session_id':'v3','answer':'오픈뱅킹'})
        assert second.status_code==200,second.text
        assert second.json()['stage_metrics']==[] and second.json()['retrieval_trace']==[]
        assert second.json()['clarification_slot']=='aggregation'
        third=c.post('/clarify',json={'session_id':'v3','answer':'거래 건수'})
        assert third.status_code==200,third.text
        assert third.json()['response_status']=='READY_FOR_SQL'
        config=api.sessions[('demo','v3')].retrieval_configuration
        assert config['token_budget']==8192 and config['top_k']==12
        assert config['feature_flags']=={'v3_routing':False}
        assert c.post('/clarify',json={'session_id':'v3','answer':'again'}).status_code==409

def test_legacy_prompt_is_evaluated_not_discarded(engine):
    from benchmark.v3_metrics import evaluate_v3
    from benchmark.v3_dataset import V3Evaluation
    q=V3Evaluation(query_id='legacy-context',current_query='다온 오픈뱅킹 이체 건수',question_type='single',expected_domains=['오픈뱅킹'],required_tables=['다온_1_ledger'],acceptable_table_sets=[['다온_1_ledger']],required_columns={'다온_1_ledger':['global_tx_id','txn_date']},split='test',template_group='fixture',family_group='fixture')
    result=engine.search(SearchRequest(query=q.current_query,token_budget=8192))
    metrics,_=evaluate_v3(q,result,{t.table_id:t for t in engine.tables})
    assert metrics['schema_sufficiency']==1

def test_acl_cache_invalidation_and_cost():
    e=Engine(generate_catalog(),Settings(cache_enabled=True))
    try:
        req=SearchRequest(query='다온 오픈뱅킹 이체 건수')
        first=e.search(req);cached=e.search(req)
        assert cached['cache_hit'] and cached['llm_calls']==0 and cached['stage_metrics']==[]
        denied=first['selected_tables'][0]['table_id'];e.tables[e.lookup[denied]].access_level='restricted'
        changed=e.search(req)
        assert not changed['cache_hit'] and denied not in json.dumps(changed,ensure_ascii=False)
    finally:e.close()

def test_graph_ablation_really_removes_join(engine):
    r=engine.search(SearchRequest(query='다온 오픈뱅킹 연령대별 이체 금액',retrieval_strategy='full_v3',feature_flags={'v3_graph':False},token_budget=8192))
    assert r['response_status']=='INSUFFICIENT_EVIDENCE'
    assert not r['schema_sufficiency']['sufficient']


def test_restricted_equivalent_group_does_not_leak_scope_metadata():
    tables=generate_catalog()
    original=next(t for t in tables if t.table_id=='다온_1_ledger')
    secret=original.model_copy(deep=True)
    secret.table_id='RESTRICTED_SECRET_TABLE'
    secret.access_level='restricted'
    secret.coverage_scope['private_note']='RESTRICTED_SECRET_SCOPE'
    secret.description='RESTRICTED_SECRET_DESCRIPTION'
    tables.append(secret)
    e=Engine(tables,Settings(cache_enabled=False))
    try:
        result=e.search(SearchRequest(query='다온 오픈뱅킹 이체 건수',retrieval_strategy='full_v3',token_budget=8192,debug=True))
        assert 'RESTRICTED_SECRET' not in json.dumps(result,ensure_ascii=False)
    finally:e.close()
