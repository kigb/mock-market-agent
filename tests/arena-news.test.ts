import test from 'node:test';
import assert from 'node:assert/strict';
import {createGame, startGame, advance, observation, publicState, intent, newsFeed, replayAtlas, strategyEnv} from '../lib/arena/engine.ts';
import {headerSnapshot} from '../lib/arena/conversation.ts';
import {modelTools} from '../lib/arena/protocol.ts';

const start=2000, end=62000, secret='13'.repeat(32);
function fixture(){
  const game=createGame('news','host','',[{name:'A',provider:'external'},{name:'B',provider:'external'}],1000,42,secret,end-start,'hidden_center_news');
  assert.deepEqual(newsFeed(game,1000),{latestId:0,stories:[]});
  startGame(game,start);
  return game;
}

test('publication is simultaneous across seats, incremental and contains only the reported story',()=>{
  const g=fixture(), [first,second]=g.newsPlan!;
  assert.deepEqual(newsFeed(g,first.story.time-1),{latestId:0,stories:[]});
  const now=second.story.time, current=newsFeed(g,now);
  assert.deepEqual(current,{latestId:2,stories:[first.story,second.story]});
  assert.deepEqual(newsFeed(g,now,1),{latestId:2,stories:[second.story]});
  assert.deepEqual(newsFeed(g,now,2).stories,[]);
  for(const cursor of [-1,1.4,'1',null])assert.throws(()=>newsFeed(g,now,cursor),/after_id/);
  for(const a of g.agents.slice(0,2)){
    const obs=observation(g,a,now);
    assert.deepEqual(obs.news,current);
    assert.deepEqual(headerSnapshot(obs,first.story.time).news,{latestId:2,stories:[second.story]});
    assert.equal(strategyEnv(g,a,first.story.time-1).newsSeq,0);
    assert.equal(strategyEnv(g,a,now).newsSeq,2);
    assert.equal(obs.atlas.center,null);
  }
  const state=publicState(g,now);
  assert.deepEqual(state.news,current);
  assert.equal(state.newsReview,undefined);
  assert.equal(state.atlas.secret,null);
  assert.equal(state.settlementPrice,null);
  assert.ok(!JSON.stringify(state).includes(g.newsPlan!.at(-1)!.story.headline));
  for(const s of current.stories)assert.ok(Object.keys(s).every(k=>['id','time','source','headline','body','follows'].includes(k)));
  assert.ok(!modelTools(false).some(t=>t.function.name==='get_news'));
  assert.ok(modelTools(false,true).some(t=>t.function.name==='get_news'));
});

test('news changes Atlas limits at publication, a reprint preserves value, and settlement uses final C',()=>{
  const g=fixture(), plan=g.newsPlan!, base=replayAtlas(g.seed,secret,start,end,'hidden-center-v2');
  assert.equal(base.center,g.atlasCenter);
  const reprint=plan.find(e=>e.story.follows!==undefined)!;
  const prior=plan.find(e=>e.story.id===reprint.story.follows)!;
  assert.equal(reprint.center,prior.center);
  assert.ok(reprint.story.body.includes(prior.story.body));
  assert.notEqual(plan[0].center,base.center);
  assert.deepEqual(g.atlasPlan,base.plan.map(a=>{
    const active=plan.filter(e=>e.story.time<=a.time).at(-1)?.center??base.center;
    return {...a,limit:Math.max(0,Math.min(10000,a.limit-base.center+active))};
  }));
  intent(g,g.agents[0],{action:'place_order',side:'sell',price:40,quantity:2},start+1);
  intent(g,g.agents[1],{action:'place_order',side:'buy',price:40,quantity:2},start+1);
  const other=structuredClone(g);
  for(const e of plan)advance(other,e.story.time);
  advance(other,end); advance(g,end);
  assert.deepEqual(other.botTicks,g.botTicks);
  const closed=publicState(g,end),final=plan.at(-1)!.center/100;
  assert.equal(closed.settlementPrice,final);
  assert.equal(closed.atlas.center,final);
  assert.deepEqual(closed.newsReview,{initialCenter:base.center/100,path:plan.map(({story,center})=>({id:story.id,time:story.time,center:center/100}))});
  const buyer=closed.agents.find(a=>a.name==='B')!;
  assert.ok(Math.abs(buyer.pnl-2*(final-40))<1e-8);
});

test('a standing strategy can withdraw a stale bid on the first tick after publication',()=>{
  const g=createGame('news-strategy','host','',[{name:'Maker',provider:'fireworks',model:'fixture',strategyTools:true}],1000,42,secret,end-start,'hidden_center_news');
  startGame(g,start);
  intent(g,g.agents[0],{action:'set_strategy',orders:[{side:'buy',price:'0.01',quantity:'1',when:'newsSeq == 0'}],maxPosition:2},start+1);
  const publication=g.newsPlan![0].story.time;
  advance(g,publication-1);
  assert.equal(g.orders.length,1);
  advance(g,publication+500);
  assert.equal(g.orders.length,0);
  assert.equal(g.fills.length,0);
});
