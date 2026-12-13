"""Lexical backend contract. Dense fusion stays local and is explicitly counted."""
import json
from typing import Protocol
import httpx
import numpy as np

class RetrievalBackend(Protocol):
    def score(self,query,allowed,field='text'): ...
    def close(self): ...

class LocalRetrievalBackend:
    def __init__(self,bm25):self.bm25=bm25
    def score(self,query,allowed,field='text'):return self.bm25.score(query,allowed)
    def close(self):pass

class OpenSearchRetrievalBackend:
    def __init__(self,tables,url,index,filter_mode='metadata'):
        self.tables=tables;self.lookup={t.table_id:i for i,t in enumerate(tables)}
        self.client=httpx.Client(base_url=url,timeout=30);self.index=index;self.filter_mode=filter_mode
    def index_tables(self,tables):
        from app.retrieval import table_text
        mapping={'mappings':{'properties':{'access_level':{'type':'keyword'},'business_domains':{'type':'keyword'},'unit':{'type':'keyword'}}}}
        exists=self.client.head('/'+self.index)
        if exists.status_code==404:self.client.put('/'+self.index,json=mapping).raise_for_status()
        else:exists.raise_for_status()
        batch=[]
        for t in tables:
            doc={'text':table_text(t),'access_level':t.access_level,'business_domains':t.business_domains,'unit':t.coverage_scope.get('unit')}
            doc.update({field:table_text(t,field) for field in ['name','description','column_name','column_description','domain','questions']})
            batch += [json.dumps({'index':{'_index':self.index,'_id':t.table_id}}),json.dumps(doc,ensure_ascii=False)]
        response=self.client.post('/_bulk?refresh=wait_for',content=('\n'.join(batch)+'\n').encode(),headers={'Content-Type':'application/x-ndjson'})
        response.raise_for_status()
        if response.json().get('errors'):raise RuntimeError('OpenSearch indexing failed')
    def score(self,query,allowed,field='text'):
        scores=np.zeros(len(self.tables));allowed_set=set(allowed)
        if not allowed:return scores
        filters=[{'terms':{'access_level':sorted({self.tables[i].access_level for i in allowed})}}]
        if self.filter_mode=='ids':filters.append({'ids':{'values':[self.tables[i].table_id for i in allowed]}})
        else:
            domains={d for i in allowed for d in self.tables[i].business_domains}
            units={self.tables[i].coverage_scope.get('unit') for i in allowed}
            if domains:filters.append({'terms':{'business_domains':sorted(domains)}})
            if None not in units:filters.append({'terms':{'unit':sorted(units)}})
        response=self.client.post('/'+self.index+'/_search',json={'size':min(1000,len(allowed)),'query':{'bool':{'must':{'match':{field:query}},'filter':filters}},'_source':False})
        response.raise_for_status();body=response.json()
        if body.get('timed_out') or body.get('_shards',{}).get('failed',0):raise RuntimeError('OpenSearch incomplete search')
        for hit in body['hits']['hits']:
            i=self.lookup.get(hit['_id'])
            if i in allowed_set:scores[i]=float(hit['_score'])
        return scores
    def close(self):self.client.close()
