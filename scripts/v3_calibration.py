"""Train-only binary ambiguity models; threshold chosen on validation only."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import brier_score_loss,precision_recall_fscore_support
from app.data_v3 import catalog
from app.pipeline import Engine
from app.models import SearchRequest,Settings
from benchmark.v3_dataset import build

rows,_=build();engine=Engine(catalog(),Settings(cache_enabled=False,search_deadline_ms=10000));features=[]
for q in rows:
 r=engine.search(SearchRequest(query=q.current_query,conversation_history=q.conversation_history,retrieval_strategy='full_v3',token_budget=8192))
 d=r['ambiguity_dimensions'];i=r['extracted_intent']
 features.append([d['domain'],d['data_type'],d['scope'],len(i['business_domains']),len(i['unresolved_slots']),int(bool(r['selected_tables']))])
engine.close();x=np.asarray(features);y=np.array([q.is_ambiguous for q in rows],dtype=int)
train=np.array([q.split=='train' for q in rows]);val=np.array([q.split=='validation' for q in rows]);test=np.array([q.split=='test' for q in rows]);results=[]
out=Path('reports/v3/calibration');out.mkdir(parents=True,exist_ok=True);fig,ax=plt.subplots()
for name,model in [('logistic',LogisticRegression(random_state=42)),('gradient_boosting',HistGradientBoostingClassifier(max_iter=40,random_state=42,min_samples_leaf=3))]:
 model.fit(x[train],y[train]);vp=model.predict_proba(x[val])[:,1]
 thresholds=np.linspace(.1,.9,17)
 threshold=max(thresholds,key=lambda t:precision_recall_fscore_support(y[val],vp>=t,average='binary',zero_division=0)[2])
 pred=model.predict_proba(x[test])[:,1];p,r,f,_=precision_recall_fscore_support(y[test],pred>=threshold,average='binary',zero_division=0)
 ece=0.;points=[]
 for low,high in zip(np.linspace(0,1,11)[:-1],np.linspace(0,1,11)[1:]):
  mask=(pred>=low)&(pred<high if high<1 else pred<=high)
  if mask.any():
   confidence=float(pred[mask].mean());frequency=float(y[test][mask].mean());ece+=mask.mean()*abs(confidence-frequency);points.append((confidence,frequency))
 if points:ax.plot(*zip(*points),marker='o',label=name)
 results.append({'model':name,'threshold':threshold,'train_n':int(train.sum()),'validation_n':int(val.sum()),'test_n':int(test.sum()),'test_positives':int(y[test].sum()),'brier':brier_score_loss(y[test],pred),'ece':ece,'precision':p,'recall':r if y[test].sum() else None,'f1':f if y[test].sum() else None,'limitation':'Test has no ambiguity positives; discrimination NOT VERIFIED'})
ax.plot([0,1],[0,1],'--');ax.set(xlabel='Predicted probability',ylabel='Observed ambiguity');ax.legend();fig.savefig(out/'reliability.png');plt.close(fig)
pd.DataFrame(results).to_csv(out/'calibration_results.csv',index=False)
