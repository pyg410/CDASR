"""Synthetic catalog and group-isolated evaluation generation; no production data."""
import json
import random
from pathlib import Path
from app.models import Table, Column, Evaluation, DOMAINS, TRANSFER, TYPES

VERSION = 'synthetic-finance-v1'
COHORTS = [('train','가온'),('validation','누리'),('test','다온')]

def col(name, semantic, pk=False, ref=None):
    return Column(physical_column_name=name, logical_column_name=semantic, description=semantic+' 속성',
                  semantic_type=semantic, is_primary_key=pk, is_foreign_key=ref is not None,
                  reference_table=ref, reference_column='id' if ref else None)

def generate_catalog(size=500, seed=42):
    if size < 160: raise ValueError('At least 160 tables are required for the evaluation families')
    rng = random.Random(seed)
    tables = []
    for split, unit in COHORTS:
        schema = unit+'_운영'
        for kind, semantics in [('customer',['고객 식별자','연령대','고객 등급']),('account',['계좌 식별자','고객 식별자']),('bank',['은행 식별자','은행명'])]:
            tid = f'{unit}_{kind}'
            cs = [col('id',semantics[0],True)] + [col('attr_'+str(j),s) for j,s in enumerate(semantics[1:])]
            tables.append(Table(table_id=tid,schema_name=schema,physical_table_name=f'DIM_{kind.upper()}',logical_table_name=f'{unit} {semantics[0]} 기준정보',description='분석 차원과 식별키',business_domains=[{'customer':'고객','account':'계좌','bank':'공통 코드'}[kind]],business_concepts=semantics,data_type={'customer':'고객 마스터','account':'계좌 마스터','bank':'상태 코드'}[kind],data_granularity=semantics[0].split()[0]+'별',columns=cs,primary_keys=['id'],source_system=unit,table_family=tid,coverage_scope={'unit':unit}))
        for di, domain in enumerate(TRANSFER+['통합']):
            for kind, dtype, grain in [('ledger','거래 원장','거래 건별'),('daily','일별 집계','일별'),('monthly','월별 집계','월별'),('request','거래 요청 로그','요청별'),('backup','백업 테이블','거래 건별'),('limit','한도 정보','계좌별')]:
                tid=f'{unit}_{di}_{kind}'
                dims={'customer':'고객 식별자','account':'계좌 식별자','bank':'은행 식별자'}
                cs=[col('global_tx_id','거래 식별자',True),col('txn_date','거래 일자'),col('amount','이체 금액'),col('status','거래 상태')]
                if kind in ['ledger','request','backup']:
                    cs += [col(k+'_id',v,ref=f'{unit}_{k}') for k,v in dims.items()]
                if kind in ['daily','monthly']: cs += [col('txn_count','거래 건수')]
                fks=[{'column':c.physical_column_name,'table':c.reference_table,'reference_column':'id','confidence':1.0} for c in cs if c.is_foreign_key]
                tables.append(Table(table_id=tid,schema_name=schema,physical_table_name=f'T_{di:02}_{kind.upper()}',logical_table_name=f'{unit} {domain} 자금이동 {dtype}',description=f'{unit} 사업부 {domain} 송수신 자금의 {dtype}. 완료 거래와 처리 상태 보관.',business_domains=TRANSFER.copy() if domain=='통합' else [domain],business_concepts=['이체','거래 일자','이체 금액','거래 상태'],data_type='통합 테이블' if domain=='통합' and kind=='ledger' else dtype,data_granularity=grain,business_purpose='거래 현황 분석',keywords=['이체','송금'],synonyms=['계좌 간 자금 이동'],columns=cs,primary_keys=['global_tx_id'],foreign_keys=fks,join_relationships=fks,upstream_tables=[f'{unit}_{di}_ledger'] if kind in ['daily','monthly'] else [],answerable_questions=['자금 흐름의 규모와 상태 분석'],lifecycle_status='retired' if kind=='backup' else 'active',coverage_scope={'unit':unit,'period':'2024-01-01/2026-12-31','overlap_group':unit+'_payments','deduplicated':True},aggregation_rules={'count':'SUM(txn_count)' if kind in ['daily','monthly'] else 'COUNT(DISTINCT global_tx_id)','amount':'SUM(amount)','equivalent_daily':kind in ['daily','ledger']},deduplication_key=['global_tx_id'],source_system=unit+'_'+domain,table_family=f'{unit}_{di}',usage_frequency=rng.randint(1,100)))
    while len(tables)<size:
        i=len(tables)
        # At least 30% transfer metadata, including large and extra-large catalogs.
        transfer = i < max(3200, int(size*.4)) if size>=10000 else i%3!=0
        domain=rng.choice(TRANSFER if transfer else DOMAINS[7:])
        dtype=rng.choice(TYPES)
        unit=rng.choice([x[1] for x in COHORTS])
        t=tables[rng.randrange(3,51)].model_copy(deep=True)
        t.table_id=f'noise_{i:06d}'; t.physical_table_name=f'H_{i:06d}'
        t.schema_name=f'{unit}_파생_{i%11}'; t.logical_table_name=f'{unit} {domain} '+('자금이동 ' if transfer else '')+dtype
        t.description=f'{domain} '+('이체 처리 ' if transfer else '업무 ')+dtype+' 보조 자료'
        t.business_domains=[domain]; t.business_concepts=['이체'] if transfer else [domain]
        t.data_type=dtype; t.table_family=f'noise_family_{i//6}'; t.source_system='synthetic_derived'
        t.data_granularity=rng.choice(['요청별','응답별','시간별','일별','월별','업무 도메인별'])
        t.coverage_scope={'unit':unit,'period':'2020','partial':True,'overlap_group':unit+'_payments','deduplicated':False}
        t.certification_level='unverified'; t.lifecycle_status=rng.choice(['active','retired','deprecated'])
        t.access_level='restricted' if i%13==0 else 'public'
        t.foreign_keys=[]; t.join_relationships=[]; t.upstream_tables=[]
        for c in t.columns: c.is_foreign_key=False; c.reference_table=None; c.reference_column=None
        if i%17==0: t.description=''
        if i%19==0: t.business_domains=[]
        if i%23==0: t.business_domains=[rng.choice(DOMAINS)]
        tables.append(t)
    rng.shuffle(tables)
    return tables

