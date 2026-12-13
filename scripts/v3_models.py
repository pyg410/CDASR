"""Pinned CPU model smoke benchmark; separate from 500-table holdout results."""
import gc,json,time,resource,os
from pathlib import Path
os.environ.setdefault('HF_HOME',str(Path('artifacts/hf').resolve()))
os.environ.setdefault('HF_HUB_DISABLE_XET','1')
import numpy as np
import pandas as pd
import torch
from sentence_transformers import SentenceTransformer,CrossEncoder
from app.data import generate_catalog
from app.retrieval import table_text

def main():
    out=Path('reports/v3/models');out.mkdir(parents=True,exist_ok=True)
    revisions=json.loads(Path('reports/v3/model_revisions.json').read_text());torch.set_num_threads(4)
    # Unambiguous synthetic smoke labels, not held-out research accuracy.
    tables=[t for t in generate_catalog() if t.table_id.startswith('다온_') and t.data_type in ['거래 원장','통합 테이블','거래 요청 로그']]
    texts=[table_text(t) for t in tables]
    questions=[('다온 '+d+' 이체 건수',f'다온_{i}_ledger') for i,d in enumerate(['전자금융','오픈뱅킹','타행환','당행 이체','자동이체','펌뱅킹','예약이체'])]
    rows=[];status={}
    for name in ['intfloat/multilingual-e5-base','BAAI/bge-m3']:
        try:
            tick=time.perf_counter();model=SentenceTransformer(name,revision=revisions[name],device='cpu');load=time.perf_counter()-tick
            model.max_seq_length=256;prefix='passage: ' if 'e5' in name else ''
            tick=time.perf_counter();embedding=model.encode([prefix+t for t in texts],batch_size=4,normalize_embeddings=True);index_time=time.perf_counter()-tick
            for query,gold in questions:
                tick=time.perf_counter();vector=model.encode([('query: ' if 'e5' in name else '')+query],normalize_embeddings=True)[0];scores=embedding@vector
                ids=np.argsort(-scores)[:5];rows.append({'model':name,'revision':revisions[name],'query':query,'catalog_count':len(tables),'recall_at_5':float(gold in [tables[i].table_id for i in ids]),'query_ms':(time.perf_counter()-tick)*1000,'load_seconds':load,'index_seconds':index_time,'kind':'smoke_only'})
            status[name]={'status':'EXECUTED','revision':revisions[name]};del model;gc.collect()
        except Exception as exc:status[name]={'status':'NOT_RUN','error':str(exc)}
        (out/'execution_status.json').write_text(json.dumps(status,indent=2));pd.DataFrame(rows).to_csv(out/'model_comparison.csv',index=False)
    name='BAAI/bge-reranker-v2-m3'
    try:
        tick=time.perf_counter();model=CrossEncoder(name,revision=revisions[name],device='cpu',max_length=256);load=time.perf_counter()-tick
        for query,gold in questions:
            tick=time.perf_counter();scores=model.predict([(query,t) for t in texts],batch_size=4);ids=np.argsort(-scores)[:5]
            rows.append({'model':name,'revision':revisions[name],'query':query,'catalog_count':len(tables),'recall_at_5':float(gold in [tables[i].table_id for i in ids]),'query_ms':(time.perf_counter()-tick)*1000,'load_seconds':load,'kind':'smoke_only'})
        status[name]={'status':'EXECUTED','revision':revisions[name]}
    except Exception as exc:status[name]={'status':'NOT_RUN','error':str(exc)}
    (out/'execution_status.json').write_text(json.dumps(status,indent=2))
    if rows:pd.DataFrame(rows).to_csv(out/'model_comparison.csv',index=False)
    print(json.dumps(status,indent=2),flush=True)
if __name__=='__main__':main()
