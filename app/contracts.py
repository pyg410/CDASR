"""Runtime schema requirements and atomic execution contexts (not SQL generation)."""
import itertools
import json
import networkx as nx
from app.selection import compatible_fact,SYSTEM
from app.context import concepts


def requirements(intent):
    columns=concepts(intent)-{intent.business_concept}
    if intent.filters.get('status') or intent.metric=='rate':columns.add('거래 상태')
    if intent.excluded_domains:columns.add('업무 도메인')
    return {'columns':sorted(columns),'dimensions':intent.entity,'metric':intent.metric,
            'aggregation':intent.aggregation,'domains':intent.business_domains,
            'excluded_domains':intent.excluded_domains,'time_range':intent.time_range,
            'granularity':intent.granularity,'deduplication_required':intent.metric=='count'}


def fact_compatible(t,intent):
    requested=intent.filters.get('data_type')
    if requested=='거래 요청 로그':
        good=t.data_type==requested and t.lifecycle_status=='active' and not t.coverage_scope.get('partial')
        good=good and (not intent.business_domains or set(t.business_domains)<=set(intent.business_domains))
        good=good and (not intent.filters.get('unit') or t.coverage_scope.get('unit')==intent.filters['unit'])
    else:good=compatible_fact(t,intent)
    if not good:return False
    rule=t.aggregation_rules.get(intent.metric)
    if not rule:return False
    if intent.metric=='count' and t.data_granularity=='거래 건별' and not t.deduplication_key:return False
    if intent.excluded_domains and not any(c.semantic_type=='업무 도메인' for c in t.columns):return False
    period=t.coverage_scope.get('period','')
    if intent.time_range and intent.time_range[:4].isdigit() and '/' in period:
        start,end=period.split('/',1)
        if not start[:4]<=intent.time_range[:4]<=end[:4]:return False
    return True


def complete_set(seed,intent,tables,joins,allowed,max_nodes=20):
    allowed=set(allowed);graph=joins.subgraph(allowed);selected=[seed]
    if seed not in allowed or not fact_compatible(tables[seed],intent):return [],['fact_contract']
    required=set(requirements(intent)['columns'])
    have={c.semantic_type for c in tables[seed].columns}
    # SUM of a declared count measure does not require transaction IDs in aggregate rows.
    if tables[seed].aggregation_rules.get('count')=='SUM(txn_count)':
        required.discard('거래 식별자');required.add('거래 건수')
    for missing in sorted(required-have):
        paths=nx.single_source_shortest_path(graph,seed,cutoff=4) if seed in graph else {seed:[seed]}
        candidates=[path for node,path in paths.items() if any(c.semantic_type==missing for c in tables[node].columns)]
        if not candidates:continue
        path=min(candidates,key=lambda p:(len(p),p))
        additions=[i for i in path if i not in selected]
        if len(selected)+len(additions)>max_nodes:continue
        selected.extend(additions)
        have.update(c.semantic_type for i in additions for c in tables[i].columns)
    return selected,sorted(required-have)


def choose_set(ids,scores,intent,tables,joins,allowed,max_nodes=20,method='greedy'):
    candidates=[]
    for i in ids:
        chosen,missing=complete_set(i,intent,tables,joins,allowed,max_nodes)
        if chosen and not missing:candidates.append(chosen)
    if not candidates:return [],['no_complete_fact_and_join_set']
    # Each candidate is a complete connected set; never merge incompatible facts
    # merely because their columns cover a union of requirements.
    if method=='weighted':key=lambda group:(sum(len(tables[i].columns) for i in group),-sum(scores.get(i,0) for i in group))
    else:key=lambda group:(len(group),-scores.get(group[0],0))
    return min(candidates,key=key),[]


