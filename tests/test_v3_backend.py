import json
import httpx
from app.backends import OpenSearchRetrievalBackend
from app.data import generate_catalog

def test_remote_contract_filters_and_local_acl_guard():
    tables=generate_catalog();seen=[];allowed=[0]
    backend=OpenSearchRetrievalBackend(tables,'http://localhost:9200','test')
    backend.client.close()
    def handle(req):
        seen.append(json.loads(req.content))
        return httpx.Response(200,json={'hits':{'hits':[{'_id':tables[0].table_id,'_score':3},{'_id':tables[1].table_id,'_score':9}]}})
    backend.client=httpx.Client(base_url='http://localhost:9200',transport=httpx.MockTransport(handle))
    scores=backend.score('이체',allowed)
    assert scores[0]==3 and scores[1]==0
    assert 'access_level' in json.dumps(seen)
    backend.close()
