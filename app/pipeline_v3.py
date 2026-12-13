"""V3 orchestration reuses local retrieval, reranking, MMR and FK contracts."""
import time
import numpy as np
from app.conversation import resolve,ConversationState
from app.context import rewrite
from app.interpretations import InterpretationIndex,retrieve_groups,allocate
from app.retrieval import ranks,rrf,scale
from app.selection import mmr,adaptive,dynamic_lambda,metadata
from app.contracts import choose_set,serialize_context,requirements


def hypothetical_schema(intent):
    fields=['거래 식별자','거래 일자','업무 도메인']
    if intent.metric=='amount':fields.append('이체 금액')
    if intent.metric=='rate' or intent.filters.get('status'):fields.append('거래 상태')
    for entity in intent.entity:
        fields += {'연령대':['고객 식별자','연령대'],'고객 등급':['고객 식별자','고객 등급'],
                   '은행':['은행 식별자','은행명'],'계좌':['계좌 식별자']}.get(entity,[entity])
    return list(dict.fromkeys(fields))


def group_rerank(engine,q,ids,base,intent,groups,mode):
    s=engine.settings;ids=list(ids)[:s.reranker_count]
    global_ids,global_scores=engine.retriever.rerank(q,ids,base,intent)
    score_map=dict(zip(global_ids,map(float,global_scores)));rankings={}
    for g in groups:
        members=[i for i in global_ids if i in g['ids']]
        rankings[g['interpretation_id']]=members
    if mode in ['group','fusion']:
        # Rerank each group with a local relevance scale. Count repeated model work.
        for g in groups:
            members=[i for i in ids if i in g['ids']]
            rankings[g['interpretation_id']]=engine.retriever.rerank(q,members,base,intent)[0]
        fused=rrf(list(rankings.values())+([global_ids] if mode=='fusion' else []),len(base),s.rrf_k)
        score_map={i:float(fused[i]) for i in ids};global_ids=sorted(ids,key=lambda i:-score_map[i])
    required=[]
    if mode in ['reserve','threshold','group','fusion']:
        eligible=groups
        if mode=='threshold':
            eligible=[g for g in groups if rankings[g['interpretation_id']] and score_map[rankings[g['interpretation_id']][0]]>=s.adaptive_threshold]
        required,_=allocate(eligible,rankings,s.reranker_output,s.group_min,s.group_min)
    ordered=list(dict.fromkeys(required+global_ids))[:s.reranker_output]
    return ordered,score_map,len(ids)+sum(len(r) for r in rankings.values())*(mode in ['group','fusion'])


def select_order(engine,ids,scores,intent,ambiguity,order,k):
    s=engine.settings
    lam=s.mmr_lambda if s.lambda_mode=='fixed' else (.9 if ambiguity<.4 else .6 if ambiguity<.7 else .3) if s.lambda_mode=='piecewise' else float(dynamic_lambda(ambiguity,s.lambda_min,s.lambda_max))
    values=[scores[i] for i in ids]
    if order=='fixed':return ids[:k],lam,{}
    if order=='adaptive_mmr':
        trimmed=adaptive(ids,values,s.adaptive_method,s.adaptive_threshold,s.min_k,s.max_k)['selected_candidates']
        chosen,reason=mmr(trimmed,[scores[i] for i in trimmed],len(trimmed),lam,engine.tables,engine.retriever.embeddings,s.diversity)
    else:
        chosen,reason=mmr(ids,values,min(len(ids),s.max_k),lam,engine.tables,engine.retriever.embeddings,s.diversity)
        if order=='mmr_adaptive':chosen=adaptive(chosen,[scores[i] for i in chosen],s.adaptive_method,s.adaptive_threshold,s.min_k,s.max_k,preserve_order=True)['selected_candidates']
        elif order=='dynamic_stop':
            kept=[];domains=set();seen=set()
            rel=dict(zip(ids,scale(values)))
            for i in chosen:
                table=engine.tables[i];gain=len(set(table.business_domains)-domains)
                semantic=len({c.semantic_type for c in table.columns}-seen)
                utility=rel[i]+.5*gain+.05*semantic-.4*(not gain)-.001*len(str(table.columns))
                if len(kept)>=s.min_k and utility<=0 and set(intent.business_domains)<=domains:break
                kept.append(i);domains.update(table.business_domains);seen.update(c.semantic_type for c in table.columns)
            chosen=kept
    return chosen,lam,reason


