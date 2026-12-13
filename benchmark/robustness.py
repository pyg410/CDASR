import random
from app.models import DOMAINS, Turn

def corrupt(tables,condition,rate=.3,seed=42):
    rng=random.Random(seed);out=[t.model_copy(deep=True) for t in tables]
    for t in out:
        if rng.random()>rate:continue
        if condition=='missing_description':t.description=''
        elif condition=='missing_domain':t.business_domains=[]
        elif condition=='wrong_domain':t.business_domains=[rng.choice(DOMAINS)]
        elif condition=='missing_fk':
            t.foreign_keys=[];t.join_relationships=[]
            for c in t.columns:c.reference_table=None;c.is_foreign_key=False
        elif condition=='missing_column_description':
            for c in t.columns:c.description=''
    if condition in ['similar_tables','hard_negatives']:
        for i,t in enumerate(out[:int(len(out)*rate)]):
            duplicate=t.model_copy(deep=True);duplicate.table_id=f'corrupt_{i}';duplicate.table_family=f'corrupt_family_{i}';duplicate.coverage_scope={**t.coverage_scope,'partial':True};duplicate.certification_level='unverified';duplicate.lifecycle_status='retired' if condition=='hard_negatives' else 'active';out.append(duplicate)
    return out

def corrupt_queries(queries,condition):
    result=[q.model_copy(deep=True) for q in queries]
    for q in result:
        if condition=='long_context':q.conversation_history=[Turn(role='user',content='오래된 전자금융 거래량')]*20+q.conversation_history
        if condition=='wrong_previous':q.conversation_history += [Turn(role='assistant',content='잘못된 테이블 선택: 전자금융 noise_000160')]
    return result
