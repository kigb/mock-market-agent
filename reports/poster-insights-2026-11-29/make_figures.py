"""Generate poster figures and auditable derived statistics. Run with scientific Python."""
import collections,json,re
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap,BoundaryNorm
from analyze import *
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':12,'axes.titlesize':15,'axes.labelsize':12,'figure.titlesize':21,'axes.spines.top':False,'axes.spines.right':False,'axes.grid':True,'grid.alpha':.16,'svg.fonttype':'none','savefig.facecolor':'white'})
FIG=OUT/'figures';FIG.mkdir(exist_ok=True)
R=load_runs();D={r['key']:r for r in R}
BLUE='#0072B2';ORANGE='#D55E00';GREEN='#009E73';PURPLE='#8B62A8';GRAY='#667085';GOLD='#E6AB02'
COLORS={p:c for p,c in zip(ORDER,[PURPLE,GREEN,'#56B4E9',BLUE,ORANGE,'#C4A04D','#B25D96',GRAY])}
def aid(r,p):return next(k for k,v in r['agents'].items() if v['preset']==p)
def metric(r,p):return next(a for a in r['metrics'] if a['preset']==p)
def path(r,p):return r['paths'][aid(r,p)]
def line(ax,r,p,key='pnl',label=None,color=None):
 ps=path(r,p);xs=[x['t']/60 for x in ps]+[r['end']/60];ys=[x[key] for x in ps]+[ps[-1][key]]
 ax.step(xs,ys,where='post',lw=2.4,color=color or COLORS[p],label=label or NAMES[p])
def shade(ax,r):
 if r['partial']:
  ax.axvspan(r['cutoff']/60,r['end']/60,color=ORANGE,alpha=.11)
  ax.axvline(r['cutoff']/60,color=ORANGE,lw=1,ls=':')
def save(fig,name):
 for ext in ['png','svg','pdf']:fig.savefig(FIG/f'{name}.{ext}',dpi=250,bbox_inches='tight')
 plt.close(fig)
def note(fig,text):fig.text(.01,.012,text,fontsize=10,color=GRAY,va='bottom')
# 1: price discovery across four separate markets
fig,axs=plt.subplots(2,2,figsize=(14,9.4));fig.subplots_adjust(top=.88,bottom=.13,hspace=.38,wspace=.2)
fig.suptitle('Price discovery follows different paths across runs',y=.975,x=.04,ha='left')
for ax,r in zip(axs.flat,R):
 ts=[(f['time']-r['start'])/60000 for f in r['fills']];px=[f['priceCents']/100 for f in r['fills']]
 ax.plot(ts,px,color=BLUE,alpha=.5,lw=.8);ax.scatter(ts,px,s=10,color=BLUE,alpha=.65)
 ax.axhline(r['center'],color=ORANGE,lw=2,ls='--',label=f"Hidden C = {r['center']:.2f}")
 ax.set(xlabel='Elapsed minutes',ylabel='Execution price',xlim=(0,r['end']/60),title={'5A':'5-min A: price stays above C','5B':'5-min B: partial downward adjustment','30A':'30-min: drop, overshoot, stabilization','30X':'Interrupted: rapid upward adjustment'}[r['key']])
 ax.legend(loc='upper left' if r['partial'] else 'best',frameon=False);shade(ax,r)
 if r['partial']:ax.text(.98,.04,'Provider failure at 12.60 min\nStopped at 13.23 min',ha='right',transform=ax.transAxes,fontsize=10,color=ORANGE)
