"""Loopback PoC API. Header identity is a demo identity, not production authentication."""
import json
import os
from contextlib import asynccontextmanager
from pathlib import Path
from threading import RLock
from uuid import uuid4
from fastapi import FastAPI, Depends, Header, HTTPException
from pydantic import BaseModel, Field
from app.models import SearchRequest, SessionState, Table, Evaluation, Turn
from app.data import generate_catalog, load_jsonl
from app.pipeline import Engine
from app.selection import metadata

sessions={};session_locks={};benchmark_jobs={};session_lock=RLock();engine=None
@asynccontextmanager
async def lifespan(app):
    global engine
    if engine is None:
        path=Path(os.getenv('CDASR_CATALOG','datasets/catalog-small.jsonl'))
        engine=Engine(load_jsonl(path,Table) if path.exists() else generate_catalog());engine.prepare()
    yield

app=FastAPI(title='CDASR Research PoC',version='0.1.0',lifespan=lifespan)
def identity(x_user_id:str=Header(default='demo',max_length=100)):
    # No request-controlled clearance: all API callers are public in this PoC.
    return x_user_id,('public',)

def scoped_search(req,user,access):
    if not req.session_id:
        return engine.search(req,access)
    key=(user,req.session_id)
    with session_lock:
        lock=session_locks.setdefault(key,RLock())
    # Serialize a single conversation; different users/sessions can search concurrently.
    with lock:
        state=sessions.setdefault(key,SessionState(session_id=req.session_id))
        if not req.conversation_history:
            req=req.model_copy(update={'conversation_history':state.conversation_history[-50:]})
        result=engine.search(req,access)
        state.conversation_history=(req.conversation_history+[Turn(role='user',content=req.query)])[-50:]
        state.active_business_domains=result['extracted_intent']['business_domains']
        state.active_filters=result['extracted_intent']['filters']
        state.active_time_range=result['extracted_intent']['time_range']
        state.unresolved_slots=result['extracted_intent']['unresolved_slots']
        state.previous_candidates=[t['table_id'] for t in result['selected_tables']]
        state.selected_tables=state.previous_candidates
        state.context_confidence=1-result['ambiguity_score']
        return result

@app.post('/search')
def search(req:SearchRequest,principal=Depends(identity)):
    try:return scoped_search(req,*principal)
    except ValueError as exc:raise HTTPException(422,str(exc)) from exc

class ClarifyRequest(BaseModel):
    session_id:str=Field(max_length=100)
    answer:str=Field(min_length=1,max_length=2000)
@app.post('/clarify')
def clarify(req:ClarifyRequest,principal=Depends(identity)):
    user,access=principal
    key=(user,req.session_id)
    with session_lock:
        lock=session_locks.setdefault(key,RLock())
    with lock:
        state=sessions.get(key)
        if state is None:raise HTTPException(404,'Session not found')
        previous=next((t.content for t in reversed(state.conversation_history) if t.role=='user'),'')
        state.clarification_history.append(req.answer)
        return scoped_search(SearchRequest(query=previous+' '+req.answer,session_id=req.session_id),user,access)

@app.delete('/sessions/{session_id}')
def reset(session_id:str,principal=Depends(identity)):
    key=(principal[0],session_id)
    with session_lock:lock=session_locks.setdefault(key,RLock())
    with lock:sessions.pop(key,None)
    return {'reset':True}

@app.get('/catalog/tables')
def catalog(offset:int=0,limit:int=50,principal=Depends(identity)):
    if offset<0 or not 1<=limit<=100:raise HTTPException(422,'Invalid page')
    allowed=engine.allowed(principal[1]);ids={engine.tables[i].table_id for i in allowed}
    return [metadata(engine.tables[i],1,ids) for i in allowed[offset:offset+limit]]

@app.get('/catalog/tables/{table_id}')
def table(table_id:str,principal=Depends(identity)):
    allowed=engine.allowed(principal[1]);i=engine.lookup.get(table_id)
    if i not in allowed:raise HTTPException(404,'Table not found')
    return metadata(engine.tables[i],3,{engine.tables[j].table_id for j in allowed})

@app.get('/catalog/graph/{table_id}')
def graph(table_id:str,principal=Depends(identity)):
    allowed=set(engine.allowed(principal[1]));i=engine.lookup.get(table_id)
    if i not in allowed:raise HTTPException(404,'Table not found')
    nodes={i}|(set(engine.graph.neighbors(i))&allowed)
    return {'nodes':[engine.tables[j].table_id for j in sorted(nodes)],'edges':[{'source':engine.tables[a].table_id,'target':engine.tables[b].table_id,**attrs} for a,b,attrs in engine.graph.subgraph(nodes).edges(data=True)]}

class BenchmarkRequest(BaseModel):
    strategies:list[str]=Field(default_factory=lambda:['hybrid','full'],max_length=14)
    limit:int=Field(default=30,ge=1,le=350)
@app.post('/benchmark')
def benchmark(req:BenchmarkRequest,principal=Depends(identity)):
    from benchmark.runner import run
    from app.models import STRATEGIES
    if any(s not in STRATEGIES for s in req.strategies):raise HTTPException(422,'Invalid strategy')
    path=Path('datasets/evaluation.jsonl')
    if not path.exists():raise HTTPException(409,'Run dataset generation first')
    job=uuid4().hex;out=Path('reports/api')/job
    queries=[q for q in load_jsonl(path,Evaluation) if q.split=='test'][:req.limit]
    run(engine,queries,out,[{'name':s+'@20','strategy':s,'top_k':20,'flags':{}} for s in req.strategies],resume=False)
    # Owner mapping does not expose other users' jobs.
    with session_lock:benchmark_jobs[principal[0]]=job
    return {'job_id':job,'status':'completed'}

@app.get('/benchmark/results')
def results(principal=Depends(identity)):
    import pandas as pd
    job=benchmark_jobs.get(principal[0])
    if not job:return []
    frame=pd.read_csv(Path('reports/api')/job/'benchmark_summary.csv')
    return json.loads(frame.to_json(orient='records'))

@app.get('/health')
def health():return {'status':'ok','catalog_count':len(engine.tables) if engine else 0,'backend':engine.settings.embedding_backend if engine else None}