def generate_evaluation(tables, count=1050, seed=42):
    rng=random.Random(seed); rows=[]
    kinds=['single','ambiguous_domain','ambiguous_type','multi_turn','context_switch','correction','old_context','stale_conflict','wrong_previous','reuse','ellipsis','multi_table','alternative','unanswerable','all_domains','comparison','exclusion','variation','hard_negative','ignore_context']
    verbs={'train':'알려줘','validation':'집계해 줄래','test':'조회해 주세요'}
    for n in range(count):
        split,unit=COHORTS[n%3]; kind=kinds[(n//3)%len(kinds)]; di=(n//60)%7; domain=TRANSFER[di]
        ledger=f'{unit}_{di}_ledger'; daily=f'{unit}_{di}_daily'; other=TRANSFER[(di+1)%7]
        date=f'2026년 {(n//7)%12+1}월 {(n//84)%27+1}일'
        tail=verbs[split]; q=f'{unit} {date} {domain} 이체 건수를 {tail}'
        required=[ledger]; sets=[required.copy()]; domains=[domain]; history=[]; ambiguous=False; answerable=True; slots=[]; interpretations=[]
        if kind=='ambiguous_domain':
            q=f'{unit} {date} 이체 건수를 {tail}'; domains=TRANSFER.copy(); required=[]; sets=[]; ambiguous=True; slots=['business_domain']
            interpretations=[{'domain':d,'table_sets':[[f'{unit}_{j}_ledger']]} for j,d in enumerate(TRANSFER)]
        elif kind=='ambiguous_type':
            q=f'{unit} {date} {domain} 이체 처리 현황을 {tail}'; required=[]; sets=[]; ambiguous=True; slots=['aggregation']
            interpretations=[{'data_type':t,'table_sets':[[f'{unit}_{di}_{k}']]} for k,t in [('ledger','거래 원장'),('request','거래 요청 로그')]]
        elif kind in ['multi_turn','old_context','wrong_previous','reuse','ellipsis']:
            history=[{'role':'user','content':f'{unit} {date} {domain} 서비스 이용량'}, {'role':'assistant','content':'결과를 확인했습니다.'}]
            if kind=='old_context': history += [{'role':'user','content':'고마워'},{'role':'assistant','content':'네'}]
            if kind=='wrong_previous': history[-1]['content']=f'잘못된 선택: {other} noise_000160'
            q=('그것의 ' if kind=='ellipsis' else '')+f'이체 건수는 {tail}'
        elif kind in ['context_switch','correction','stale_conflict','ignore_context']:
            history=[{'role':'user','content':f'{unit} {other} 이체 금액'}]
            if kind=='stale_conflict': history += [{'role':'user','content':f'{unit} {domain} 거래량'}]; q=f'{date} 이체 건수는 {tail}'
            elif kind=='correction': q=f'아니, {unit} {date} {domain} 기준 이체 건수로 {tail}'
            elif kind=='ignore_context': q=f'이전 내용 무시. {q}'
        elif kind=='multi_table':
            entity=['연령대','고객 등급','은행별','계좌별'][(n//60)%4]; dim='bank' if entity=='은행별' else 'account' if entity=='계좌별' else 'customer'
            q=f'{unit} {date} {domain} {entity}별 이체 금액을 {tail}'; required=[ledger,f'{unit}_{dim}']; sets=[required.copy()]
        elif kind=='alternative':
            q=f'{unit} {date} {domain} 일별 이체 건수를 {tail}'; sets=[[ledger],[daily]]; required=[]
        elif kind=='unanswerable':
            q=f'{unit} 내일 비트코인 가격을 예측해 {tail}'; domains=[]; required=[]; sets=[]; answerable=False
        elif kind in ['all_domains','exclusion']:
            q=f'{unit} {date} '+('자동이체 제외 ' if kind=='exclusion' else '')+f'모든 업무 채널의 이체 건수를 {tail}'
            domains=[d for d in TRANSFER if kind!='exclusion' or d!='자동이체']; required=[f'{unit}_7_ledger']; sets=[required.copy()]
        elif kind=='comparison':
            q=f'{unit} {date} {domain}과 {other} 이체 건수를 비교해 {tail}'; domains=[domain,other]; required=[ledger,f'{unit}_{(di+1)%7}_ledger']; sets=[required.copy()]
        elif kind=='variation':
            q=f'{unit} {date} {domain} '+rng.choice(['송금','돈 보낸 건수','계좌 간 자금 이동','계좌이체','이채','transfer'])+f' 건수를 {tail}'
            q=q.replace('오픈뱅킹','OB').replace('전자금융','전금')
        elif kind=='hard_negative': q=f'{unit} {date} {domain} 요청 로그 말고 완료된 실제 거래 건수 {tail}'
        rows.append(Evaluation(query_id=f'q{n:06d}',current_query=q,conversation_history=history,question_type=kind,expected_domains=domains,required_tables=required,acceptable_table_sets=sets,hard_negative_tables=[f'{unit}_{di}_request',f'{unit}_{di}_backup'],is_ambiguous=ambiguous,is_answerable=answerable,expected_clarification_slots=slots,acceptable_interpretations=interpretations,expected_action='clarify' if ambiguous else 'retrieve' if answerable else 'abstain',difficulty='hard' if kind not in ['single','variation'] else 'easy',split=split,template_group=f'{split}_{kind}',family_group=unit))
    return rows

def save_jsonl(path, rows):
    path=Path(path); path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('w') as f:
        for x in rows: f.write(json.dumps(x.model_dump() if hasattr(x,'model_dump') else x,ensure_ascii=False)+'\n')

def load_jsonl(path, model):
    with open(path) as f: return [model.model_validate_json(line) for line in f if line.strip()]
