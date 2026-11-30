"""Reconcile complete fills and summarize the two requested live experiments."""
import collections,gzip,json,statistics,sys
from pathlib import Path

def analyze(root):
    with gzip.open(root/'round-trace.json.gz','rt') as f:v=json.load(f)
    state=v['results'];start=state['startedAt'];end=state['endsAt'];center=state['settlementPrice']
    agents={a['id']:a for a in state['agents']};fills=[json.loads(x) for x in (root/'fills.ndjson').read_text().splitlines()]
    assert len({f['id'] for f in fills})==len(fills),'Duplicate fill IDs'
    assert sum(f['quantity'] for f in fills)==state['volume'],'Incomplete fill archive'
    balances={aid:[0,0] for aid in agents};history={aid:[] for aid in agents}
    for f in sorted(fills,key=lambda f:(f['time'],f['id'])):
        sign=1 if f['side']=='buy' else -1
        for aid,direction in [(f['taker'],sign),(f['maker'],-sign)]:
            if aid not in balances:continue
            b=balances[aid];b[0]+=direction*f['quantity'];b[1]-=direction*f['quantity']*f['priceCents']
            history[aid].append({'seconds':(f['time']-start)/1000,'position':b[0],'pnlAtFinalC':b[1]/100+b[0]*center})
    seats=[]
    for aid,a in agents.items():
        pos,cash=balances[aid];assert pos==a['position'],f"Position mismatch: {a['name']}";assert abs(cash/100-a['cash'])<1e-7,f"Cash mismatch: {a['name']}"
        assert abs(cash/100+pos*center-a['pnl'])<1e-6,f"P&L mismatch: {a['name']}"
        ds=[d for d in v['decisions'] if d['agentId']==aid and d['source']=='server'];successful=[d for d in ds if not any(x.get('action')=='provider_error' for x in d['actions'])]
        lat=[d['llmMs']/1000 for d in successful if d.get('llmMs') is not None]
        errors=collections.Counter(x.get('error','unknown') for d in ds for x in d['actions'] if x.get('ok') is False)
        tools=collections.Counter(x.get('action') for d in ds for x in d['actions'] if x.get('ok'))
        installs=[x for d in ds for x in d['actions'] if x.get('action')=='set_strategy' and x.get('ok')]
        auto=[d for d in v['decisions'] if d['agentId']==aid and d['source']=='strategy']
        autoerr=collections.Counter(x.get('error','unknown') for d in auto for x in d['actions'] if x.get('ok') is False)
        seats.append({'name':a['name'],'model':a['model'],'preset':a.get('preset'),'strategyTools':bool(a.get('strategyTools')),'pnl':a['pnl'],'finalPosition':a['position'],'filledQuantity':a['filledQuantity'],'calls':a['calls'],'serverRecords':len(ds),'successfulReplies':len(successful),'emptyActionReplies':sum(not d['actions'] for d in successful),'medianSuccessfulReplySeconds':statistics.median(lat) if lat else None,'successfulToolCalls':dict(tools),'providerAndToolErrors':dict(errors),'strategyInstalls':len(installs),'program':a.get('program'),'automaticErrors':dict(autoerr),'promptTokens':a['promptTokens'],'completionTokens':a['completionTokens'],'cachedPromptTokens':a.get('cachedPromptTokens'),'reconciled':True})
    report={'gameId':state['id'],'durationSeconds':state['durationMs']/1000,'settlementPrice':center,'fills':len(fills),'contracts':state['volume'],'allBalancesReconciled':True,'seats':sorted(seats,key=lambda a:-a['pnl']),'limitations':['Single round per duration, with different random markets; not evidence of a causal duration effect.','P&L curves use the same final revealed C for every point; this is retrospective valuation, not information available to models.','Strategy tools are optional; compare actual installations and automated fills, not seat labels alone.']}
    (root/'analysis.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    (root/'pnl-traces.json').write_text(json.dumps({'center':center,'durationSeconds':state['durationMs']/1000,'seats':[{'name':agents[aid]['name'],'points':points} for aid,points in history.items()]}))
    print(json.dumps({k:report[k] for k in ['gameId','durationSeconds','fills','contracts','allBalancesReconciled']}))
    print(json.dumps([{'name':a['name'],'pnl':a['pnl'],'calls':a['calls'],'installs':a['strategyInstalls']} for a in report['seats']],ensure_ascii=False))
    return report
if __name__=='__main__':
    for root in sys.argv[1:]:analyze(Path(root))
