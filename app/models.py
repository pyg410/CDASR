"""Validated public data contracts. Evaluation labels never enter SearchRequest."""
from typing import Literal
from pydantic import BaseModel, Field, ConfigDict, model_validator

DOMAINS = ['전자금융','오픈뱅킹','타행환','당행 이체','자동이체','펌뱅킹','예약이체','요구불예금','정기예금','적금','대출','고객','계좌','카드','외환','정산','FDS','AML','마이데이터','인증','채널','공통 코드','회계','데이터웨어하우스']
TRANSFER = DOMAINS[:7]
TYPES = ['거래 원장','상세 원장','거래 이벤트','거래 요청 로그','거래 응답 로그','일별 집계','월별 집계','고객 마스터','계좌 마스터','정책 정보','한도 정보','오류 이력','상태 코드','이력 테이블','백업 테이블','임시 테이블','정산 테이블','통합 테이블']

class Column(BaseModel):
    physical_column_name: str
    logical_column_name: str
    description: str = ''
    data_type: str = 'VARCHAR'
    nullable: bool = False
    semantic_type: str
    example_values: list[str] = Field(default_factory=lambda:['SYNTHETIC_ONLY'])
    is_primary_key: bool = False
    is_foreign_key: bool = False
    reference_table: str | None = None
    reference_column: str | None = None

class Table(BaseModel):
    table_id: str
    database_name: str = 'synthetic_bank'
    schema_name: str
    physical_table_name: str
    logical_table_name: str
    description: str
    business_domains: list[str]
    business_concepts: list[str]
    data_type: str
    data_granularity: str
    business_purpose: str = ''
    keywords: list[str] = Field(default_factory=list)
    synonyms: list[str] = Field(default_factory=list)
    columns: list[Column]
    primary_keys: list[str] = Field(default_factory=list)
    foreign_keys: list[dict] = Field(default_factory=list)
    join_relationships: list[dict] = Field(default_factory=list)
    related_tables: list[str] = Field(default_factory=list)
    upstream_tables: list[str] = Field(default_factory=list)
    downstream_tables: list[str] = Field(default_factory=list)
    answerable_questions: list[str] = Field(default_factory=list)
    data_freshness: str = 'T+1'
    retention_period: str = '5 years'
    certification_level: str = 'certified'
    owner_department: str = 'synthetic-team'
    usage_frequency: int = 1
    access_level: Literal['public','restricted'] = 'public'
    lifecycle_status: str = 'active'
    coverage_scope: dict = Field(default_factory=dict)
    aggregation_rules: dict = Field(default_factory=dict)
    deduplication_key: list[str] = Field(default_factory=list)
    source_system: str
    table_family: str

class Turn(BaseModel):
    role: Literal['user','assistant']
    content: str = Field(max_length=8000)

class Intent(BaseModel):
    action: str = 'retrieve'
    metric: str = 'count'
    business_concept: str = '이체'
    business_domains: list[str] = Field(default_factory=list)
    time_range: str | None = None
    filters: dict = Field(default_factory=dict)
    aggregation: str = 'COUNT_DISTINCT'
    granularity: str = '거래 건별'
    entity: list[str] = Field(default_factory=list)
    inherited_context: list[str] = Field(default_factory=list)
    overridden_context: list[str] = Field(default_factory=list)
    unresolved_slots: list[str] = Field(default_factory=list)
    all_domains: bool = False
    excluded_domains: list[str] = Field(default_factory=list)

class Evaluation(BaseModel):
    query_id: str
    current_query: str
    conversation_history: list[Turn] = Field(default_factory=list)
    question_type: str
    expected_domains: list[str]
    expected_business_concepts: list[str] = Field(default_factory=lambda:['이체'])
    expected_data_types: list[str] = Field(default_factory=lambda:['거래 원장'])
    expected_granularities: list[str] = Field(default_factory=lambda:['거래 건별'])
    required_tables: list[str]
    acceptable_table_sets: list[list[str]]
    relevant_but_optional_tables: list[str] = Field(default_factory=list)
    hard_negative_tables: list[str] = Field(default_factory=list)
    is_ambiguous: bool = False
    is_answerable: bool = True
    expected_clarification_slots: list[str] = Field(default_factory=list)
    acceptable_interpretations: list[dict] = Field(default_factory=list)
    expected_action: str = 'retrieve'
    difficulty: str = 'medium'
    split: Literal['train','validation','test']
    template_group: str
    family_group: str

