"""Deterministic user-slot state; assistant suggestions never become confirmations."""
import re
from datetime import datetime, timezone
from typing import Any
from pydantic import BaseModel, Field
from app.models import Intent
from app.context import normalize, domains_in, legacy_extract

class Slot(BaseModel):
    value: Any = None
    source_turn_id: int
    provenance: str = 'user'
    confidence: float = 1.0
    explicit_or_inferred: str = 'explicit'
    updated_at: str
    status: str = 'CONFIRMED'

class ConversationState(BaseModel):
    slots: dict[str,Slot] = Field(default_factory=dict)
    turn_id: int = 0
    act: str = 'NEW_TOPIC'
    delta: list[dict] = Field(default_factory=list)

    def value(self,key,default=None):
        slot=self.slots.get(key)
        return slot.value if slot and slot.status not in ['CLEARED','REJECTED'] else default

    def update(self,query,selected_slot=None):
        q=normalize(query);self.turn_id+=1;self.delta=[]
        reset=any(x in q for x in ['무시','새 주제','새로운 질문','초기화'])
        unsupported=any(x in q for x in ['날씨','비트코인','예측'])
        self.act='CONTEXT_RESET' if reset else 'NEW_TOPIC' if unsupported else 'FOLLOW_UP'
        stamp=datetime.now(timezone.utc).isoformat()
        def put(key,value,operation=None,inferred=False):
            before=self.value(key)
            op=operation or ('SET' if key not in self.slots else 'KEEP' if before==value else 'REPLACE')
            self.slots[key]=Slot(value=value,source_turn_id=self.turn_id,updated_at=stamp,
                                 explicit_or_inferred='inferred' if inferred else 'explicit',
                                 confidence=.7 if inferred else 1.,status='CLEARED' if op=='CLEAR' else 'INFERRED' if inferred else 'CONFIRMED')
            self.delta.append({'slot':key,'operation':op,'before':before,'value':value})
        if reset or unsupported:
            for key in list(self.slots):put(key,None,'CLEAR')
        raw=legacy_extract(query)
        domains=domains_in(q)
        if domains or raw.all_domains:
            previous=self.value('business_domains',[])
            removed=[d for d in domains if re.search(re.escape(d)+r'.{0,5}(제외|빼|제거)',q)]
            if removed and not raw.all_domains:
                domains=[d for d in previous if d not in removed];op='REMOVE'
            elif any(x in q for x in ['추가','함께','도 포함']):
                domains=list(dict.fromkeys(previous+domains));op='ADD'
            else:domains=raw.business_domains;op=None
            put('business_domains',domains,op)
            put('included_domains',domains)
            put('excluded_domains',raw.excluded_domains)
            put('coverage_scope','all' if raw.all_domains else 'individual')
            put('comparison_targets',domains if '비교' in q else [])
            self.act='DOMAIN_SWITCH' if previous and previous!=domains else self.act
        if '이체' in q or '거래' in q:put('business_concepts',['이체'])
        elif unsupported:put('business_concepts',['unknown'])
        # Last metric mention wins in explicit corrections: 금액 말고 건수로.
        metrics=list(re.finditer(r'금액|건수|거래량|실패율|비율|성공률',q))
        if metrics:
            word=metrics[-1].group();metric='amount' if word=='금액' else 'rate' if word in ['실패율','비율','성공률'] else 'count'
            put('metric',metric);put('aggregation',{'amount':'SUM','rate':'RATE','count':'COUNT_DISTINCT'}[metric])
        time=re.search(r'202\d년\s*\d+월(?:\s*\d+일)?|지난\s*달|이번\s*달|어제|오늘',q)
        if time:put('time_range',time.group().replace(' ','' ) if '달' in time.group() else time.group())
        dims=[x for x in ['연령대','고객 등급','은행','계좌'] if x in q and not (x=='계좌' and '계좌 간' in q)]
        if dims:
            if any(x in q for x in ['구분 없이','제거','빼고','제외']):
                put('dimensions',[x for x in self.value('dimensions',[]) if x not in dims],'REMOVE');self.act='SLOT_REMOVAL'
            else:put('dimensions',list(dict.fromkeys(self.value('dimensions',[])+dims)))
        if '일별' in q or '월별' in q or '건별' in q:put('granularity',raw.granularity)
        status_matches=list(re.finditer('실패|성공|완료|전체 상태',q))
        if status_matches:
            word=status_matches[-1].group();put('transaction_status',None if word=='전체 상태' else 'failed' if word=='실패' else 'success')
        if raw.filters.get('unit'):put('entity_filters',{'unit':raw.filters['unit']})
        # In corrections, the rejected prefix must not set the requested data type.
        type_query=re.split(r'말고|아니라',q)[-1]
        if '처리 현황' in type_query or '내역' in type_query:put('unresolved_slots',['aggregation'])
        elif selected_slot=='aggregation' or '거래 건수' in type_query or '요청 건수' in type_query:
            put('data_type','거래 요청 로그' if '요청' in type_query else '거래 원장')
            put('unresolved_slots',[x for x in self.value('unresolved_slots',[]) if x!='aggregation'])
        if selected_slot:
            self.act='CLARIFICATION_ANSWER'
        elif '말고' in q or q.startswith('아니'):self.act='CORRECTION'
        elif any(x in q for x in ['기준으로','바꿔']) and self.act=='FOLLOW_UP':self.act='SLOT_REPLACEMENT'
        # Explicit confirmation only; IDs mentioned by assistant are ignored.
        confirmed=re.findall(r'확정\s+([\w-]+)',query)
        rejected=re.findall(r'거부\s+([\w-]+)',query)
        if confirmed:put('confirmed_tables',confirmed,'ADD')
        if rejected:put('rejected_tables',rejected,'ADD')
        return self

    def intent(self):
        domains=self.value('business_domains',[]);concepts=self.value('business_concepts',['unknown'])
        unresolved=list(self.value('unresolved_slots',[]))
        if not domains and '이체' in concepts:unresolved.append('business_domain')
        filters={**self.value('entity_filters',{}),'status':self.value('transaction_status')}
        if self.value('data_type'):filters['data_type']=self.value('data_type')
        return Intent(metric=self.value('metric','count'),aggregation=self.value('aggregation','COUNT_DISTINCT'),
                      business_concept=concepts[0],business_domains=domains,time_range=self.value('time_range'),
                      granularity=self.value('granularity','거래 건별'),entity=self.value('dimensions',[]),filters=filters,
                      all_domains=self.value('coverage_scope')=='all',excluded_domains=self.value('excluded_domains',[]),
                      unresolved_slots=list(dict.fromkeys(unresolved)),
                      inherited_context=[k for k,s in self.slots.items() if s.source_turn_id<self.turn_id and s.status not in ['CLEARED','REJECTED']],
                      overridden_context=[d['slot'] for d in self.delta if d['operation'] in ['REPLACE','REMOVE','CLEAR']]+[v for d in self.delta if d['slot']=='business_domains' and d['before'] and d['operation']=='REPLACE' for v in d['before']])


def resolve(query,history=(),window=50):
    state=ConversationState()
    for turn in list(history)[-window:]:
        if turn.role=='user':state.update(turn.content)
    return state.update(query)
