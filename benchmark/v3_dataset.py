"""Frozen, explicitly authored compositional holdout; no retrieval imports.

This small protocol does NOT claim 50 independent semantic families. Lexical
variants and slot combinations are reported separately from independent groups.
"""
import hashlib
import json
import re
from pathlib import Path
from app.models import Evaluation,Turn,TRANSFER
from app.data import save_jsonl

class V3Evaluation(Evaluation):
    required_columns: dict[str,list[str]] = {}
    required_joins: list[dict] = []
    source_family: str = ''
    conversation_pattern: str = ''
    paraphrase_family: str = ''

# Authored before v3 holdout execution. Each row defines a user operation,
# expected semantic contract and conversation pattern independently of parser.
CASES=[
 ('single','{unit} {domain} 이체 건수',[], 'count',None,None),
 ('variation','{unit} {domain} 송금 금액 합계',[],'amount',None,None),
 ('hard_negative','{unit} {domain} 요청 횟수 말고 실제 이체 건수',[],'count',None,None),
 ('multi_table','{unit} {domain} 고객 등급별 이체 금액',[],'amount','customer',None),
 ('multi_table','{unit} {domain} 은행별 이체 건수',[],'count','bank',None),
 ('multi_table','{unit} {domain} 연령대별 이체 금액',[],'amount','customer',None),
 ('alternative','{unit} {domain} 일별 이체 건수',[],'count',None,None),
 ('multi_turn','이번 달 기준으로', ['{unit} 지난달 {domain} 연령대별 이체 금액'],'amount','customer',None),
 ('context_switch','{domain} 기준으로 바꿔줘',['{unit} 지난달 {other} 고객 등급별 이체 금액'],'amount','customer',None),
 ('correction','금액 말고 건수로',['{unit} {domain} 실패 이체 금액'],'count',None,'failed'),
 ('ellipsis','연령대 구분 없이',['{unit} {domain} 연령대별 이체 금액'],'amount',None,None),
 ('stale_conflict','성공 이체만', ['{unit} {domain} 실패 이체 금액'],'amount',None,'success'),
 ('old_context','이체 건수는?',['{unit} {domain} 서비스 이용량','고마워'],'count',None,None),
 ('wrong_previous','이체 건수', ['{unit} {domain} 이용량'],'count',None,None),
 ('reuse','이체 금액도',['{unit} {domain} 이체 건수'],'amount',None,None),
 ('ignore_context','이전 내용 무시. {unit} {domain} 이체 건수',['{unit} {other} 이체 금액'],'count',None,None),
 ('comparison','{unit} {domain}과 {other} 이체 건수 비교',[],'count',None,None),
 ('all_domains','{unit} 모든 업무 이체 건수',[],'count',None,None),
 ('ambiguous_domain','{unit} 이체 건수',[],'count',None,None),
 ('ambiguous_type','{unit} {domain} 이체 처리 현황',[],'count',None,None),
 ('unanswerable','{unit} 내일 비트코인 가격 예측',[],'count',None,None),
 ('exclusion','{unit} 자동이체 제외 모든 이체 건수',[],'count',None,None),
]