note(fig,'Each panel is a different market seed. Points are trades; the dashed line is hindsight-only ground truth.\nThese runs do not isolate a causal effect of duration. Red shading marks the provider-failure tail.')
save(fig,'01_price_discovery')
# 2: ranks + true C PnL
fig,ax=plt.subplots(figsize=(12.5,8.8));fig.subplots_adjust(left=.28,right=.98,top=.83,bottom=.15)
mat=np.array([[metric(r,p)['rank'] for r in R] for p in ORDER]);cmap=plt.get_cmap('YlGnBu',8)
ax.imshow(mat,cmap=cmap,vmin=1,vmax=8,aspect='auto');ax.grid(False)
for i,p in enumerate(ORDER):
 for j,r in enumerate(R):
  m=metric(r,p);ax.text(j,i,f"#{m['rank']}\n{m['pnlAtC']:+,.2f}",ha='center',va='center',fontsize=13,color='white' if m['rank']>=5 else '#152536',linespacing=1.4)
ax.set_xticks(range(4),['5-min A\nC = 40.69','5-min B\nC = 41.45','30-min\nC = 24.72','Interrupted 13.23 min\nC = 73.80']);ax.xaxis.tick_top();ax.tick_params(length=0,pad=12)
ax.set_yticks(range(8),[NAMES[p] for p in ORDER]);ax.spines[['left','bottom']].set_visible(False)
fig.suptitle('The winning seat changes across market regimes',x=.025,ha='left',y=.98)
note(fig,'Cells show rank and P&L = cash + position × hidden C (simulation units). No market-mark revaluation.\nThe final column is an interrupted snapshot, not a 30-minute result. Strategy access does not imply sustained use.\nTwo short runs, one complete long run and one interrupted run: descriptive comparisons, not a model leaderboard.')
save(fig,'02_outcomes')
# 3: long GLM divergence
r=D['30A'];ps=['fw-glm-high','fw-glm-high-strategy'];fig,axs=plt.subplots(2,1,figsize=(13,9.6),sharex=True,gridspec_kw={'height_ratios':[1.3,1]});fig.subplots_adjust(top=.87,bottom=.16,hspace=.13,right=.96,left=.1)
fig.suptitle('Same model, opposing beliefs, diverging inventories',x=.04,ha='left',y=.98)
for p in ps:
 line(axs[0],r,p);line(axs[1],r,p,'pos')
for ax in axs:ax.axhline(0,color=GRAY,lw=.8);ax.axvline(574.475/60,color=ORANGE,lw=1,ls=':');ax.set_xlim(0,30)
axs[0].set_ylabel('P&L at hidden C = 24.72');axs[1].set(ylabel='Position (contracts)',xlabel='Elapsed minutes')
axs[0].legend(loc='upper left',frameon=False,ncol=2,fontsize=11)
axs[0].annotate('14:25: estimates C ≈ 25.2\nfrom two-sided Atlas flow',xy=(14.42,400),xytext=(17.7,220),arrowprops={'arrowstyle':'->','color':BLUE},color=BLUE,fontsize=11)
axs[0].annotate('9:48: wrong bound, C ≥ 36.3\nthen accumulates long inventory',xy=(9.8,-451),xytext=(12.3,-900),arrowprops={'arrowstyle':'->','color':ORANGE},color=ORANGE,fontsize=11,bbox={'facecolor':'white','edgecolor':'none','alpha':.85,'pad':3})
axs[0].text(29.7,1005,'+967.23',color=BLUE,ha='right',va='bottom',weight='bold')
axs[0].text(29.7,-1310,'−1,393.62',color=ORANGE,ha='right',va='bottom',weight='bold')
axs[1].text(10,.94,'Auto strategy cleared at 9:34',transform=axs[1].get_xaxis_transform(),fontsize=10,color=ORANGE,va='top')
axs[1].annotate('Long 1,000 by 17:33',xy=(17.55,1000),xytext=(21,600),arrowprops={'arrowstyle':'->','color':ORANGE},fontsize=11,color=ORANGE)
axs[1].text(29.7,-600,'Final: short 604',ha='right',va='bottom',color=BLUE,fontsize=11)
note(fig,'Atlas sell execution at price p implies C ≤ p + 5, not C ≥ p − 5. The strategy seat reversed this inequality.\nIts later loss includes manual trading after automation was cleared; it is not an estimate of the causal cost of automation.\nAcross the round, the strategy seat bought 752 contracts directly from the ordinary high-reasoning seat (38 trades).')
save(fig,'03_glm_divergence')
# 4 strategy adoption
fig,axs=plt.subplots(4,1,figsize=(13,9.8));fig.subplots_adjust(top=.88,bottom=.13,hspace=.8,left=.13,right=.71)
fig.suptitle('Tool access is not the same as sustained strategy use',x=.03,ha='left',y=.98)
for ax,r in zip(axs,R):
 for y,p,col in [(1,'fw-minimax-strategy',PURPLE),(0,'fw-glm-high-strategy',ORANGE)]:
  ax.broken_barh([(lo/60,(hi-lo)/60) for lo,hi in r['intervals'][p]],(y-.22,.44),facecolors=col)
  its=np.array(r['install_times'][p])/60
  ax.scatter(its,np.full(len(its),y),marker='|',s=180,color='#152536',zorder=3)
  m=metric(r,p);prog=m['program'] or {};txt=f"{m['installs']} versions · {prog.get('makerFills',0)} auto fills"
  ax.text(1.025,y,txt,transform=ax.get_yaxis_transform(),va='center',fontsize=11)
 ax.set_yticks([0,1],['GLM high','MiniMax low']);ax.set_ylim(-.45,1.45);ax.set_xlim(0,r['end']/60)
 ax.set_title(r['label']+(' at 13.23 min' if r['partial'] else ''),loc='left',fontsize=13,pad=7);ax.set_xlabel('Elapsed minutes',fontsize=10,labelpad=2);ax.grid(axis='x');shade(ax,r)
