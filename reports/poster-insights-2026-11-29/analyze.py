"""Reproducible, read-only analysis of four recent arena runs; no provider calls."""
import collections,gzip,json,math,pathlib,statistics
import numpy as np
ROOT=pathlib.Path(__file__).resolve().parents[2]
OUT=pathlib.Path(__file__).resolve().parent
SPECS=[('5A','5-min A','2026-11-29-inkling-glm-5min',False),('5B','5-min B','2026-11-29-inkling-glm-5min-repeat2',False),('30A','30-min','2026-11-29-inkling-glm-30min',False),('30X','Interrupted','2026-11-29-inkling-glm-30min-repeat2-aborted',True)]
NAMES={'fw-deepseek-flash':'DeepSeek Flash / off','fw-glm-low':'GLM / low','fw-minimax':'MiniMax / low','fw-minimax-strategy':'MiniMax / low + strategy','fw-inkling-small':'Inkling / low','fw-muse-spark':'Muse / medium','fw-glm-high':'GLM / high','fw-glm-high-strategy':'GLM / high + strategy'}
ORDER=['fw-muse-spark','fw-inkling-small','fw-glm-low','fw-glm-high','fw-glm-high-strategy','fw-minimax','fw-minimax-strategy','fw-deepseek-flash']
WRITE={'place_order','replace_order','cancel_order','cancel_all','set_strategy','clear_strategy'}
def read_run(spec):
 key,label,folder,partial=spec;p=ROOT/'reports/arena-logs'/folder
 with gzip.open(p/('partial-trace.json.gz' if partial else 'round-trace.json.gz'),'rt') as f:t=json.load(f)
 s=t['results'];start=s['startedAt'];end=s['durationMs']/1000
 c=json.load(open(OUT/'interrupted-ground-truth.json'))['center'] if partial else s['settlementPrice']
 cutoff=end
 if partial:
  aborted=json.load(open(p/'aborted.json'));end=aborted['elapsedAtLastSnapshotSeconds'];cutoff=aborted['firstProviderSuspensionSeconds']
 fills=sorted(map(json.loads,(p/'fills.ndjson').read_text().splitlines()),key=lambda f:(f['time'],f['id']))
 samples=list(map(json.loads,(p/'market-samples.ndjson').read_text().splitlines()))
 agents={a['id']:a for a in s['agents']};paths={aid:[{'t':0,'pnl':0.,'pos':0,'cash':0.}] for aid in agents};edge={aid:collections.defaultdict(float) for aid in agents};peer=collections.defaultdict(lambda:[0,0.,0])
 for f in fills:
  ts=(f['time']-start)/1000;sign=1 if f['side']=='buy' else -1;price=f['priceCents']/100;q=f['quantity']
  for aid,d,role,other in [(f['taker'],sign,'taker',f['maker']),(f['maker'],-sign,'maker',f['taker'])]:
   if aid not in agents:continue
   prev=paths[aid][-1];pos=prev['pos']+d*q;cash=prev['cash']-d*q*price
   paths[aid].append({'t':ts,'pnl':cash+pos*c,'pos':pos,'cash':cash})
   edge[aid][role]+=d*q*(c-price);edge[aid]['Atlas' if other=='$atlas' else 'peer']+=d*q*(c-price)
  buyer=f['taker'] if sign==1 else f['maker'];seller=f['maker'] if sign==1 else f['taker'];pair=(buyer,seller);peer[pair][0]+=q;peer[pair][1]+=q*price;peer[pair][2]+=1
 assert sum(f['quantity'] for f in fills)==s['volume']
 for aid,a in agents.items():
  last=paths[aid][-1];assert last['pos']==a['position'] and abs(last['cash']-a['cash'])<1e-6
  if not partial:assert abs(last['pnl']-a['pnl'])<1e-6
 ds=[d for d in t['decisions'] if d['source']=='server' and (d['createdAt']-start)/1000<=cutoff and not d.get('late')]
 metrics=[];intervals={};install_times={}
 for aid,a in agents.items():
  rows=[d for d in ds if d['agentId']==aid];acts=lambda d:[x for x in (d.get('actions') or []) if x.get('ok')]
  lat=[d['llmMs']/1000 for d in rows if d.get('llmMs') is not None];reason=[len(d['reasoning']) for d in rows if d.get('reasoning')]
  err=collections.Counter(x.get('error','') for d in rows for x in (d.get('actions') or []) if x.get('ok') is False)
  ints=[]
  for sample,nxt in zip(samples,samples[1:]):
   av=next(x for x in sample['agents'] if x['id']==aid)
   lo=max(0,(sample['time']-start)/1000);hi=min(cutoff,(nxt['time']-start)/1000)
   if hi<=lo:continue
   if av.get('program',{}).get('status')=='running':
    if ints and abs(ints[-1][1]-lo)<.001:ints[-1][1]=hi
    else:ints.append([lo,hi])
  intervals[a['preset']]=ints
  installs=[d for d in rows if any(x.get('action')=='set_strategy' and x.get('ok') for x in (d.get('actions') or []))]
  install_times[a['preset']]=[(d['executionTime']-start)/1000 for d in installs]
  before=[x for x in paths[aid] if x['t']<=cutoff][-1]
  write=sum(any(x.get('action') in WRITE for x in acts(d)) for d in rows)
  wait=sum(bool(acts(d)) and all(x.get('action')=='wait' for x in acts(d)) for d in rows)
  metrics.append({'preset':a['preset'],'name':NAMES[a['preset']],'pnlAtC':paths[aid][-1]['pnl'],'pnlAtFirstFailure':before['pnl'],'position':paths[aid][-1]['pos'],'filledQuantity':a['filledQuantity'],'recordedCallsBeforeCutoff':len(rows),'medianLatency':float(np.median(lat)) if lat else None,'p90Latency':float(np.percentile(lat,90)) if lat else None,'p95Latency':float(np.percentile(lat,95)) if lat else None,'meanLatency':float(np.mean(lat)) if lat else None,'latencySumSeconds':sum(lat),'reasoningRecords':len(reason),'medianNonemptyReasoningCharacters':float(np.median(reason)) if reason else 0,'executionChangingReplies':write,'waitOnlyReplies':wait,'successfulSetStrategyReplies':len(installs),'installs':len({x['version'] for d in installs for x in (d.get('actions') or []) if x.get('action')=='set_strategy' and x.get('ok') and x.get('version') is not None}),'program':a.get('program'),'enabledSecondsApproxBeforeCutoff':sum(hi-lo for lo,hi in ints),'errors':dict(err),'edgeByRole':dict(edge[aid])})
 ranks={a['preset']:i+1 for i,a in enumerate(sorted(metrics,key=lambda a:-a['pnlAtC']))}
 for a in metrics:a['rank']=ranks[a['preset']]
 return dict(key=key,label=label,folder=folder,partial=partial,start=start,end=end,cutoff=cutoff,center=c,state=s,trace=t,fills=fills,samples=samples,agents=agents,paths=paths,metrics=metrics,intervals=intervals,install_times=install_times,peer=peer)
def load_runs():return [read_run(s) for s in SPECS]
def main():
 runs=load_runs();report=[]
 for r in runs:
  report.append({k:r[k] for k in ['key','label','folder','partial','end','cutoff','center','metrics','intervals','install_times']})
  print(r['key'],'C',r['center'],'end',round(r['end'],2))
  for a in sorted(r['metrics'],key=lambda a:a['rank']):
   print(a['rank'],a['name'],round(a['pnlAtC'],2),'calls',a['recordedCallsBeforeCutoff'],'lat50/95',round(a['medianLatency'],2),round(a['p95Latency'],2),'reasoning',a['reasoningRecords'],a['medianNonemptyReasoningCharacters'],'write/wait',a['executionChangingReplies'],a['waitOnlyReplies'],'enabled',round(a['enabledSecondsApproxBeforeCutoff']))
 (OUT/'metrics.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
if __name__=='__main__':main()
