"""Controlled catalog stressors. Ground-truth evaluation lives separately."""
import random
from app.data import generate_catalog
from app.models import TRANSFER

CONDITIONS=['clean','balanced','ambiguous','skewed','sparse','noisy','overlap','multi_hop','unanswerable','near_duplicate']

def catalog(size=500,seed=42,condition='balanced'):
    if condition not in CONDITIONS:raise ValueError('Unknown catalog condition')
    tables=generate_catalog(size,seed);rng=random.Random(seed)
    if condition=='clean':return tables
    core={t.table_id:t for t in tables if not t.table_id.startswith('noise_')}
    facts=[t for t in core.values() if t.data_type=='거래 원장' and len(t.business_domains)==1]
    output=[]
    for t in tables:
        if not t.table_id.startswith('noise_'):output.append(t);continue
        ordinal=int(t.table_id.split('_')[1])
        transfer=ordinal<max(3200,int(size*.4)) if size>=10000 else ordinal%3!=0
        if not transfer:
            output.append(t);continue
        original=t
        source=facts[0] if condition in ['skewed','near_duplicate'] and ordinal<max(3200,int(size*.4)) else rng.choice(facts)
        t=source.model_copy(deep=True)
        t.table_id=original.table_id;t.physical_table_name='BAL_'+str(ordinal);t.table_family='balanced_'+str(ordinal)
        t.access_level=original.access_level
        # Match metadata quality while changing meaningful source coverage.
        t.coverage_scope={**source.coverage_scope,'unit':'별도사업','source_segment':'segment_'+str(ordinal%17)}
        t.source_system='balanced_source_'+str(ordinal%17)
        t.logical_table_name='지급 서비스 사실 기록';t.description='자금 이동의 거래 식별자, 금액, 일자와 상태'
        t.answerable_questions=[]
        if condition in ['skewed','near_duplicate']:
            t.business_domains=[TRANSFER[0]]
            t.logical_table_name='이체 건수';t.description='이체 건수를 알려줘 거래 식별자 거래 일자 이체 건수'
            t.keywords=['이체','건수'];t.synonyms=[]
        if condition=='sparse' and ordinal%3==0:t.business_domains=[];t.description=''
        if condition=='noisy' and ordinal%3==0:t.business_domains=[rng.choice(TRANSFER)]
        if condition=='overlap':t.coverage_scope['deduplicated']=False;t.deduplication_key=[]
        output.append(t)
    if condition=='unanswerable':
        for t in output:t.business_concepts=['예금'];t.business_domains=['요구불예금']
    if condition=='multi_hop':
        for unit in ['가온','누리','다온']:
            lookup={t.table_id:t for t in output};ledger=lookup[unit+'_1_ledger'];account=lookup[unit+'_account']
            ledger.foreign_keys=[f for f in ledger.foreign_keys if f['table']!=unit+'_customer']
            account.foreign_keys=[{'column':'attr_0','table':unit+'_customer','reference_column':'id','cardinality':'many_to_one'}]
    rng.shuffle(output)
    return output