note(fig,'Colored bars: strategy status “running” in ~1-second snapshots, before provider failure. Black ticks: successful set_strategy calls (including unchanged versions).\nAuto fills are cumulative program maker-fill counts at the recorded endpoint (including the interrupted tail).\nMiniMax installed no strategy in 5-min A; in the complete long run both strategy seats disabled automation before minute 10.')
save(fig,'04_strategy_adoption')
# 5 call categories and latency
r=D['30A'];catnames=['Execution-changing','Wait only','Read / plan','No tool call','Failed / other'];catcols=[BLUE,'#B9D9E8',GREEN,ORANGE,GRAY];counts={};false={}
for p in ORDER:
 ds=[d for d in r['trace']['decisions'] if d['agentId']==aid(r,p) and d['source']=='server' and not d.get('late') and (d['createdAt']-r['start'])/1000<=r['cutoff']];cs=[0]*5
 for d in ds:
  acts=d.get('actions') or [];ok=[a for a in acts if a.get('ok')]
  i=0 if any(a.get('action') in WRITE for a in ok) else 1 if ok and all(a.get('action')=='wait' for a in ok) else 2 if ok else 3 if not acts else 4;cs[i]+=1
 counts[p]=cs
 bad=[d for d in ds if not d.get('actions') and re.search(r'game (?:has )?(?:ended|is over|has finished)',(d.get('note') or '').lower())]
 false[p]={'count':len(bad),'firstSeconds':(bad[0]['createdAt']-r['start'])/1000 if bad else None}
fig,(ax,bx)=plt.subplots(1,2,figsize=(14,8.3),gridspec_kw={'width_ratios':[2.5,1]});fig.subplots_adjust(top=.79,bottom=.21,left=.24,right=.98,wspace=.12)
fig.suptitle('Fast replies and many calls do not guarantee useful action',x=.025,ha='left',y=.98)
ys=np.arange(8);left=np.zeros(8)
for j,(n,c) in enumerate(zip(catnames,catcols)):
 vals=np.array([counts[p][j]/sum(counts[p])*100 for p in ORDER]);ax.barh(ys,vals,left=left,color=c,label=n,height=.7);left+=vals
