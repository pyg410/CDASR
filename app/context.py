import re
from app.models import Intent, DOMAINS, TRANSFER

ALIASES={'오픈 뱅킹':'오픈뱅킹','ob':'오픈뱅킹','전금':'전자금융','이채':'이체','transfer':'이체','돈 보낸':'이체','계좌 간 자금 이동':'이체','계좌이체':'이체','송금':'이체','타행 송금':'타행환 이체'}
def normalize(text):
    text=text.lower()
    for a,b in sorted(ALIASES.items(),key=lambda x:-len(x[0])):
        text=re.sub(r'\bob\b',b,text) if a=='ob' else text.replace(a,b)
    return text

def domains_in(text):
    text=normalize(text)
    # Generic account/customer references are entities, not transfer scope.
    return [d for d in DOMAINS if d in text and d not in ['고객','계좌','채널','공통 코드']]

def legacy_extract(query, history=(), window=6):
    q=normalize(query); explicit=domains_in(q); inherited=[]; overridden=[]
    old=''; prior=[]
    if not any(x in q for x in ['무시','새 주제','새로운 질문']):
        for turn in reversed(list(history)[-window:]):
            if turn.role=='user' and domains_in(turn.content): old=normalize(turn.content); prior=domains_in(old); break
    domains=explicit or prior
    if not explicit and prior: inherited=prior
    if explicit and prior and explicit!=prior: overridden=prior
    all_domains=any(x in q for x in ['모든','전체','제외'])
    excluded=[d for d in TRANSFER if re.search(re.escape(d)+r'\s*(?:를 |을 )?제외',q)]
    if all_domains: domains=[d for d in TRANSFER if d not in excluded]
    entities=[s for s in ['연령대','고객 등급','은행','계좌'] if s in q]
    if '계좌 간' in q: entities=[e for e in entities if e!='계좌']
    units=re.findall('가온|누리|다온',q) or re.findall('가온|누리|다온',old)
    metric='amount' if '금액' in q else 'rate' if '률' in q or '율' in q else 'count'
    time=re.search(r'202\d년\s*\d+월(?:\s*\d+일)?|지난달|이번달|어제',q) or re.search(r'202\d년\s*\d+월(?:\s*\d+일)?|지난달|이번달|어제',old)
    slots=[]
    if not domains and ('이체' in q or '거래' in q): slots.append('business_domain')
    if '처리 현황' in q or '내역' in q: slots.append('aggregation')
    concept='이체' if any(x in q+old for x in ['이체','자금','거래','기준']) else 'unknown'
    if any(x in q for x in ['비트코인','날씨','예측']):
        concept='unknown';domains=[];inherited=[];slots=[]
    return Intent(metric=metric,business_concept=concept,business_domains=domains,time_range=time.group() if time else None,
        filters={'unit':units[0] if units else None,'status':'failed' if '실패' in q else 'success' if '성공' in q else None},
        aggregation='SUM' if metric=='amount' else 'RATE' if metric=='rate' else 'COUNT_DISTINCT',granularity='일별' if '일별' in q else '월별' if '월별' in q else '거래 건별',entity=entities,inherited_context=inherited,overridden_context=overridden,unresolved_slots=slots,all_domains=all_domains,excluded_domains=excluded)

def rewrite(query,intent):
    return ' '.join([query,*intent.business_domains,intent.filters.get('unit') or '',intent.business_concept,*intent.entity,intent.time_range or ''])

def concepts(intent):
    result={intent.business_concept,'거래 일자','이체 금액' if intent.metric=='amount' else '거래 식별자'}
    for entity in intent.entity:
        result.add({'은행':'은행명','계좌':'계좌 식별자'}.get(entity,entity))
    return result


def extract(query, history=(), window=6):
    from app.conversation import resolve
    intent=resolve(query,history,window).intent()
    intent.overridden_context=legacy_extract(query,history,window).overridden_context
    return intent
