"""Gold evaluation only; never imported by retrieval or selection."""
import json
import math
import numpy as np
from benchmark.metrics import evaluate


def evaluate_v3(q,result,lookup):
    metrics,details=evaluate(q,result,lookup)
    predicted={t['table_id'] for t in result['selected_tables']}
    alternatives=[set(x) for x in q.acceptable_table_sets] or [set(q.required_tables)]
    gold=max(alternatives,key=lambda g:(len(g&predicted)/max(1,len(g)),len(g&predicted)),default=set())
    eligible=q.is_answerable and not q.is_ambiguous
    metrics['coherent_precision']=len(gold&predicted)/max(1,len(predicted)) if eligible else None
    metrics['coherent_recall']=len(gold&predicted)/max(1,len(gold)) if eligible else None
    interpretations=q.acceptable_interpretations
    hits=[any(set(a)<=predicted for a in g['table_sets']) for g in interpretations]
    metrics['all_interpretation_success']=float(all(hits)) if hits else None
    returned_sets=result.get('selected_table_sets',[])
    metrics['interpretation_precision']=sum(any(set(p['table_ids'])>=set(a) for g in interpretations for a in g['table_sets']) for p in returned_sets)/len(returned_sets) if returned_sets and interpretations else None
    metrics['false_abstention']=float(result['action']=='abstain') if q.is_answerable and not q.is_ambiguous else None
    metrics['unsupported_answer']=float(result['action']=='retrieve') if not q.is_answerable else None
    actual=[]
    try:
        messages=json.loads(result['llm_context'])
        actual=json.loads(messages[-1]['content'])['schema']
    except (ValueError,TypeError,KeyError,IndexError):
        # Legacy contexts serialize one metadata object per line. Evaluate their
        # actual columns/contracts too; absence of the new wrapper is not failure.
        for line in result['llm_context'].splitlines():
            try:
                descriptor=json.loads(line)
                if isinstance(descriptor,dict) and 'table_id' in descriptor:
                    actual.append({**descriptor,'grain':descriptor.get('granularity'),
                                   'deduplication':descriptor.get('deduplication_key',[])})
            except ValueError:continue
    actual_by={x['table_id']:x for x in actual}
    # Gold required column contracts are independently derived from the evaluation
    # question's expected columns when provided, else report legacy eligibility only.
    gold_columns=getattr(q,'required_columns',{})
    needed={(t,c) for t,columns in gold_columns.items() for c in columns}
    present={(t,c['id']) for t,d in actual_by.items() for c in d.get('columns',[])}
    metrics['serialized_column_recall']=len(needed&present)/len(needed) if needed else None
    gold_joins=getattr(q,'required_joins',[])
    join_hits=[]
    for edge in gold_joins:
        source,target=edge['source'],edge['target']
        join_hits.append(source in actual_by and target in actual_by and any(f['table']==target for f in actual_by[source].get('joins',[])))
    metrics['serialized_join_recall']=float(np.mean(join_hits)) if join_hits else None
    metrics['schema_sufficiency']=float(gold<=set(actual_by) and (not needed or needed<=present) and all(join_hits) and
                                          all(actual_by[t].get('aggregation') and actual_by[t].get('deduplication') for t in gold if t in actual_by and lookup[t].data_granularity=='거래 건별')) if eligible else None
    for key in ['scored_table_count','reranker_input_count','llm_calls','embedding_calls']:
        metrics[key]=result.get('request_cost',{}).get(key)
    metrics['fallback_count']=len(result.get('fallback_history',[]))
    metrics['budget_overflow']=float(result['token_count'].get('overflow',False))
    stages=[]
    for stage in result['stage_metrics']:
        ids=set(stage['table_ids'])
        coverage=sum(any(set(a)<=ids for a in g['table_sets']) for g in interpretations)/len(interpretations) if interpretations else None
        stages.append({**stage,'interpretation_coverage':coverage,'gold_recall':len(ids&gold)/len(gold) if gold and eligible else None})
    return metrics,{**details,'stage_interpretations':stages,'response_status':result.get('response_status'),'schema_sufficiency_detail':result.get('schema_sufficiency')}