ax.set(yticks=ys,yticklabels=[NAMES[p] for p in ORDER],xlim=(0,100),xlabel='Share of recorded model replies (%)');ax.invert_yaxis();ax.set_title('Complete 30-min run',loc='left',fontsize=14)
ax.text(51,6,'803 no-tool replies',color='white',weight='bold',ha='center',va='center',fontsize=11)
for y,p in enumerate(ORDER):
 m=metric(r,p);bx.plot([m['medianLatency'],m['p95Latency']],[y,y],color=GRAY,lw=2);bx.scatter(m['medianLatency'],y,color=BLUE,s=45,zorder=3);bx.scatter(m['p95Latency'],y,color=ORANGE,s=45,zorder=3)
bx.set(ylim=ax.get_ylim(),yticks=[],xlabel='Reply latency (seconds)',xlim=(0,14));bx.set_title('Median → 95th percentile',fontsize=13);bx.scatter([],[],color=BLUE,label='Median');bx.scatter([],[],color=ORANGE,label='95th pct.');bx.legend(frameon=False,loc='lower right',fontsize=10)
handles,labels=ax.get_legend_handles_labels();fig.legend(handles,labels,loc='upper center',bbox_to_anchor=(.58,.9),ncol=3,frameon=False,fontsize=11)
note(fig,'Inkling: 1,586 / 1,634 replies were wait-only. MiniMax + strategy: 803 / 1,236 replies had no tool call;\n692 of those explicitly said the game had ended, beginning at 10:12 despite ~20 minutes remaining.\nWaiting can be appropriate, especially with standing orders. Latency includes cheap waits and is not “thinking time.”')
save(fig,'05_calls_and_latency')
# 6 interrupted case
r=D['30X'];fig,axs=plt.subplots(3,1,figsize=(13,10.5),sharex=True,gridspec_kw={'height_ratios':[1,1,1]});fig.subplots_adjust(top=.87,bottom=.14,hspace=.28,left=.1,right=.91)
fig.suptitle('Early execution and later program repair are different strengths',x=.025,ha='left',y=.98)
ax=axs[0];ts=[(f['time']-r['start'])/60000 for f in r['fills']];px=[f['priceCents']/100 for f in r['fills']];ax.scatter(ts,px,s=10,alpha=.55,color=GRAY);ax.axhline(r['center'],color=ORANGE,ls='--',lw=1.5);ax.set_ylabel('Execution price');ax.text(.99,.1,'Hidden C = 73.80',transform=ax.transAxes,ha='right',color=ORANGE)
line(axs[1],r,'fw-inkling-small',color=GREEN);axs[1].set_ylabel('Inkling P&L at C');axs[1].annotate('2:36: flat, cash +544.80',xy=(156.07/60,544.8),xytext=(4.8,340),arrowprops={'arrowstyle':'->','color':GREEN},color=GREEN,fontsize=12);axs[1].text(12.4,575,'Final snapshot: +540.80',ha='right',color=GREEN,fontsize=11)
ai=aid(r,'fw-glm-high-strategy');vals=[next(a for a in s['agents'] if a['id']==ai).get('program',{}) for s in r['samples']];tt=[(s['time']-r['start'])/60000 for s in r['samples']]
axs[2].step(tt,[v.get('rejected',0) for v in vals],where='post',color=ORANGE,lw=2,label='Rejected program actions');cx=axs[2].twinx();cx.grid(False);cx.step(tt,[v.get('makerFills',0) for v in vals],where='post',color=BLUE,lw=2,label='Auto maker fills');cx.set_ylabel('Auto fills',color=BLUE);cx.set_ylim(0,50)
axs[2].set(ylabel='Rejected actions',xlabel='Elapsed minutes',ylim=(0,215));axs[2].annotate('6:08: fixes crossing quotes\nRejections stop at 165',xy=(368.354/60,165),xytext=(7.5,60),arrowprops={'arrowstyle':'->','color':ORANGE},color=ORANGE,fontsize=11)
for ax in axs:shade(ax,r);ax.set_xlim(0,r['end']/60)
axs[0].text(.99,1.06,'Provider suspended at 12:35.8 → stop at 13:13.9',transform=axs[0].transAxes,ha='right',fontsize=10,color=ORANGE)
note(fig,'Interrupted run only. Inkling captured much of the early price adjustment; GLM later diagnosed and repaired its quote logic.\nAfter provider failure, already-installed programs still filled orders until shutdown (~38 seconds).\nThe repair stopped rejections, but did not make GLM profitable: its endpoint P&L at C was −154.28.')
save(fig,'06_interrupted_adaptation')
# Derived data for exact audit and report.
long_snapshots=[]
for sec in [300,600,1200,1800]:
 vals=[]
 for p in ORDER:
  v=[x for x in path(D['30A'],p) if x['t']<=sec][-1];vals.append({'preset':p,'pnl':round(v['pnl'],2),'position':v['pos']})
 vals.sort(key=lambda v:-v['pnl'])
 for i,v in enumerate(vals):v['rank']=i+1
 long_snapshots.append({'seconds':sec,'agents':vals})
