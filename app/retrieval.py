"""Local BM25, TF-IDF/real embeddings, RRF, field paths and soft group routing."""
import re
import time
from collections import Counter, defaultdict
from threading import RLock
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from scipy import sparse
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.cluster import MiniBatchKMeans, AgglomerativeClustering, DBSCAN
from sklearn.decomposition import TruncatedSVD
from app.context import normalize


def tokenize(text):
    words=re.findall(r'[a-z0-9_]+|[가-힣]+',normalize(text))
    # Korean eojeol + character bigrams: offline, no morphological analyzer dependency.
    return words+[w[j:j+2] for w in words if re.search('[가-힣]',w) for j in range(len(w)-1)]

def table_text(t,field='all',enrich=True):
    fields={
        'name':f'{t.schema_name} {t.logical_table_name} {t.physical_table_name}',
        'description':t.description,
        'column_name':' '.join(c.logical_column_name+' '+c.physical_column_name for c in t.columns),
        'column_description':' '.join(c.description for c in t.columns),
        'domain':' '.join(t.business_domains+t.business_concepts),
        'questions':' '.join(t.answerable_questions),
    }
    if field!='all': return fields[field] or 'empty'
    return ' '.join(fields.values())+' '+(' '.join(t.keywords+t.synonyms)+f' {t.data_type} {t.data_granularity} {t.business_purpose}' if enrich else '')

class BM25:
    def __init__(self,texts,k1=1.5,b=.75):
        self.n=len(texts); self.k1=k1; self.b=b
        counts=[Counter(tokenize(t)) for t in texts]; self.length=np.array([sum(c.values()) for c in counts]); self.avg=max(self.length.mean(),1)
        self.postings=defaultdict(list)
        for i,c in enumerate(counts):
            for w,tf in c.items(): self.postings[w].append((i,tf))
    def score(self,query,allowed=None):
        scores=np.zeros(self.n)
        permitted=set(allowed) if allowed is not None else None
        for word in set(tokenize(query)):
            posting=self.postings.get(word,[])
            if not posting: continue
            df=len(posting)
            if permitted is not None:posting=[(i,tf) for i,tf in posting if i in permitted]
            if not posting:continue
            ids,tf=np.array(posting).T; idf=np.log(1+(self.n-df+.5)/(df+.5))
            scores[ids]+=idf*tf*(self.k1+1)/(tf+self.k1*(1-self.b+self.b*self.length[ids]/self.avg))
        return scores

def ranks(scores,allowed=None,limit=None):
    ids=np.arange(len(scores)) if allowed is None else np.asarray(allowed,dtype=int)
    ids=ids[np.argsort(-np.asarray(scores)[ids],kind='stable')]
    return ids[:limit] if limit else ids

def rrf(rankings,n,k=60):
    out=np.zeros(n)
    for ranking in rankings:
        for rank,idx in enumerate(ranking,1): out[idx]+=1/(k+rank)
    return out

def scale(scores):
    s=np.asarray(scores,dtype=float)
    if len(s)==0:return s
    if np.ptp(s)<1e-12:return np.ones_like(s) if s[0]>0 else np.zeros_like(s)
    return (s-s.min())/np.ptp(s)

