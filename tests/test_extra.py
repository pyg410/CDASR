import networkx as nx
from app.models import Settings, SearchRequest, Intent
from app.data import generate_catalog
from app.pipeline import Engine
from app.graph import build_graph,expand
from app.selection import set_cover,TokenCounter,budget_context

def test_no_semantic_join_and_missing_fk():
    tables=generate_catalog();lookup={t.table_id:i for i,t in enumerate(tables)};graph,joins=build_graph(tables)
    source=lookup['다온_1_ledger'];target=lookup['다온_customer']
    assert nx.has_path(joins,source,target)
    tables[source].foreign_keys=[]
    _,joins=build_graph(tables)
    result,extra=expand([source],Intent(entity=['연령대']),tables,joins,list(range(len(tables))),2,8)
    assert target not in result and not extra

def test_empty_authorization():
    e=Engine(generate_catalog(),Settings(cache_enabled=False))
    r=e.search(SearchRequest(query='이체 건수'),access=())
    assert not r['selected_tables'] and not r['detected_domains']

def test_large_transfer_count():
    tables=generate_catalog(10000)
    assert len(tables)==10000
    assert sum('이체' in t.business_concepts for t in tables)>=3000

def test_dashboard_smoke():
    from streamlit.testing.v1 import AppTest
    app=AppTest.from_file(str(__import__('pathlib').Path('dashboard/app.py').resolve()),default_timeout=30).run()
    assert not app.exception
    app.button[0].click().run();assert not app.exception
    for view in ['Pipeline','Score Distribution','Relationship Graph','Conversation']:
        app.sidebar.radio[0].set_value(view).run();assert not app.exception