class Settings(BaseModel):
    seed: int = 42
    retrieval_backend: Literal['local','opensearch'] = 'local'
    opensearch_url: str = 'http://localhost:9200'
    opensearch_index: str = 'synthetic-schema-v3'
    opensearch_filter: Literal['metadata','ids'] = 'metadata'
    embedding_backend: Literal['tfidf','sentence_transformers'] = 'tfidf'
    model_id: str = 'intfloat/multilingual-e5-base'
    model_revision: str | None = None
    reranker_backend: Literal['heuristic','cross_encoder'] = 'heuristic'
    reranker_model: str = 'BAAI/bge-reranker-v2-m3'
    device: str = 'cpu'
    batch_size: int = 16
    max_length: int = 512
    rrf_k: int = Field(default=60, ge=1)
    pool_size: int = Field(default=100, ge=1)
    reranker_count: int = Field(default=100, ge=1)
    mmr_lambda: float = Field(default=.75, ge=0, le=1)
    diversity: str = 'domain'
    lambda_min: float = .3
    lambda_max: float = .9
    ambiguity_threshold: float = .55
    domain_aggregation: str = 'max'
    adaptive_method: str = 'relative'
    adaptive_threshold: float = .65
    min_k: int = Field(default=2, ge=0)
    max_k: int = Field(default=20, ge=1)
    group_count: int = 12
    routing: str = 'soft'
    hierarchy: str = 'metadata'
    graph_depth: int = Field(default=1, ge=0, le=2)
    graph_limit: int = 8
    group_min: int = 1
    group_max: int = 5
    context_window: int = 6
    cache_enabled: bool = True
    token_budget: int = Field(default=4096, ge=1)
    tokenizer_id: str | None = None
    tokenizer_revision: str | None = None
    reranker_revision: str | None = None
    llm_provider: str = 'mock'
    llm_base_url: str = 'http://localhost:11434'
    llm_model: str = 'qwen2.5:7b'
    allow_external_synthetic: bool = False
    initial_retrieval: Literal['global','global_plus','group_rrf','adaptive'] = 'adaptive'
    v3_routing: Literal['flat','post','hard','soft','beam','hybrid'] = 'hard'
    group_reranking: Literal['global','group','fusion','reserve','threshold'] = 'reserve'
    reranker_output: int = Field(default=100,ge=1)
    selection_order: Literal['adaptive_mmr','mmr_adaptive','dynamic_stop','constrained','coverage','fixed'] = 'constrained'
    lambda_mode: Literal['fixed','linear','piecewise'] = 'fixed'
    max_retrieval_attempts: int = Field(default=2,ge=1,le=5)
    search_deadline_ms: float = Field(default=1000,gt=0)
    generation_reserve: int = Field(default=0,ge=0)
    column_selection: bool = True
    @model_validator(mode='after')
    def check_ranges(self):
        if self.min_k>self.max_k:raise ValueError('min_k must not exceed max_k')
        if not 0<=self.lambda_min<=self.lambda_max<=1:raise ValueError('Invalid lambda bounds')
        if not 0<=self.group_min<=self.group_max:raise ValueError('Invalid group quotas')
        return self
    @classmethod
    def from_env(cls):
        import os, json
        values = {}
        for key, field in cls.model_fields.items():
            if (v := os.getenv('CDASR_'+key.upper())) is not None:
                try: values[key] = json.loads(v)
                except ValueError: values[key] = v
        return cls(**values)

STRATEGIES = ['bm25','dense','hybrid','reranker','rewrite','multi_path','hierarchical','fixed_mmr','adaptive','dynamic_mmr','ambiguity','graph','coverage','full','full_v3','structured_baseline']
class SearchRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    query: str = Field(min_length=1,max_length=8000)
    session_id: str | None = Field(default=None,max_length=100)
    conversation_history: list[Turn] = Field(default_factory=list,max_length=50)
    retrieval_strategy: str = 'full'
    top_k: int = Field(default=20,ge=1,le=100)
    token_budget: int = Field(default=4096,ge=1,le=65536)
    feature_flags: dict[str,bool] = Field(default_factory=dict)
    debug: bool = False

class SessionState(BaseModel):
    session_id: str
    conversation_history: list[Turn] = Field(default_factory=list)
    active_business_domains: list[str] = Field(default_factory=list)
    active_business_concepts: list[str] = Field(default_factory=list)
    active_filters: dict = Field(default_factory=dict)
    active_time_range: str | None = None
    selected_tables: list[str] = Field(default_factory=list)
    previous_candidates: list[str] = Field(default_factory=list)
    rejected_interpretations: list[str] = Field(default_factory=list)
    unresolved_slots: list[str] = Field(default_factory=list)
    clarification_history: list[str] = Field(default_factory=list)
    explicit_user_constraints: dict = Field(default_factory=dict)
    context_confidence: float = 0
    structured_state: dict = Field(default_factory=dict)
    pending_clarification: dict = Field(default_factory=dict)
    retrieval_configuration: dict = Field(default_factory=dict)
