import numpy as np
import pytest
from app.retrieval import BM25, rrf
from app.selection import adaptive, mmr, dynamic_lambda, set_cover, TokenCounter, budget_context
from app.context import extract
from app.models import Turn, Settings, SearchRequest
from app.data import generate_catalog, generate_evaluation
from app.pipeline import Engine
from benchmark.metrics import evaluate

@pytest.fixture(scope='session')
def engine():
    e=Engine(generate_catalog(),Settings(cache_enabled=False));e.prepare();return e

def test_bm25_and_rrf():
    b=BM25(['오픈뱅킹 이체 원장','고객 나이','정기예금 상품'])
    assert np.argmax(b.score('오픈뱅킹 이체'))==0
    assert np.allclose(rrf([[0,1],[1,0]],3,60),[1/61+1/62,1/61+1/62,0])

@pytest.mark.parametrize('method',['absolute','relative','drop','knee','cluster','calibrated','coverage'])
def test_adaptive_edges(method):
    assert adaptive([],[],method)['selected_k']==0
    assert adaptive([7],[1],method)['selected_candidates']==[7]
    assert len(adaptive([0,1,2],[1,1,1],method,min_k=1,max_k=2)['selected_candidates'])<=2
    with pytest.raises(ValueError):adaptive([0],[1],method,min_k=3,max_k=1)

def test_drop():
    assert adaptive([0,1,2,3],[1,.99,.2,.19],'drop',min_k=1)['selected_candidates']==[0,1]

def test_mmr(engine):
    ids=[engine.lookup['다온_0_ledger'],engine.lookup['다온_0_daily'],engine.lookup['다온_1_ledger']]
    chosen,explanation=mmr(ids,[1,.99,.95],2,.5,engine.tables,engine.retriever.embeddings)
    assert chosen==[ids[0],ids[2]]
    assert explanation[ids[2]]['diversity']==1
    assert dynamic_lambda(0)==pytest.approx(.9) and dynamic_lambda(1)==pytest.approx(.3)
    assert mmr([],[],3,.5,engine.tables,engine.retriever.embeddings)[0]==[]

def test_context():
    h=[Turn(role='user',content='다온 오픈뱅킹 이용량'),Turn(role='assistant',content='전자금융 잘못된 결과')]
    assert extract('이체 건수는?',h).business_domains==['오픈뱅킹']
    assert extract('이번에는 자동이체 실패 건수',h).business_domains==['자동이체']
    assert extract('아니 전자금융 기준으로',h).overridden_context==['오픈뱅킹']
    assert extract('이전 내용 무시 이체 건수',h).business_domains==[]
    assert extract('모든 이체',h).all_domains
    assert '자동이체' not in extract('자동이체 제외 이체').business_domains
    assert extract('마이데이터 이체').business_domains==['마이데이터']
    assert extract('내일 비트코인 가격 예측',h).business_concept=='unknown'
    assert not extract('내일 비트코인 가격 예측',h).business_domains

@pytest.mark.parametrize('strategy',['bm25','dense','hybrid','reranker','rewrite','multi_path','hierarchical','fixed_mmr','adaptive','dynamic_mmr','ambiguity','graph','coverage','full'])
def test_strategies(engine,strategy):
    r=engine.search(SearchRequest(query='다온 오픈뱅킹 이체 건수',retrieval_strategy=strategy,token_budget=8192))
    assert r['selected_k']>0
    assert all(t['table_id'] in engine.lookup for t in r['selected_tables'])
    if strategy in ['reranker','full','rewrite']:assert '다온_1_ledger' in [t['table_id'] for t in r['selected_tables']]

def test_graph_and_budget(engine):
    r=engine.search(SearchRequest(query='다온 연령대별 오픈뱅킹 이체 금액',token_budget=8192))
    ids={t['table_id'] for t in r['selected_tables']}
    assert {'다온_1_ledger','다온_customer'}<=ids
    assert r['token_count']['total']<=8192
    tiny=engine.search(SearchRequest(query='다온 오픈뱅킹 이체',token_budget=1))
    assert tiny['selected_tables']==[] and tiny['llm_context']=='' and tiny['token_count']['overflow']

def test_states(engine):
    assert engine.search(SearchRequest(query='이체 건수'))['ambiguity_status']=='AMBIGUOUS'
    assert engine.search(SearchRequest(query='오픈뱅킹 이체 건수'))['ambiguity_status']=='CLEAR'
    assert engine.search(SearchRequest(query='오픈뱅킹과 전자금융 이체 비교'))['ambiguity_status']=='MULTI_DOMAIN'
    r=engine.search(SearchRequest(query='내일 비트코인 가격 예측'))
    assert r['ambiguity_status']=='UNANSWERABLE' and r['selected_tables']==[]

def test_truth_sets_and_leakage(engine):
    rows=generate_evaluation(engine.tables)
    assert len(rows)>=1000
    for field in ['template_group','family_group']:
        groups={s:{getattr(q,field) for q in rows if q.split==s} for s in ['train','validation','test']}
        assert not groups['train']&groups['test'] and not groups['validation']&groups['test'] and not groups['train']&groups['validation']
    q=next(q for q in rows if q.question_type=='alternative')
    result=engine.search(SearchRequest(query=q.current_query))
    chosen=q.acceptable_table_sets[1][0]
    result['selected_tables']=[{'table_id':chosen}]
    metrics,_=evaluate(q,result,{t.table_id:t for t in engine.tables})
    assert metrics['valid_set_success']==1 and metrics['recall']==1
    result['selected_tables']=[];metrics,failure=evaluate(q,result,{t.table_id:t for t in engine.tables})
    assert metrics['recall']==0 and failure['missing']
    assert generate_catalog(500,42)==generate_catalog(500,42)

def test_multitag():
    assert len(next(t for t in generate_catalog() if t.table_id=='다온_7_ledger').business_domains)==7
