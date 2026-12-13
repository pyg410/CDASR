import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import networkx as nx
import streamlit as st
from app.models import Settings, SearchRequest, Turn, STRATEGIES
from app.data import generate_catalog
from app.pipeline import Engine
st.set_page_config(page_title='CDASR Research Lab',layout='wide')
st.title('Context-aware Schema Retrieval Lab')
st.caption('Synthetic financial metadata · TF-IDF fallback and heuristic reranker · measured values only')
@st.cache_resource
def get_engine():
    e=Engine(generate_catalog());e.prepare();return e
engine=get_engine()
page=st.sidebar.radio('View',['Search Playground','Conversation','Pipeline','Score Distribution','Relationship Graph','Benchmarks','Failure Analysis'])
strategy=st.sidebar.selectbox('Strategy',STRATEGIES,index=13);top_k=st.sidebar.slider('Top K',1,100,20)
budget=st.sidebar.select_slider('Token budget',options=[512,1024,2048,4096,8192],value=4096)
lam=st.sidebar.slider('MMR lambda',0.,1.,.75,.25)
flags={f:st.sidebar.checkbox(f,value=strategy=='full') for f in ['rewrite','dynamic_mmr','adaptive','ambiguity','graph','budget']}
if page=='Search Playground':
    q=st.text_input('질문','다온 오픈뱅킹 연령대별 이체 금액을 알려줘')
    history=st.text_area('이전 사용자 발화 (한 줄에 한 턴)')
    if st.button('Search'):
        # Session-local configuration; do not mutate a resource shared across users.
        local=Engine(engine.tables,engine.settings.model_copy(update={'mmr_lambda':lam})) if lam!=engine.settings.mmr_lambda else engine
        st.session_state.result=local.search(SearchRequest(query=q,conversation_history=[Turn(role='user',content=x) for x in history.splitlines() if x],retrieval_strategy=strategy,top_k=top_k,token_budget=budget,feature_flags=flags))
    if 'result' in st.session_state:
        r=st.session_state.result;st.write(r['rewritten_query']);st.json(r['extracted_intent']);st.info(r['clarification_question'] or r['ambiguity_status']);st.dataframe(r['selected_tables']);st.json({k:r[k] for k in ['domain_scores','ambiguity_score','token_count','total_latency_ms','cutoff','fallback_history']})
elif page=='Conversation':
    history=st.session_state.setdefault('history',[])
    for turn in history:
        with st.chat_message(turn['role']):st.write(turn['content'])
    if q:=st.chat_input('질문 또는 추가 질문에 대한 답변'):
        combined=(st.session_state.get('pending','')+' '+q).strip()
        r=engine.search(SearchRequest(query=combined,conversation_history=[Turn(**t) for t in history],token_budget=budget))
        answer=r['clarification_question'] or ', '.join(t['name'] for t in r['selected_tables']) or '답변 가능한 테이블이 없습니다.'
        history.extend([{'role':'user','content':q},{'role':'assistant','content':answer}]);st.session_state.pending=combined if r['clarification_question'] else '';st.session_state.result=r;st.rerun()
    if st.button('Reset conversation'):st.session_state.history=[];st.session_state.pending='';st.rerun()
elif page in ['Pipeline','Score Distribution','Relationship Graph']:
    r=st.session_state.get('result')
    if not r:st.info('Run a search first.');st.stop()
    if page=='Pipeline':st.plotly_chart(go.Figure(go.Funnel(y=[s['stage'] for s in r['stage_metrics']],x=[s['count'] for s in r['stage_metrics']])),use_container_width=True)
    elif page=='Score Distribution':
        selected=pd.DataFrame([{'table_id':t['table_id'],'score':t['score'],'selected':True} for t in r['selected_tables']]);rejected=pd.DataFrame([{**t,'selected':False} for t in r['rejected_candidates']]);df=pd.concat([selected,rejected],ignore_index=True).sort_values('score',ascending=False);df['rank']=range(1,len(df)+1);st.plotly_chart(px.scatter(df,x='rank',y='score',color='selected',hover_data=['table_id']));st.json(r['cutoff'])
    else:
        ids={engine.lookup[t['table_id']] for t in r['selected_tables']};allowed=set(engine.allowed(('public',)));nodes=ids|{n for i in ids for n in engine.graph.neighbors(i) if n in allowed};g=engine.graph.subgraph(nodes);pos=nx.spring_layout(g,seed=42);fig=go.Figure()
        for a,b,attrs in g.edges(data=True):fig.add_trace(go.Scatter(x=[pos[a][0],pos[b][0]],y=[pos[a][1],pos[b][1]],mode='lines',name=attrs['kind'],hoverinfo='name'))
        fig.add_trace(go.Scatter(x=[pos[n][0] for n in g],y=[pos[n][1] for n in g],mode='markers',text=[engine.tables[n].logical_table_name for n in g],marker={'size':12,'color':['orange' if n in ids else 'gray' for n in g]},hoverinfo='text'));st.plotly_chart(fig)
elif page=='Benchmarks':
    path=Path('reports/benchmark_summary.csv')
    if not path.exists():st.info('Run make benchmark-quick first.');st.stop()
    df=pd.read_csv(path);st.dataframe(df);st.plotly_chart(px.scatter(df,x='candidate_count',y='recall',color='experiment',size='tokens',hover_data=['latency_ms_p95']))
    for file in ['ablation_results.csv','robustness_results.csv','latency_results.csv','by_question_type.csv']:
        p=Path('reports')/file
        if p.exists():st.subheader(file);st.dataframe(pd.read_csv(p))
else:
    p=Path('reports/failure_cases.jsonl')
    if not p.exists():st.info('Run benchmark first.');st.stop()
    rows=[json.loads(x) for x in p.read_text().splitlines()];idx=st.selectbox('Failure',range(len(rows)),format_func=lambda i:rows[i]['experiment']+' / '+rows[i]['query_id']);st.json(rows[idx])
