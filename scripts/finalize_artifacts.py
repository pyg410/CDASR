"""Normalize non-finite metric values to JSON null and consolidate scale evidence."""
import json
import math
from pathlib import Path
import pandas as pd

def clean(value):
    if isinstance(value,float) and not math.isfinite(value):return None
    if isinstance(value,dict):return {k:clean(v) for k,v in value.items()}
    if isinstance(value,list):return [clean(v) for v in value]
    return value

def main():
    for path in Path('reports').rglob('*.jsonl'):
        rows=[clean(json.loads(line)) for line in path.read_text().splitlines() if line.strip()]
        path.write_text(''.join(json.dumps(r,ensure_ascii=False,allow_nan=False)+'\n' for r in rows))
    rows=[]
    for size in ['small','medium','large','xl']:
        path=Path('reports/scale')/size/'benchmark_summary.csv'
        if path.exists():
            frame=pd.read_csv(path);frame['scale']=size;frame['catalog_count']=json.loads((path.parent/'manifest.json').read_text())['catalog_count'];rows.extend(frame.to_dict('records'))
    pd.DataFrame(rows).to_csv('reports/scale_results.csv',index=False)
    print('JSON null normalization and scale consolidation complete')
if __name__=='__main__':main()
