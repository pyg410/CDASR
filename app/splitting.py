"""Conservative synthetic template families and a reference-based split audit.

Strict evaluation is a distribution-shift protocol: question types belonging to
one template family occur in only one split. The all-type diagnostic protocol
remains available, but must never be described as template-held-out evaluation.
"""
import json
import re
from collections import defaultdict
from app.context import normalize
from app.models import Evaluation, TRANSFER

TEMPLATE_FAMILIES = {
    'explicit_count': ['single', 'variation', 'hard_negative', 'alternative',
                       'context_switch', 'correction', 'ignore_context'],
    'domain_ambiguity': ['ambiguous_domain'],
    'type_ambiguity': ['ambiguous_type'],
    'followup': ['multi_turn', 'old_context', 'stale_conflict', 'wrong_previous', 'reuse', 'ellipsis'],
    'dimension_join': ['multi_table'],
    'scope_set': ['all_domains', 'comparison', 'exclusion'],
    'unsupported': ['unanswerable'],
}
FAMILY_FOR_TYPE = {kind: family for family, kinds in TEMPLATE_FAMILIES.items() for kind in kinds}
# Fixed before any v2 measurements. Validation contains positives and ambiguity.
STRICT_ASSIGNMENT = {
    'explicit_count': 'validation', 'type_ambiguity': 'validation',
    'followup': 'test', 'domain_ambiguity': 'test', 'dimension_join': 'test',
    'scope_set': 'train', 'unsupported': 'train',
}
UNITS = {'train': '가온', 'validation': '누리', 'test': '다온'}


def references(example):
    ids = set(example.required_tables + example.relevant_but_optional_tables + example.hard_negative_tables)
    for answer in example.acceptable_table_sets:
        ids.update(answer)
    for interpretation in example.acceptable_interpretations:
        for answer in interpretation['table_sets']:
            ids.update(answer)
    return ids


def template_signature(example):
    """Surface duplicate audit independent of caller-supplied group labels."""
    text = normalize(example.current_query)
    for value in [*UNITS.values(), *TRANSFER]:
        text = text.replace(value.lower(), '<slot>')
    text = re.sub(r'202\d년\s*\d+월(?:\s*\d+일)?', '<date>', text)
    text = re.sub(r'알려줘|집계해 줄래|조회해 주세요', '<ask>', text)
    return re.sub(r'\s+', ' ', text).strip()


def audit_splits(examples, tables):
    lookup = {table.table_id: table for table in tables}
    memberships = {name: defaultdict(set) for name in ['template_family', 'table_family', 'surface_signature']}
    missing = set()
    for example in examples:
        memberships['template_family'][FAMILY_FOR_TYPE[example.question_type]].add(example.split)
        memberships['surface_signature'][template_signature(example)].add(example.split)
        for tid in references(example):
            if tid not in lookup:
                missing.add(tid)
            else:
                memberships['table_family'][lookup[tid].table_family].add(example.split)
    collisions = {name: {key: sorted(value) for key, value in groups.items() if len(value) > 1}
                  for name, groups in memberships.items()}
    return {
        'passed': not missing and not any(collisions.values()),
        'missing_references': sorted(missing), 'collisions': collisions,
        'counts': {split: sum(q.split == split for q in examples) for split in UNITS},
        'types': {split: sorted({q.question_type for q in examples if q.split == split}) for split in UNITS},
        'independent_template_families': {split: len({FAMILY_FOR_TYPE[q.question_type] for q in examples if q.split == split}) for split in UNITS},
    }


def strict_split(examples, tables):
    output = []
    for example in examples:
        family = FAMILY_FOR_TYPE[example.question_type]
        split = STRICT_ASSIGNMENT[family]
        unit = UNITS[split]
        # Remap every referenced table, query and conversation to the split's
        # disjoint catalog cohort, rather than merely renaming a group label.
        serialized = json.dumps(example.model_dump(), ensure_ascii=False)
        for old_unit in UNITS.values():
            serialized = serialized.replace(old_unit, '__COHORT__')
        values = json.loads(serialized.replace('__COHORT__', unit))
        values.update(split=split, family_group=unit, template_group=family,
                      query_id='strict_' + example.query_id)
        output.append(Evaluation.model_validate(values))
    audit = audit_splits(output, tables)
    if not audit['passed']:
        raise ValueError('Strict split leaked templates or referenced table families: ' + json.dumps(audit, ensure_ascii=False))
    return output