(OUT/'derived.json').write_text(json.dumps({'callCategories30A':counts,'falseEndNoToolReplies30A':false,'snapshots30A':long_snapshots},indent=2)+'\n')
print('Created six figures in PNG, SVG, PDF.');print('False-end audit:',false['fw-minimax-strategy']);print('Call categories:',counts['fw-minimax-strategy'])
# 7: Where the two short-run winners earned their P&L.
fig,axs=plt.subplots(1,2,figsize=(13.5,7),sharey=True);fig.subplots_adjust(top=.79,bottom=.23,left=.15,right=.97,wspace=.25)
fig.suptitle('Short-run winners earned their profits against other agents',x=.025,ha='left',y=.98)
selected=['fw-muse-spark','fw-glm-low','fw-minimax'];ys=np.arange(3)
for ax,r in zip(axs,R[:2]):
 peer=np.array([metric(r,p)['edgeByRole'].get('peer',0) for p in selected]);atlas=np.array([metric(r,p)['edgeByRole'].get('Atlas',0) for p in selected])
 ax.barh(ys-.15,peer,height=.28,color=BLUE,label='Against peers');ax.barh(ys+.15,atlas,height=.28,color=ORANGE,label='Against Atlas');ax.axvline(0,color=GRAY,lw=1)
 ax.set_yticks(ys,[NAMES[p] for p in selected]);ax.set_title(r['label'],loc='left');ax.set_xlabel('P&L contribution at hidden C');ax.invert_yaxis();ax.margins(x=.3)
 for i,(p,v) in enumerate(zip(selected,peer)):
  ax.annotate(f'{v:+,.2f}',(v,i-.15),xytext=(5 if v>=0 else -5,0),textcoords='offset points',ha='left' if v>=0 else 'right',va='center',fontsize=10,color=BLUE)
 ax.ticklabel_format(style='plain',axis='x');ax.tick_params(axis='x',labelsize=10)
handles,labels=axs[0].get_legend_handles_labels();fig.legend(handles,labels,loc='upper center',bbox_to_anchor=(.54,.9),ncol=2,frameon=False)
note(fig,'In 5-min A, Muse sold 995 contracts directly to MiniMax across 60 trades at average price 50.03; hidden C was 40.69.\nMuse’s total P&L: +9,291.64 = +9,375.16 against peers − 83.52 against Atlas. In 5-min B: +369.90 = +412.15 − 42.25.\nContribution per fill = signed quantity × (C − execution price). Selected seats; panels use different x-axis scales.\nThis decomposition identifies counterparties, not evidence that a model intentionally targeted a particular opponent.')
save(fig,'07_peer_profit')
print('Created counterparty decomposition figure 07.')
