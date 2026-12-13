"""Metadata-derived interpretation postings and a multi-parent six-level DAG.

No evaluation types or gold labels are imported. Access views contain only
permitted members; all-data centroids are never used in a restricted view.
"""
import hashlib
import json
from collections import defaultdict
import numpy as np
from scipy import sparse
from app.retrieval import ranks,rrf

FACT_TYPES={'거래 원장','상세 원장','통합 테이블','일별 집계','월별 집계','거래 요청 로그'}

class InterpretationIndex:
    def __init__(self,retriever):
        self.retriever=retriever;self.tables=retriever.tables
        self.members=defaultdict(list);self.descriptors={};self.paths=defaultdict(set)
        self.children=defaultdict(set);self.views={}
        self.metadata_version=hashlib.sha256(json.dumps([t.model_dump() for t in self.tables],sort_keys=True,ensure_ascii=False).encode()).hexdigest()
        for i,t in enumerate(self.tables):
            for concept in t.business_concepts:
                for domain in t.business_domains or ['unspecified']:
                    path=(concept,domain,t.data_type,t.data_granularity,t.table_family,t.table_id)
                    for depth in range(1,7):
                        self.paths[path[:depth]].add(i);self.children[path[:depth-1]].add(path[:depth])
            if t.data_type not in FACT_TYPES or t.lifecycle_status!='active':continue
            if not t.business_domains or t.coverage_scope.get('partial'):continue
            scope=t.coverage_scope
            # Equivalent physical forms share an interpretation only with a declared contract.
            semantics='requests' if t.data_type=='거래 요청 로그' else 'transactions'
            for concept in t.business_concepts:
                if concept not in ['이체'] and concept in ['거래 일자','이체 금액','거래 상태']:continue
                identity=(concept,tuple(sorted(t.business_domains)),scope.get('unit'),scope.get('overlap_group'),semantics)
                key=hashlib.sha256(repr(identity).encode()).hexdigest()[:16]
                self.members[key].append(i)
                self.descriptors[key]={'interpretation_id':key,'business_concept':concept,
                                      'business_domains':list(identity[1]),'scope_kind':'all' if len(identity[1])>1 else 'individual',
                                      'semantics':semantics,'coverage_scope':scope,'metadata_version':self.metadata_version}

    def view(self,allowed):
        key=tuple(allowed)
        if key not in self.views:
            permitted=set(allowed);groups={k:[i for i in ids if i in permitted] for k,ids in self.members.items()}
            groups={k:ids for k,ids in groups.items() if ids}
            # Precomputed once per ACL view, not once per search. Sparse TF-IDF fallback
            # or neural embeddings follow the configured retriever representation.
            vectors={k:self.retriever.embeddings[ids].mean(axis=0) for k,ids in groups.items()}
            self.views[key]=(groups,vectors)
        return self.views[key]

    def discover(self,intent,allowed):
        groups,_=self.view(allowed);result=[]
        for key,ids in groups.items():
            d={**self.descriptors[key],'coverage_scope':self.tables[ids[0]].coverage_scope}
            if d['business_concept']!=intent.business_concept:continue
            if intent.filters.get('unit') and d['coverage_scope'].get('unit')!=intent.filters['unit']:continue
            if intent.business_domains:
                domains=set(d['business_domains']);desired=set(intent.business_domains)
                if intent.all_domains:
                    if not desired<=domains:continue
                elif len(domains)!=1 or not domains<=desired:continue
            types={self.tables[i].data_type for i in ids}
            requested_type=intent.filters.get('data_type')
            if requested_type and requested_type not in types:continue
            if 'aggregation' not in intent.unresolved_slots and not requested_type and d['semantics']=='requests':continue
            candidates=[i for i in ids if intent.metric in self.tables[i].aggregation_rules]
            if not candidates:continue
            result.append({**d,'ids':candidates,'candidate_table_ids':[self.tables[i].table_id for i in candidates],
                           'candidate_count':len(candidates),'metric_types':sorted({m for i in candidates for m in self.tables[i].aggregation_rules}),
                           'supported_granularities':sorted({self.tables[i].data_granularity for i in candidates}),
                           'representative_description':self.tables[candidates[0]].description})
        return result

    def route(self,intent,allowed,mode='hard',beam_width=4,query=''):
        allowed=set(allowed);front=[()];visited=0
        for depth in range(6):
            children=[p for node in front for p in sorted(self.children[node]) if self.paths[p]&allowed]
            visited+=len(children)
            if depth==0:children=[p for p in children if p[0]==intent.business_concept]
            if depth==1 and intent.business_domains and not intent.all_domains:children=[p for p in children if p[1] in intent.business_domains]
            if depth==2:
                wanted=intent.filters.get('data_type')
                if wanted:children=[p for p in children if p[2]==wanted]
                elif 'aggregation' not in intent.unresolved_slots:children=[p for p in children if p[2] in FACT_TYPES-{'거래 요청 로그'}]
            if depth==3 and intent.entity:children=[p for p in children if p[3]=='거래 건별']
            if mode=='beam' and len(children)>beam_width and depth>=4:
                # Metadata-path relevance; no full table scoring before hard routing.
                words=set(query.split());children=sorted(children,key=lambda p:(-sum(w in ' '.join(p) for w in words),p))[:beam_width]
            front=children
            if not front:break
        routed=set().union(*(self.paths[p] for p in front))&allowed if front else set()
        return sorted(routed),visited


