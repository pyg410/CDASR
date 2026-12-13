"""Set-aware metrics. Ambiguous/unanswerable cases do not get arbitrary gold tables."""
import itertools
import math
import numpy as np
from app.selection import table_concepts, jaccard

def evaluate(example,result,lookup):
    predicted=[t['table_id'] for t in result['selected_tables']];p=set(predicted)
    alternatives=[set(s) for s in example.acceptable_table_sets]
    required=set(example.required_tables)
    gold=set().union(*alternatives) if alternatives else required
    # Alternatives: best compatible answer set, not union of mutually exclusive answers.
    best=max(alternatives,key=lambda g:(len(g&p)/max(1,len(g)),len(g&p)),default=required)
    eligible=example.is_answerable and not example.is_ambiguous
    recall=len(p&best)/len(best) if best else float('nan')
    precision=len(p&gold)/len(p) if p and gold else 0. if gold else float('nan')
    complete=any(g<=p for g in alternatives) if alternatives else bool(required) and required<=p
    hits=[1 if x in gold else 0 for x in predicted]
    dcg=sum(v/math.log2(i+2) for i,v in enumerate(hits));idcg=sum(1/math.log2(i+2) for i in range(min(len(gold),len(p))))
    interpretations=example.acceptable_interpretations
    ic=sum(any(set(g)<=p for g in x['table_sets']) for x in interpretations)/len(interpretations) if interpretations else float('nan')
    domains=set().union(*(set(lookup[t].business_domains) for t in predicted)) if predicted else set(); expected=set(example.expected_domains)
    need=set(example.expected_business_concepts)
    if example.question_type=='multi_table':
        for tid in required:
            if lookup[tid].data_type in ['고객 마스터','계좌 마스터','상태 코드']:need|={c.semantic_type for c in lookup[tid].columns}
    covered=set().union(*(table_concepts(lookup[t]) for t in predicted)) if predicted else set()
    pairs=list(itertools.combinations(predicted,2)); ild=np.mean([1-jaccard(lookup[a].business_domains,lookup[b].business_domains) for a,b in pairs]) if pairs else 0.
    families=[lookup[t].table_family for t in predicted]
    pred_amb=result['ambiguity_status']=='AMBIGUOUS';expected_action=example.expected_action
    metrics={'recall':recall if eligible else float('nan'),'precision':precision if eligible else float('nan'),
        'f1':2*recall*precision/(recall+precision) if eligible and recall+precision>0 else 0. if eligible else float('nan'),
        'mrr':next((1/(i+1) for i,h in enumerate(hits) if h),0.) if eligible else float('nan'),
        'ndcg':dcg/idcg if eligible and idcg else 0. if eligible else float('nan'),
        'hit_rate':float(bool(p&gold)) if eligible else float('nan'),
        'all_table_recall':float(required<=p) if required and eligible else float('nan'),
        'valid_set_success':float(complete) if eligible else float('nan'),
        'exact_set_match':float(any(g==p for g in alternatives)) if eligible else float('nan'),
        'interpretation_coverage':ic,'domain_recall':len(domains&expected)/len(expected) if expected else float('nan'),
        'domain_coverage':len(domains&expected),'irrelevant_domain_ratio':len(domains-expected)/len(domains) if domains else 0.,
        'semantic_coverage':len(covered&need)/len(need) if need else float('nan'),
        'intra_list_diversity':float(ild),'redundant_candidate_ratio':1-len(set(families))/len(families) if families else 0.,
        'context_resolution_accuracy':float(set(result['extracted_intent']['business_domains'])==expected) if example.conversation_history else float('nan'),
        'multi_turn_accuracy':float(complete) if example.conversation_history else float('nan'),
        'ambiguity_tp':int(pred_amb and example.is_ambiguous),'ambiguity_fp':int(pred_amb and not example.is_ambiguous),'ambiguity_fn':int(not pred_amb and example.is_ambiguous),
        'clarification_accuracy':float(result['action']==expected_action),
        'false_clarification':float(pred_amb) if not example.is_ambiguous else float('nan'),
        'missed_clarification':float(not pred_amb) if example.is_ambiguous else float('nan'),
        'unanswerable_accuracy':float(result['ambiguity_status']=='UNANSWERABLE') if not example.is_answerable else float('nan'),
        'candidate_count':len(p),'tokens':result['token_count']['total'],'metadata_tokens':result['token_count']['metadata'],
        'latency_ms':result['total_latency_ms'],'catalog_reduction':1-len(p)/len(lookup)}
    stages=[]
    for stage in result['stage_metrics']:
        sp=set(stage['table_ids']);stages.append({'stage':stage['stage'],'count':stage['count'],'recall':len(sp&best)/len(best) if best else None,'valid_set':any(g<=sp for g in alternatives) if alternatives else None,'latency_ms':stage['latency_ms']})
    return metrics,{'missing':sorted(best-p),'unexpected':sorted(p-gold),'stages':stages}

def bootstrap(values,seed=42,repeats=1000,groups=None):
    values=np.asarray(values,dtype=float);mask=np.isfinite(values);values=values[mask]
    if len(values)==0:return [None,None]
    rng=np.random.default_rng(seed)
    if groups is None:samples=values[rng.integers(0,len(values),(repeats,len(values)))].mean(axis=1)
    else:
        groups=np.asarray(groups)[mask];keys=np.unique(groups);blocks=[values[groups==key] for key in keys]
        samples=[np.concatenate([blocks[i] for i in rng.integers(0,len(blocks),len(blocks))]).mean() for _ in range(repeats)]
    return [float(x) for x in np.percentile(samples,[2.5,97.5])]

def pareto(rows):
    return [r for r in rows if not any(o['recall']>=r['recall'] and o['candidate_count']<=r['candidate_count'] and (o['recall']>r['recall'] or o['candidate_count']<r['candidate_count']) for o in rows)]