def build(folder='datasets/v3',seed=61):
    rows=[]
    # Disjoint operation groups and schema cohorts, not just distinct group names.
    for index,(kind,text,history,metric,dimension,status) in enumerate(CASES):
        split=['train','validation','test'][index%3];unit={'train':'가온','validation':'누리','test':'다온'}[split]
        for di in range(7):
            domain,other=TRANSFER[di],TRANSFER[(di+1)%7]
            fmt={'unit':unit,'domain':domain,'other':other}
            query=text.format(**fmt)
            turns=[Turn(role='user',content=t.format(**fmt)) for t in history]
            if kind=='wrong_previous':turns.append(Turn(role='assistant',content='전자금융 테이블을 확정했습니다.'))
            ledger=f'{unit}_{di}_ledger';required=[ledger];sets=[required.copy()];interpretations=[]
            domains=[domain];action='retrieve';answerable=True;ambiguous=False;joins=[]
            cols={ledger:['global_tx_id','txn_date']+(['amount'] if metric=='amount' else [])+(['status'] if status else [])}
            if dimension:
                target=f'{unit}_{dimension}';required.append(target);sets=[required.copy()]
                cols[ledger].append(dimension+'_id')
                attr='attr_1' if '고객 등급' in query+' '.join(t.content for t in turns) else 'attr_0'
                cols[target]=['id',attr];joins=[{'source':ledger,'target':target}]
            if kind=='comparison':
                target=f'{unit}_{(di+1)%7}_ledger';required.append(target);sets=[required.copy()];domains=[domain,other];cols[target]=['global_tx_id','txn_date']
            if kind=='all_domains':
                required=[f'{unit}_7_ledger'];sets=[required.copy()];domains=TRANSFER.copy();cols={required[0]:['global_tx_id','txn_date']}
            if kind=='exclusion':
                # Existing catalog has no filterable domain column on its union.
                # The reviewed semantic contract cannot answer this exclusion.
                required=[];sets=[];cols={};answerable=False;action='abstain';domains=[d for d in TRANSFER if d!='자동이체']
            if kind in ['ambiguous_domain','ambiguous_type']:
                required=[];sets=[];cols={};ambiguous=True;action='clarify'
                if kind=='ambiguous_domain':
                    domains=TRANSFER.copy();interpretations=[{'domain':d,'table_sets':[[f'{unit}_{j}_ledger']]} for j,d in enumerate(TRANSFER)]+[{'scope':'all','table_sets':[[f'{unit}_7_ledger']]}]
                else:interpretations=[{'type':typ,'table_sets':[[f'{unit}_{di}_{typ}']]} for typ in ['ledger','request']]
            if kind=='unanswerable':required=[];sets=[];cols={};domains=[];answerable=False;action='abstain'
            if kind=='alternative':sets=[[ledger],[f'{unit}_{di}_daily']];required=[];cols={}
            rows.append(V3Evaluation(query_id=f'v3_{index:02}_{di}',current_query=query,conversation_history=turns,question_type=kind,
                        expected_domains=domains,required_tables=required,acceptable_table_sets=sets,required_columns=cols,required_joins=joins,
                        is_ambiguous=ambiguous,is_answerable=answerable,acceptable_interpretations=interpretations,expected_action=action,
                        split=split,template_group=f'operation_{index:02}',family_group=unit,source_family=unit,
                        conversation_pattern=f'operation_{index:02}',paraphrase_family=f'operation_{index:02}'))
    p=Path(folder);p.mkdir(parents=True,exist_ok=True);save_jsonl(p/'evaluation.jsonl',rows)
    digest=hashlib.sha256((p/'evaluation.jsonl').read_bytes()).hexdigest()
    return rows,{'seed':seed,'sha256':digest,'questions':len(rows),'declared_operation_groups':len(CASES),
                 'independence_limit':'22 compositional operation groups share primitives; 50 independent semantic families NOT achieved',
                 'split_counts':{s:sum(q.split==s for q in rows) for s in ['train','validation','test']}}


def audit(rows,tables):
    byid={t.table_id:t for t in tables};fields=['exact_query','normalized_query','template_group','table_family','source_family','conversation_pattern','paraphrase_family']
    members={f:{} for f in fields}
    for q in rows:
        normalized=re.sub('가온|누리|다온','<unit>',q.current_query)
        for domain in sorted(TRANSFER,key=len,reverse=True):normalized=normalized.replace(domain,'<domain>')
        refs=set(q.required_tables)
        for ids in q.acceptable_table_sets:refs.update(ids)
        for g in q.acceptable_interpretations:
            for ids in g['table_sets']:refs.update(ids)
        values={'exact_query':[q.current_query],'normalized_query':[normalized],'template_group':[q.template_group],
                'table_family':[byid[t].table_family for t in refs],'source_family':[q.source_family],
                'conversation_pattern':[q.conversation_pattern],'paraphrase_family':[q.paraphrase_family]}
        for field,items in values.items():
            for value in items:members[field].setdefault(value,set()).add(q.split)
    collisions={f:{v:sorted(s) for v,s in values.items() if len(s)>1} for f,values in members.items()}
    return {'collisions':collisions,'passed':not any(collisions.values()),
            'claim':'source/schema cohort split only when lexical collisions remain; semantic independence not certified'}
