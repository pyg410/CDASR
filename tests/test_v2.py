import json
import pytest
from app.data import generate_catalog,generate_evaluation
from app.splitting import strict_split,audit_splits
from app.models import SearchRequest,Settings,Intent
from app.pipeline import Engine
from app.selection import compatible_fact,budget_context,TokenCounter

@pytest.fixture(scope='module')
def engine():
    e=Engine(generate_catalog(),Settings(cache_enabled=False));e.prepare();return e

def test_legacy_leakage_is_detected(engine):
    audit=audit_splits(generate_evaluation(engine.tables),engine.tables)
    assert not audit['passed']
    assert audit['collisions']['template_family']

def test_strict_split_audit(engine):
    rows=strict_split(generate_evaluation(engine.tables),engine.tables)
    assert len(rows)==1050
    assert audit_splits(rows,engine.tables)['passed']
    assert all(sum(q.split==s for q in rows)>0 for s in ['train','validation','test'])
    # Changing only a group ID must not fool reference/template auditing.
    rows[0].split='test';rows[0].template_group='invented'
    assert not audit_splits(rows,engine.tables)['passed']

def test_domain_interpretations_survive_budget(engine):
    r=engine.search(SearchRequest(query='다온 이체 건수',token_budget=4096))
    ids={t['table_id'] for t in r['selected_tables']}
    assert {f'다온_{i}_ledger' for i in range(7)}<=ids
    assert r['interpretation_preservation']['retained_groups']==7
    assert r['token_count']['total']<=4096
    assert r['action']=='clarify'

def test_insufficient_interpretation_budget_is_explicit(engine):
    r=engine.search(SearchRequest(query='다온 이체 건수',token_budget=512))
    assert r['action']=='clarify'
    assert not r['selected_tables']
    assert r['interpretation_preservation']['overflow']
    assert r['token_count']['total']<=512

def test_fact_scope_is_not_a_union_of_tags(engine):
    union=engine.tables[engine.lookup['다온_7_ledger']]
    assert not compatible_fact(union,Intent(business_domains=['오픈뱅킹'],filters={'unit':'다온'}))
    assert compatible_fact(union,Intent(business_domains=['오픈뱅킹'],filters={'unit':'다온'},all_domains=True))
    r=engine.search(SearchRequest(query='다온 오픈뱅킹과 전자금융 이체 건수 비교'))
    assert {'다온_0_ledger','다온_1_ledger'}<={t['table_id'] for t in r['selected_tables']}

def test_aggregation_interpretations(engine):
    r=engine.search(SearchRequest(query='다온 오픈뱅킹 이체 처리 현황',token_budget=4096))
    assert {'다온_1_ledger','다온_1_request'}<={t['table_id'] for t in r['selected_tables']}
