"""Actual pinned tokenizer comparison with chat-template overhead."""
import os,json
from pathlib import Path
os.environ.setdefault('HF_HOME',str(Path('artifacts/hf').resolve()))
os.environ['HF_HUB_OFFLINE']='1'
from app.models import Settings
from app.data_v3 import catalog
from benchmark.v3_dataset import build
from benchmark.v3_runner import run

q,_=build();revisions=json.loads(Path('reports/v3/model_revisions.json').read_text());name='Qwen/Qwen2.5-0.5B-Instruct'
settings=Settings(cache_enabled=False,token_budget=8192,tokenizer_id=name,tokenizer_revision=revisions[name],generation_reserve=512,search_deadline_ms=10000)
flags={'v3_'+name:False for name in ['per_group','routing','group_rerank','hypothetical_schema','selection','fallback','preservation']}
run(catalog(),q,'reports/v3/actual_tokens',settings,[{'name':'structured_fixed@2','strategy':'structured_baseline','k':2},{'name':'structured_fixed@20','strategy':'structured_baseline','k':20},{'name':'simple_contract@2','strategy':'full_v3','k':2,'flags':flags},{'name':'full_v3','strategy':'full_v3'}])