def execution_descriptor(t,selected_ids,intent,column_selection=True):
    required=set(requirements(intent)['columns']);keys=set(t.primary_keys+t.deduplication_key)
    joins=[fk for fk in t.foreign_keys if fk['table'] in selected_ids]
    for fk in joins:keys.update(fk.get('columns',[fk.get('column')]))
    # Preserve metric expression operands and referenced keys conservatively.
    selected=[c for c in t.columns if not column_selection or c.semantic_type in required or c.physical_column_name in keys
              or c.is_primary_key or c.is_foreign_key or c.semantic_type in ['거래 건수','업무 도메인']]
    return {'table_id':t.table_id,'physical_name':t.physical_table_name,
            'columns':[{'id':c.physical_column_name,'type':c.data_type,'semantic':c.semantic_type} for c in selected],
            'joins':joins,'grain':t.data_granularity,'coverage':t.coverage_scope,
            'aggregation':t.aggregation_rules,'deduplication':t.deduplication_key}


def serialize_context(query,history,ids,tables,intent,counter,budget,reserve=0,column_selection=True,discovery=False):
    allowed_ids={tables[i].table_id for i in ids}
    descriptors=[{'table_id':tables[i].table_id,'domains':tables[i].business_domains,'type':tables[i].data_type,
                  'scope':tables[i].coverage_scope} if discovery else execution_descriptor(tables[i],allowed_ids,intent,column_selection) for i in ids]
    content=json.dumps({'query':query,'schema':descriptors},ensure_ascii=False,separators=(',',':'))
    messages=[{'role':'system','content':SYSTEM}]+[t.model_dump() for t in history]+[{'role':'user','content':content}]
    def cost(messages):
        tokenizer=counter.tokenizer
        if tokenizer and getattr(tokenizer,'chat_template',None):
            return len(tokenizer.apply_chat_template(messages,tokenize=True,add_generation_prompt=True)), 'actual_chat_template'
        serialized=json.dumps(messages,ensure_ascii=False,separators=(',',':'))
        return counter.count(serialized), 'tokenizer_serialized_json_no_chat_template' if tokenizer else counter.mode
    total,mode=cost(messages)
    if total+reserve>budget:
        return [],'',{'total':0,'metadata':0,'reserved_generation':reserve,'required_input':total,'overflow':True,'mode':mode},False
    # Reparse the actual context for sufficiency, not the separately returned tables.
    actual=json.loads(messages[-1]['content'])['schema']
    have={c['semantic'] for d in actual for c in d.get('columns',[])}
    need=set(requirements(intent)['columns'])
    if any(d.get('aggregation',{}).get('count')=='SUM(txn_count)' for d in actual):need.discard('거래 식별자');need.add('거래 건수')
    sufficient=bool(actual) and not discovery and need<=have and all(d.get('aggregation') for d in actual if d.get('grain')=='거래 건별')
    bare=[*messages[:-1],{'role':'user','content':json.dumps({'query':query,'schema':[]},ensure_ascii=False,separators=(',',':'))}]
    metadata_cost=total-cost(bare)[0]
    return ids,json.dumps(messages,ensure_ascii=False,separators=(',',':')),{'total':total,'metadata':metadata_cost,'reserved_generation':reserve,'overflow':False,'mode':mode},sufficient


def exact_small_pool(ids,intent,tables,joins,allowed,limit=12,max_k=6):
    """Bounded exact search over a declared pool, not a catalog-wide optimum."""
    permitted=set(allowed);pool=list(dict.fromkeys(i for i in ids if i in permitted))
    if len(pool)>limit:raise ValueError('Exact search pool exceeds explicit limit')
    required=set(requirements(intent)['columns'])
    for size in range(1,min(max_k,len(pool))+1):
        feasible=[]
        for subset in itertools.combinations(pool,size):
            if not any(fact_compatible(tables[i],intent) for i in subset):continue
            if size>1 and (any(i not in joins for i in subset) or not nx.is_connected(joins.subgraph(subset))):continue
            have={c.semantic_type for i in subset for c in tables[i].columns}
            if not required<=have:continue
            feasible.append(subset)
        if feasible:return list(min(feasible,key=lambda ids:sum(len(tables[i].columns) for i in ids)))
    return []