def allocate(groups,rankings,total,minimum=1,maximum=10,weights=None):
    """Round-robin minimum reservations with a hard total and group maximum.

    Shared candidates count once toward the total and toward every membership.
    Returns explicit unmet groups rather than silently claiming full coverage.
    """
    selected=[];chosen=set();weights=weights or {}
    ordered=sorted(groups,key=lambda g:(-weights.get(g['interpretation_id'],1),g['interpretation_id']))
    for target in range(1,maximum+1):
        for g in ordered:
            key=g['interpretation_id'];members=set(g['ids'])
            if len(chosen&members)>=target:continue
            candidate=next((i for i in rankings.get(key,[]) if i not in chosen),None)
            if candidate is None or len(selected)>=total:continue
            if any(candidate in other['ids'] and len(chosen&set(other['ids']))>=maximum for other in groups):continue
            selected.append(candidate);chosen.add(candidate)
        if len(selected)>=total:break
    unmet=[g['interpretation_id'] for g in groups if len(chosen&set(g['ids']))<min(minimum,len(rankings.get(g['interpretation_id'],[])))]
    return selected,unmet


def retrieve_groups(retriever,index,q,intent,allowed,mode,total,minimum,maximum,routing='flat',beam_width=4):
    groups=index.discover(intent,allowed);visited=0;routed=list(allowed)
    if routing in ['hard','beam','soft','hybrid']:
        routed,visited=index.route(intent,allowed,'beam' if routing=='beam' else 'hard',beam_width,q)
    scored=allowed if routing in ['flat','post','soft','hybrid'] else routed
    base=retriever.retrieve_subset(q,'hybrid',scored)
    if routing in ['soft','post']:
        base=base.copy();base[routed]+=.001
    rankings={}
    scored_set=set(scored)
    for g in groups:
        ids=[i for i in g['ids'] if i in scored_set]
        ranking=[int(i) for i in ranks(base,ids,maximum) if base[i]>0]
        rankings[g['interpretation_id']]=ranking
    viable=[g for g in groups if rankings[g['interpretation_id']]]
    global_ids=[int(i) for i in ranks(base,scored,total) if base[i]>0]
    unmet=[]
    if mode=='global':ids=global_ids
    else:
        weights={g['interpretation_id']:max((base[i] for i in rankings[g['interpretation_id']]),default=0) for g in viable}
        per,unmet=allocate(viable,rankings,total,minimum,maximum,weights if mode=='adaptive' else None)
        if mode=='global_plus':
            reserved,_=allocate(viable,rankings,total,minimum,minimum)
            ids=list(dict.fromkeys(reserved+global_ids+per))[:total]
        elif mode=='group_rrf':
            fused=rrf(list(rankings.values()),len(base),retriever.settings.rrf_k)
            ids=sorted(per,key=lambda i:-fused[i])
        else:ids=per
    return ids,base,viable,{'scored_table_count':len(scored),'visited_group_count':visited,
                           'routed_ids':routed,'unmet_groups':unmet,'eligible_catalog':len(allowed)}