class Retriever:
    def __init__(self,tables,settings):
        start=time.perf_counter(); self.tables=tables; self.settings=settings; self.n=len(tables)
        texts=[table_text(t) for t in tables]; self.bm25=BM25(texts)
        from app.backends import LocalRetrievalBackend,OpenSearchRetrievalBackend
        self.backend=LocalRetrievalBackend(self.bm25) if settings.retrieval_backend=='local' else OpenSearchRetrievalBackend(tables,settings.opensearch_url,settings.opensearch_index,settings.opensearch_filter)
        self.vectorizer=TfidfVectorizer(analyzer='char',ngram_range=(2,4),max_features=40000,sublinear_tf=True,dtype=np.float32)
        self.lexical=self.vectorizer.fit_transform(texts)
        self.model=None; self.cross_encoder=None
        if settings.embedding_backend=='sentence_transformers':
            from sentence_transformers import SentenceTransformer
            self.model=SentenceTransformer(settings.model_id,revision=settings.model_revision,device=settings.device)
            self.model.max_seq_length=settings.max_length
            prefix='passage: ' if 'e5' in settings.model_id else ''
            self.embeddings=self.model.encode([prefix+t for t in texts],batch_size=settings.batch_size,normalize_embeddings=True)
        else: self.embeddings=self.lexical
        if settings.reranker_backend=='cross_encoder':
            from sentence_transformers import CrossEncoder
            self.cross_encoder=CrossEncoder(settings.reranker_model,revision=settings.reranker_revision,device=settings.device,max_length=settings.max_length)
        self.fields={}; self.groups=None;self.init_lock=RLock()
        self.executor=ThreadPoolExecutor(max_workers=4)
        self.build_seconds=time.perf_counter()-start
    def dense(self,q):
        if self.model:
            v=self.model.encode([('query: ' if 'e5' in self.settings.model_id else '')+q],normalize_embeddings=True)[0]
            return self.embeddings@v
        return (self.lexical@self.vectorizer.transform([q]).T).toarray().ravel()
    def retrieve(self,q,method,allowed):
        if method=='bm25': return self.backend.score(q,allowed)
        if method=='dense': return self.dense(q)
        a=self.executor.submit(self.backend.score,q,allowed); b=self.executor.submit(self.dense,q)
        return rrf([ranks(a.result(),allowed,self.settings.pool_size),ranks(b.result(),allowed,self.settings.pool_size)],self.n,self.settings.rrf_k)
    def multi_path(self,q,allowed):
        # Built before serving concurrent requests by Engine.prepare().
        with self.init_lock:
            if not self.fields: self.fields={f:BM25([table_text(t,f) for t in self.tables]) for f in ['name','description','column_name','column_description','domain','questions']}
        jobs=[self.executor.submit(index.score,q) for index in self.fields.values()] if self.settings.retrieval_backend=='local' else [self.executor.submit(self.backend.score,q,allowed,f) for f in self.fields]
        rankings=[ranks(j.result(),allowed,self.settings.pool_size) for j in jobs]
        hypothetical=q+' 거래 식별자 거래 일자 이체 금액 고객 식별자'
        rankings.append(ranks(self.dense(hypothetical),allowed,self.settings.pool_size))
        return rrf(rankings,self.n,self.settings.rrf_k)
    def group_labels(self):
        if self.groups is not None:return self.groups
        s=self.settings
        if s.hierarchy=='metadata': self.groups=[tuple(t.business_domains) for t in self.tables]
        else:
            x=TruncatedSVD(n_components=min(32,self.lexical.shape[1]-1),random_state=s.seed).fit_transform(self.lexical)
            if s.hierarchy=='kmeans': labels=MiniBatchKMeans(n_clusters=min(s.group_count,self.n),random_state=s.seed,n_init=3).fit_predict(x)
            elif s.hierarchy=='agglomerative': labels=AgglomerativeClustering(n_clusters=min(s.group_count,self.n)).fit_predict(x)
            elif s.hierarchy=='density': labels=DBSCAN(eps=.3,min_samples=3).fit_predict(x)
            else: raise ValueError('Unknown hierarchy')
            self.groups=[(str(label),) for label in labels]
        return self.groups
    def hierarchical(self,q,base,allowed,intent):
        groups=self.group_labels(); members=defaultdict(list)
        for i in allowed:
            for group in groups[i]:members[group].append(i)
        qv=self.vectorizer.transform([q])
        gscore={g:float(np.asarray(self.lexical[ids].mean(axis=0)).ravel()@qv.toarray().ravel()) for g,ids in members.items()}
        selected=sorted(gscore,key=gscore.get,reverse=True)[:self.settings.group_count]
        routed={i for g in selected for i in members[g]}
        out=base.copy()
        if self.settings.routing=='hard':out[[i for i in allowed if i not in routed]]=-np.inf
        else:
            out=scale(base)
            for i in routed:out[i]+=.15
        return out
    def rerank(self,q,ids,base,intent):
        ids=list(ids)[:self.settings.reranker_count]
        if not ids:return ids,np.array([])
        if self.cross_encoder:
            scores=np.asarray(self.cross_encoder.predict([(q,table_text(self.tables[i])) for i in ids],batch_size=self.settings.batch_size))
        else:
            scores=scale(base[ids])*.3
            for j,i in enumerate(ids):
                t=self.tables[i]; overlap=set(intent.business_domains)&set(t.business_domains)
                if intent.business_domains:scores[j]+=.45*bool(overlap)-.35*(not overlap)
                unit=intent.filters.get('unit')
                if unit:scores[j]+=.4*(t.coverage_scope.get('unit')==unit)-.5*(t.coverage_scope.get('unit')!=unit)
                scores[j]+=.3*(t.data_type in ['거래 원장','통합 테이블'])+.2*(t.certification_level=='certified')-.4*(t.lifecycle_status!='active')
                scores[j]+=.15*(t.data_granularity==intent.granularity)
                if intent.all_domains:scores[j]+=.5*(t.data_type=='통합 테이블')
                for entity in intent.entity:scores[j]+=.2*any(entity in c.semantic_type for c in t.columns)
        order=np.argsort(-scores,kind='stable')
        return [ids[i] for i in order],scores[order]

    def retrieve_subset(self,q,method,allowed):
        ids=np.asarray(allowed,dtype=int);out=np.zeros(self.n)
        if not len(ids):return out
        lexical=self.backend.score(q,list(ids))
        if method=='bm25':return lexical
        if self.model:
            vector=self.model.encode([('query: ' if 'e5' in self.settings.model_id else '')+q],normalize_embeddings=True)[0]
            out[ids]=self.embeddings[ids]@vector
        else:out[ids]=(self.lexical[ids]@self.vectorizer.transform([q]).T).toarray().ravel()
        if method=='dense':return out
        # Do not assign evidence to arbitrary zero-score tails.
        a=[int(i) for i in ranks(lexical,ids) if lexical[i]>0]
        b=[int(i) for i in ranks(out,ids) if out[i]>0]
        return rrf([a,b],self.n,self.settings.rrf_k)