def search(engine,request,access,conversation=None):
    started=time.perf_counter();s=engine.settings;trace=[];attempts=[]
    deadline=started+s.search_deadline_ms/1000
    baseline=request.retrieval_strategy=='structured_baseline'
    flags={'structured_context':True,'interpretation_index':not baseline,'per_group':not baseline,
           'routing':not baseline,'group_rerank':not baseline,'hypothetical_schema':not baseline,
           'ambiguity':True,'selection':not baseline,'graph':True,'contract':True,'fallback':not baseline,
           'preservation':not baseline,'column_selection':s.column_selection}
    for key,value in request.feature_flags.items():
        normalized=key.removeprefix('v3_')
        if normalized not in flags:raise ValueError('Unknown v3 feature flag: '+key)
        flags[normalized]=value
    state=conversation or resolve(request.query,request.conversation_history if flags['structured_context'] else [],s.context_window)
    intent=state.intent();q=rewrite(request.query,intent)
    if flags['hypothetical_schema']:q+=' '+' '.join(hypothetical_schema(intent))
    allowed=engine.allowed(access);allowed_set=set(allowed);allowed_ids={engine.tables[i].table_id for i in allowed}
    def stage(name,ids,start=None):
        trace.append({'stage':name,'count':len(ids),'table_ids':[engine.tables[i].table_id for i in ids],
                      'latency_ms':(time.perf_counter()-(start or started))*1000})
    stage('eligible_catalog',allowed,started)
    with engine.lock:
        if not hasattr(engine,'interpretation_index'):engine.interpretation_index=InterpretationIndex(engine.retriever)
    index=engine.interpretation_index
    mode=s.initial_retrieval if flags['per_group'] and flags['interpretation_index'] else 'global'
    routing=s.v3_routing if flags['routing'] else 'flat'
    tick=time.perf_counter()
    if time.perf_counter()>=deadline:
        ids=[];base=np.zeros(len(engine.tables));groups=[]
        cost={'routed_ids':[],'scored_table_count':0,'visited_group_count':0,'eligible_catalog':len(allowed),'unmet_groups':[]}
    else:
        ids,base,groups,cost=retrieve_groups(engine.retriever,index,q,intent,allowed,mode,s.reranker_count,s.group_min,max(s.group_max,1),routing,s.group_count)
    stage('hierarchical_routing',cost.pop('routed_ids'),tick);stage('candidate_fusion',ids,tick)
    discovered=index.discover(intent,allowed) if flags['interpretation_index'] else groups
    missing_groups=[g for g in discovered if not set(g['ids'])&set(ids)]
    # A real second retrieval, scoped to missing interpretations; no gold lookup.
    for attempt in range(1,s.max_retrieval_attempts):
        if not flags['fallback'] or not missing_groups:break
        if time.perf_counter()>=deadline:break
        tick=time.perf_counter();recovered=[];embedding_calls=0
        for group in missing_groups:
            if time.perf_counter()>=deadline:break
            embedding_calls+=int(engine.retriever.model is not None)
            evidence=engine.retriever.retrieve_subset(q+' '+' '.join(group['business_domains']),'hybrid',group['ids'])
            cost['scored_table_count']+=len(group['ids'])
            recovered += [int(i) for i in ranks(evidence,group['ids'],s.group_min) if evidence[i]>0]
            base=np.maximum(base,evidence)
        # Reserve recovered candidates before trimming to the unchanged reranker input cap.
        ids=list(dict.fromkeys(recovered+ids))[:s.reranker_count]
        groups=[g for g in discovered if set(g['ids'])&set(ids)]
        attempts.append({'attempt':attempt,'strategy':'search_missing_interpretation','recovered_count':len(recovered),
                         'embedding_calls':embedding_calls,'latency_ms':(time.perf_counter()-tick)*1000})
        missing_groups=[g for g in discovered if not set(g['ids'])&set(ids)]
        stage('fallback',ids,tick)
    tick=time.perf_counter()
    ids,scores,rerank_count=group_rerank(engine,q,ids,base,intent,groups,s.group_reranking if flags['group_rerank'] else 'global')
    stage('rerank',ids,tick)
    represented=[g for g in groups if set(g['ids'])&set(ids)]
    # Distinct semantic contracts, not physical table counts, determine ambiguity.
    dimensions={'domain':len({tuple(g['business_domains']) for g in represented}),
                'data_type':len({g['semantics'] for g in represented}),
                'scope':len({str(g['coverage_scope'].get('unit')) for g in represented})}
    ambiguous=(not intent.business_domains and dimensions['domain']>1 or dimensions['data_type']>1 or not intent.filters.get('unit') and dimensions['scope']>1)
    if not allowed:status='AUTHORIZED_DATA_UNAVAILABLE'
    elif intent.business_concept=='unknown':status='UNANSWERABLE'
    elif not ids or not represented:status='INSUFFICIENT_EVIDENCE'
    elif ambiguous and flags['ambiguity']:status='AMBIGUOUS'
    elif intent.all_domains or len(intent.business_domains)>1:status='MULTI_DOMAIN'
    else:status='CLEAR'
    tick=time.perf_counter();chosen,lam,reasons=select_order(engine,ids,scores,intent,float(ambiguous),s.selection_order if flags['selection'] else 'fixed',request.top_k)
    stage('adaptive_selection',chosen,tick)
    tick=time.perf_counter();sets=[];missing=[]
    if status=='AMBIGUOUS':
        for group in represented:
            group_intent=intent.model_copy(deep=True)
            group_intent.business_domains=group['business_domains'];group_intent.all_domains=group['scope_kind']=='all'
            group_intent.filters={**intent.filters,'unit':group['coverage_scope'].get('unit')}
            if group['semantics']=='requests':group_intent.filters['data_type']='거래 요청 로그'
            subset,unmet=choose_set([i for i in ids if i in group['ids']],scores,group_intent,engine.tables,engine.joins.subgraph(allowed),allowed,s.max_k)
            if subset:sets.append({'interpretation_id':group['interpretation_id'],'ids':subset,'complete':not unmet})
        if flags['preservation']:chosen=list(dict.fromkeys(i for group in sets for i in group['ids']))
    elif status in ['CLEAR','MULTI_DOMAIN'] and flags['contract'] and not baseline:
        branches=[intent]
        if len(intent.business_domains)>1 and not intent.all_domains:
            branches=[intent.model_copy(update={'business_domains':[d]}) for d in intent.business_domains]
        selection_pool=list(chosen)
        chosen=[]
        for branch in branches:
            subset,unmet=choose_set(selection_pool,scores,branch,engine.tables,engine.joins.subgraph(allowed) if flags['graph'] else engine.joins.edge_subgraph([]),allowed,s.max_k)
            chosen.extend(i for i in subset if i not in chosen);missing.extend(unmet)
            if subset:sets.append({'interpretation_id':','.join(branch.business_domains),'ids':subset,'complete':not unmet})
    if status not in ['CLEAR','MULTI_DOMAIN','AMBIGUOUS']:chosen=[]
    stage('semantic_coverage',chosen,tick)
    too_many=len(chosen)>s.max_k and not baseline
    if too_many:chosen=[];missing.append('candidate_budget')
    if time.perf_counter()>=deadline:
        status='TIMEOUT';chosen=[]
    tick=time.perf_counter()
    chosen,prompt,tokens,sufficient=serialize_context(request.query,request.conversation_history,chosen,engine.tables,intent,engine.counter,request.token_budget,s.generation_reserve,flags['column_selection'],status=='AMBIGUOUS')
    if tokens['overflow'] or too_many:status='CONTEXT_BUDGET_EXCEEDED';sufficient=False
    if missing and status in ['CLEAR','MULTI_DOMAIN']:status='INSUFFICIENT_EVIDENCE';sufficient=False
    stage('final_context',chosen,tick)
    question=None;options=[];slot=None
    if status=='AMBIGUOUS':
        slot='business_domain' if dimensions['domain']>1 and not intent.business_domains else 'aggregation' if dimensions['data_type']>1 else 'unit'
        options=sorted({('전체 이체' if g['scope_kind']=='all' else ', '.join(g['business_domains'])) if slot=='business_domain' else g['semantics'] if slot=='aggregation' else str(g['coverage_scope'].get('unit')) for g in represented})
        question={'business_domain':'어떤 업무 범위의 이체인가요?','aggregation':'거래 건수와 요청 내역 중 어느 기준인가요?','unit':'어떤 사업부 범위인가요?'}[slot]
    response_status='NEEDS_CLARIFICATION' if question else 'READY_FOR_SQL' if sufficient and chosen else 'BUDGET_EXCEEDED' if status=='CONTEXT_BUDGET_EXCEEDED' else status if status in ['TIMEOUT','UNANSWERABLE','INSUFFICIENT_EVIDENCE'] else 'DISCOVERY'
    public_groups=[{k:v for k,v in g.items() if k!='ids'} for g in represented]
    sets=[g for g in sets if set(g['ids'])<=set(chosen)]
    selected_sets=[{**{k:v for k,v in g.items() if k!='ids'},'table_ids':[engine.tables[i].table_id for i in g['ids']]} for g in sets]
    return {'original_query':request.query,'rewritten_query':q,'extracted_intent':intent.model_dump(),
            'structured_intent':state.model_dump(),'intent_delta':state.delta,'inherited_slots':intent.inherited_context,'overridden_slots':intent.overridden_context,
            'selected_tables':[{**metadata(engine.tables[i],3,allowed_ids),'score':scores.get(i,0),'selection_reason':'complete_semantic_set'} for i in chosen],
            'selected_k':len(chosen),'selected_table_sets':selected_sets,'interpretation_candidates':public_groups,
            'selected_interpretations':[g['interpretation_id'] for g in sets],
            'schema_sufficiency':{'sufficient':sufficient,'context_kind':'clarification' if question else 'execution','missing_requirements':missing},
            'response_status':response_status,'ambiguity_status':status,'ambiguity_score':float(ambiguous),
            'ambiguity_dimensions':dimensions,'detected_domains':sorted({d for g in represented for d in g['business_domains']}),
            'domain_scores':{},'normalized_entropy':0.,'dynamic_lambda':lam,'cutoff':{'method':s.selection_order},
            'clarification_question':question,'clarification_options':options,'clarification_slot':slot,
            'candidate_groups':public_groups,'alternative_interpretations':selected_sets,
            'token_count':tokens,'token_budget_status':tokens,'llm_context':prompt,'missing_semantic_elements':missing,
            'stage_metrics':trace,'retrieval_trace':trace if request.debug else [],'fallback_history':attempts,
            'fallback_status':{'attempts':len(attempts),'unrecovered_groups':len(missing_groups)},
            'request_cost':{**cost,'reranker_input_count':rerank_count,'llm_calls':0,'embedding_calls':int(engine.retriever.model is not None and cost['scored_table_count']>0)+sum(a['embedding_calls'] for a in attempts)},
            'llm_calls':0,'total_latency_ms':(time.perf_counter()-started)*1000,'cache_hit':False,
            'backend':s.embedding_backend,'reranker_backend':s.reranker_backend,
            'rejected_candidates':[{'table_id':engine.tables[i].table_id,'score':scores.get(i,0),'reason':'selection'} for i in ids if i not in chosen] if request.debug else [],
            'action':'clarify' if question else 'retrieve' if chosen and sufficient else 'abstain'}
