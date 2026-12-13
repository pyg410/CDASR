import copy
import json
import time
from collections import OrderedDict
from threading import RLock
import numpy as np
from app.models import Settings, SearchRequest, STRATEGIES
from app.context import legacy_extract as extract, rewrite, concepts
from app.retrieval import Retriever, ranks, rrf, scale, BM25, table_text
from app.selection import mmr, dynamic_lambda, adaptive, detect, clarification, set_cover, table_concepts, TokenCounter, budget_context, metadata, interpretation_representatives
from app.graph import build_graph, expand
from app.providers import MockProvider, JSONProvider

FEATURES=['rewrite','multi_path','hierarchical','reranker','ambiguity','dynamic_mmr','adaptive','graph','coverage','metadata_enrichment','budget','preserve_interpretations']
class Engine:
    def __init__(self,tables,settings=None):
        self.settings=settings or Settings.from_env();self.tables=tables;self.lookup={t.table_id:i for i,t in enumerate(tables)}
        self.retriever=Retriever(tables,self.settings);self.graph,self.joins=build_graph(tables)
        self.counter=TokenCounter(self.settings.tokenizer_id,self.settings.tokenizer_revision);self.provider=MockProvider() if self.settings.llm_provider=='mock' else JSONProvider(self.settings)
        self.cache=OrderedDict();self.lock=RLock()
    def prepare(self):
        self.retriever.multi_path('준비',list(range(len(self.tables)))); self.retriever.group_labels()
    def allowed(self,access):return [i for i,t in enumerate(self.tables) if t.access_level in access]
    def search(self,request:SearchRequest,access=('public',),conversation=None):
        if request.retrieval_strategy in ['full_v3','structured_baseline']:
            from app.pipeline_v3 import search
            return search(self,request,access,conversation)
        start=time.perf_counter();s=self.settings
        self.provider.begin_request()
        if request.retrieval_strategy not in STRATEGIES:raise ValueError('Unknown strategy')
        if set(request.feature_flags)-set(FEATURES+['llm_rewrite','llm_clarify','original_parallel','group_quota']):raise ValueError('Unknown feature flag')
        key=json.dumps([request.model_dump(),sorted(access),[(t.table_id,t.access_level) for t in self.tables],s.model_dump()],sort_keys=True)
        if s.cache_enabled and s.retrieval_backend=='local':
            with self.lock:
                if key in self.cache:
                    result=copy.deepcopy(self.cache[key]);result['cache_hit']=True;result['total_latency_ms']=(time.perf_counter()-start)*1000;result['llm_calls']=0;result['stage_metrics']=[];result['fallback_history']=[];return result
        method=request.retrieval_strategy
        flags={f:method=='full' for f in FEATURES}
        flags.update({f:True for f in ['reranker'] if method not in ['bm25','dense','hybrid']})
        if method in flags:flags[method]=True
        if method=='dynamic_mmr':flags['ambiguity']=True
        if method in ['fixed_mmr','dynamic_mmr']:flags['dynamic_mmr']=method=='dynamic_mmr'
        flags.update(request.feature_flags)
        history=request.conversation_history if flags['rewrite'] else []
        intent=self.provider.rewrite(request.query,history) if flags.get('llm_rewrite') else extract(request.query,history,s.context_window)
        q=rewrite(request.query,intent) if flags['rewrite'] else request.query
        allowed=self.allowed(access);allowed_set=set(allowed);allowed_ids={self.tables[i].table_id for i in allowed}
        stages=[];fallback=[];stage_start=time.perf_counter()
        def stage(name,ids):
            nonlocal stage_start
            now=time.perf_counter();stages.append({'stage':name,'count':len(ids),'table_ids':[self.tables[i].table_id for i in ids],'latency_ms':(now-stage_start)*1000});stage_start=now
        base=self.retriever.retrieve(q,method if method in ['bm25','dense'] else 'hybrid',allowed)
        if flags.get('original_parallel') and q!=request.query:
            original=self.retriever.retrieve(request.query,'hybrid',allowed);base=rrf([ranks(base,allowed,s.pool_size),ranks(original,allowed,s.pool_size)],len(self.tables),s.rrf_k)
        if flags['multi_path']:
            paths=self.retriever.multi_path(q,allowed);base=rrf([ranks(base,allowed,s.pool_size),ranks(paths,allowed,s.pool_size)],len(self.tables),s.rrf_k)
        if method=='full' and not flags['metadata_enrichment']:
            bare=BM25([table_text(t,enrich=False) for t in self.tables]).score(q);base=bare
        ids=list(ranks(base,allowed,s.pool_size));stage('retrieval',ids)
        if flags['hierarchical']:
            base=self.retriever.hierarchical(q,base,allowed,intent);ids=[int(i) for i in ranks(base,allowed,s.pool_size) if np.isfinite(base[i])];stage('hierarchical',ids)
        scores=base[ids]
        if flags['reranker']:ids,scores=self.retriever.rerank(q,ids,base,intent);stage('rerank',ids)
        score_map={i:float(v) for i,v in zip(ids,scores)};pool=list(ids)
        amb=detect(intent,ids,scores,self.tables,s.ambiguity_threshold,s.domain_aggregation)
        if not flags['ambiguity']:amb={**amb,'status':'CLEAR','score':0.}
        reasons={};cutoff=None
        if method=='fixed_mmr' or flags['dynamic_mmr']:
            lam=float(dynamic_lambda(amb['score'],s.lambda_min,s.lambda_max)) if flags['dynamic_mmr'] else s.mmr_lambda
            ids,reasons=mmr(ids,scores,min(len(ids),min(s.pool_size,max(request.top_k,s.max_k*2)) if flags['adaptive'] else request.top_k),lam,self.tables,self.retriever.embeddings,s.diversity,s.group_max if flags.get('group_quota') else None);stage('mmr',ids)
        else:lam=None
        if flags['adaptive']:
            cutoff=adaptive(ids,[score_map[i] for i in ids],s.adaptive_method,s.adaptive_threshold,s.min_k,s.max_k)
            ids=cutoff['selected_candidates']
            if amb['status']=='AMBIGUOUS':
                represented={d for i in ids for d in self.tables[i].business_domains}
                for i in pool:
                    if len(ids)>=s.max_k:break
                    domains=set(self.tables[i].business_domains)
                    if domains-represented:ids.append(i);represented|=domains
            stage('adaptive',ids)
        else:ids=ids[:request.top_k];stage('top_k',ids)
        expanded=[]
        if flags['graph']:
            # Use only permitted nodes, so even intermediate JOIN nodes are authorized.
            ids,expanded=expand(ids,intent,self.tables,self.joins.subgraph(allowed),allowed,s.graph_depth,s.graph_limit)
            for i in expanded:score_map[i]=max(score_map.values(),default=1)*.8
            stage('graph',ids)
        missing=[]
        if flags['coverage'] and amb['status']!='AMBIGUOUS':
            before=ids[:];ids,missing=set_cover(ids,score_map,self.tables,intent,self.joins.subgraph(allowed),s.max_k)
            if missing:
                # Exactly one bounded global fallback; semantic evidence, never gold coverage.
                fallback.append({'reason':'missing_semantic_elements','elements':missing,'attempt':1})
                extended=list(dict.fromkeys(before+pool));ids,missing=set_cover(extended,score_map,self.tables,intent,self.joins.subgraph(allowed),s.max_k)
            stage('coverage',ids)
        if amb['status']=='UNANSWERABLE':ids=[]
        question,options=clarification(intent,amb,self.tables,pool,'information_gain')
        if question and flags.get('llm_clarify'):question=self.provider.clarify(question,options)
        representatives=[]
        if flags['preserve_interpretations'] and amb['status']=='AMBIGUOUS':
            representatives=interpretation_representatives(pool,score_map,self.tables,intent)
            required=[i for group in representatives for i in group['ids']]
            ids=list(dict.fromkeys(required+ids))
            stage('interpretation_reserve',ids)
        else:required=[]
        pre_budget=list(ids)
        if flags['budget']:
            ids,prompt,tokens=budget_context(request.query,request.conversation_history,ids,self.tables,request.token_budget,self.counter,allowed_ids,True,required_ids=required)
        else:
            # Fixed-K baselines remain fixed-K; report unbounded full-schema prompt cost.
            ids,prompt,tokens=budget_context(request.query,request.conversation_history,ids,self.tables,10**9,self.counter,allowed_ids,False)
        stage('budget' if flags['budget'] else 'context',ids)
        interpretations=[]
        if amb['status']=='AMBIGUOUS':
            keyfn=(lambda t:t.data_type) if 'aggregation' in intent.unresolved_slots else (lambda t:', '.join(t.business_domains))
            for value in sorted({keyfn(self.tables[i]) for i in ids}):
                interpretations.append({'label':value,'table_ids':[self.tables[i].table_id for i in ids if keyfn(self.tables[i])==value]})
        preservation={'requested_groups':len(representatives),
                      'retained_groups':sum(set(group['ids'])<=set(ids) for group in representatives),
                      'overflow':bool(tokens.get('interpretation_overflow')),
                      'scope':'retrieved interpretations only; not a catalog completeness guarantee'}
        selected=[{**metadata(self.tables[i],3,allowed_ids),'score':score_map.get(i,0),'selection_reason':'validated_fk_expansion' if i in expanded else 'semantic_cover' if flags['coverage'] else 'rank_or_diversity','diversity':reasons.get(i,{}).get('diversity',0)} for i in ids]
        result={'interpretation_preservation':preservation,'original_query':request.query,'rewritten_query':q,'extracted_intent':intent.model_dump(),'detected_domains':sorted(amb['domain_scores']),'domain_scores':amb['domain_scores'],'ambiguity_score':amb['score'],'ambiguity_status':amb['status'],'normalized_entropy':amb['normalized_entropy'],'selected_tables':selected,'selected_k':len(ids),'candidate_groups':interpretations,'alternative_interpretations':interpretations,'clarification_question':question,'clarification_options':options,'token_count':tokens,'llm_context':prompt,'stage_metrics':stages,'fallback_history':fallback,'missing_semantic_elements':missing,'cutoff':{k:v for k,v in (cutoff or {}).items() if k not in ['selected_candidates','rejected_candidates']},'dynamic_lambda':lam,'total_latency_ms':(time.perf_counter()-start)*1000,'cache_hit':False,'backend':s.embedding_backend,'reranker_backend':s.reranker_backend,'llm_calls':self.provider.calls,'action':'clarify' if question else 'abstain' if amb['status']=='UNANSWERABLE' or not ids else 'retrieve','rejected_candidates':[{'table_id':self.tables[i].table_id,'score':score_map.get(i,0),'reason':'token_budget' if i in pre_budget else 'selection_cutoff'} for i in pool if i not in ids]}
        if s.cache_enabled and s.retrieval_backend=='local':
            with self.lock:
                self.cache[key]=copy.deepcopy(result)
                while len(self.cache)>256:self.cache.popitem(last=False)
        return result

    def close(self):
        self.retriever.executor.shutdown(wait=True)
        self.retriever.backend.close()
