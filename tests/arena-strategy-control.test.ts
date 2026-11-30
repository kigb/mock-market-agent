import test from 'node:test';
import assert from 'node:assert/strict';
import {createGame,startGame,intent,advance,observation,strategyView,type Game,type Intent} from '../lib/arena/engine.ts';
import {leanToolResult,headerSnapshot} from '../lib/arena/conversation.ts';
import {compileProgram,strategyWarnings} from '../lib/arena/strategy.ts';
import {modelTools} from '../lib/arena/protocol.ts';
test('hosted strategy tool schema exposes the order protections accepted by the engine',()=>{
 const tool=modelTools(true).find(t=>t.function.name==='set_strategy')!;
 const orders=tool.function.parameters.properties.orders as any;
 for(const flag of ['reduceOnly','postOnly']){
  assert.equal(orders.items.properties[flag].type,'boolean');
  assert.ok(!orders.items.required.includes(flag));
 }
});
const SECRET='00112233445566778899aabbccddeeff00112233445566778899aabbccddeeff';
function game(mode:'hidden_center'|'market_relative'='hidden_center'){
 const g=createGame('g','h','',[{name:'Coder',provider:'fireworks',model:'m',strategyTools:true},{name:'Other',provider:'external'}],1000,42,SECRET,60_000,mode);
 startGame(g,2000);g.atlasPlan=[];return g;
}
const act=(g:Game,a:Game['agents'][number],input:Intent,t:number)=>{advance(g,t);return intent(g,a,input,t) as any;};
const program=(extra:object={})=>({action:'set_strategy' as const,orders:[{side:'buy',price:'10',quantity:'5',...extra}],maxPosition:20});
test('closing guards warn about oversize exits unless reduce-only protection is enabled',()=>{
 for(const [side,when] of [['sell','position>0 && remainingMs>60000'],['buy','remainingMs>5000 && position<0']]){
  const spec={orders:[{side,when,price:'58.5',quantity:'3'}],maxPosition:8};
  assert.match(strategyWarnings(compileProgram(spec,100))[0],/does not cap quantity/);
  assert.deepEqual(strategyWarnings(compileProgram({...spec,orders:[{...spec.orders[0],reduceOnly:true}]},100)),[]);
 }
});
function short(g:Game,size=4){const [a,b]=g.agents;act(g,b,{action:'place_order',side:'buy',price:10,quantity:size},2100);act(g,a,{action:'place_order',side:'sell',price:10,quantity:size},2110);assert.equal(a.position,-size);}

test('manual replacement of a strategy order pauses its slot, without duplicating the cover',()=>{
 const g=game(),[a]=g.agents;short(g);act(g,a,program(),2200);advance(g,2500);
 const old=g.orders.find(o=>o.agentId===a.id)!;
 const result=act(g,a,{action:'replace_order',orderId:old.id,side:'buy',price:10,quantity:4},2600);
 assert.deepEqual(result.strategySlotsPaused,[0]);advance(g,4000);
 assert.deepEqual(g.orders.filter(o=>o.agentId===a.id).map(o=>[o.id,o.quantity]),[[result.orderId,4]]);
 assert.deepEqual(leanToolResult({ok:true,result}).result.strategySlotsPaused,[0]);
 assert.equal(strategyView(g,a,4000).strategy!.orders[0].paused,true);
 const cleared=act(g,a,{action:'clear_strategy'},4100);assert.equal(cleared.canceled,0,'manual replacement is owned by the model');
});

test('failed manual replacement leaves the strategy slot and FIFO intact',()=>{
 const g=game(),[a]=g.agents;act(g,a,program(),2200);advance(g,2500);const old=g.orders[0];
 assert.throws(()=>act(g,a,{action:'replace_order',orderId:old.id,side:'buy',price:101,quantity:4},2600));
 advance(g,3000);assert.equal(g.orders[0].id,old.id);assert.equal(a.auto!.slots[0].paused,undefined);
});

test('manual cancel and cancel-all pause slots, including slots waiting for their first tick',()=>{
 const g=game(),[a]=g.agents;act(g,a,program(),2200);advance(g,2500);
 act(g,a,{action:'cancel_order',orderId:g.orders[0].id},2600);advance(g,3000);assert.equal(g.orders.length,0);
 act(g,a,program(),3100);advance(g,3500);assert.equal(g.orders.length,1,'explicit reinstall resumes paused slots');
 act(g,a,{action:'cancel_all'},3600);advance(g,4000);assert.equal(g.orders.length,0);
 const h=game(),[b]=h.agents;act(h,b,program(),2200);const canceled=act(h,b,{action:'cancel_all'},2300);
 assert.equal(canceled.canceled,0);assert.deepEqual(canceled.strategySlotsPaused,[0]);advance(h,3000);assert.equal(h.orders.length,0);
});

test('identical reinstall preserves queue priority and records its idempotent receipt',()=>{
 const g=game(),[a,b]=g.agents;act(g,a,program(),2200);advance(g,2500);const old=g.orders[0];
 act(g,b,{action:'place_order',side:'buy',price:10,quantity:1},2600);
 advance(g,2700);const r:any=intent(g,a,{...program(),note:'new explanation'},2700,'same-program');
 assert.equal(r.unchanged,true);assert.equal(r.version,1);assert.ok(g.receipts.some(x=>x.id==='same-program'));
 advance(g,3000);assert.equal(g.orders[0].id,old.id);assert.equal(g.orders[0].time,2500);
});

test('strategy recovers from the 50-open-order limit without changing its formula',()=>{
 const g=game(),[a]=g.agents;
 for(let i=0;i<50;i++)act(g,a,{action:'place_order',side:'sell',price:100,quantity:1},2100+Math.floor(i/10)*1000);
 act(g,a,program(),6200);advance(g,6500);assert.match(a.auto!.lastError!,/50 open orders/);
 act(g,a,{action:'cancel_order',orderId:g.orders[0].id},6600);advance(g,7000);
 assert.equal(g.orders.filter(o=>o.agentId===a.id&&o.side==='buy').length,1);assert.equal(a.auto!.lastError,undefined);
});

for(const mode of ['hidden_center','market_relative'] as const){
 test(`reduce-only strategy closes four with a five-contract formula without reversal (${mode})`,()=>{
  const g=game(mode),[a,b]=g.agents;short(g);act(g,a,program({reduceOnly:true,when:'position<0'}),2200);advance(g,2500);
  assert.equal(g.orders[0].quantity,4);assert.equal(g.orders[0].reduceOnly,true);
  act(g,b,{action:'place_order',side:'sell',price:10,quantity:10},2600);
  assert.equal(a.position,0);advance(g,3500);assert.equal(g.orders.filter(o=>o.agentId===a.id).length,0);
 });
}

test('a resting reduce-only quote shrinks after a separate manual fill before the next tick',()=>{
 const g=game(),[a,b]=g.agents;short(g);act(g,a,program({reduceOnly:true}),2200);advance(g,2500);
 act(g,b,{action:'place_order',side:'sell',price:11,quantity:2},2600);
 act(g,a,{action:'place_order',side:'buy',price:11,quantity:2,timeInForce:'IOC'},2610);
 assert.equal(a.position,-2);assert.equal(g.orders.find(o=>o.agentId===a.id)!.quantity,2);
 act(g,b,{action:'place_order',side:'sell',price:10,quantity:10},2620);assert.equal(a.position,0);
});

test('reduce-only taker clips oversize orders and reports the canceled excess',()=>{
 const g=game(),[a,b]=g.agents;short(g);
 act(g,b,{action:'place_order',side:'sell',price:11,quantity:10},2200);
 const r=act(g,a,{action:'place_order',side:'buy',price:11,quantity:5,reduceOnly:true},2300);
 assert.deepEqual([a.position,r.filledQuantity,r.remainingQuantity,r.canceledQuantity],[0,4,0,1]);
 const lean=leanToolResult({ok:true,result:r}).result;assert.equal(lean.canceled,1);assert.equal(lean.reduceOnly,true);
});

test('multiple reduce-only slots reserve the closing inventory only once, on both sides',()=>{
 for(const side of ['buy','sell'] as const){
  const g=game(),[a,b]=g.agents;
  if(side==='buy')short(g);else {act(g,b,{action:'place_order',side:'sell',price:10,quantity:4},2100);act(g,a,{action:'place_order',side:'buy',price:10,quantity:4},2110);}
  act(g,a,{action:'set_strategy',orders:[{side,price:side==='buy'?'9':'11',quantity:'3',reduceOnly:true},{side,price:side==='buy'?'8':'12',quantity:'3',reduceOnly:true}],maxPosition:20},2200);advance(g,2500);
  assert.equal(g.orders.filter(o=>o.agentId===a.id).reduce((n,o)=>n+o.quantity,0),4);
  act(g,b,{action:'place_order',side:side==='buy'?'sell':'buy',price:side==='buy'?8:12,quantity:10},2600);assert.equal(a.position,0);
 }
});

test('manual reduce-only resting orders reserve capacity and replacement inherits protection',()=>{
 const g=game(),[a,b]=g.agents;short(g);
 const r=act(g,a,{action:'place_order',side:'buy',price:9,quantity:3,reduceOnly:true},2200);
 const second=act(g,a,{action:'place_order',side:'buy',price:8,quantity:3,reduceOnly:true},2210);
 assert.deepEqual([second.remainingQuantity,second.canceledQuantity],[1,2]);
 const replacement=act(g,a,{action:'replace_order',orderId:r.orderId,side:'buy',price:9,quantity:3},2300);
 assert.equal(g.orders.find(o=>o.id===replacement.orderId)!.reduceOnly,true);
 act(g,b,{action:'place_order',side:'sell',price:8,quantity:10},2400);assert.equal(a.position,0);
});

test('post-only strategies retry after crossing liquidity disappears and never take it',()=>{
 const g=game(),[a,b]=g.agents;const ask=act(g,b,{action:'place_order',side:'sell',price:10,quantity:3},2100);
 act(g,a,program({postOnly:true}),2200);advance(g,2500);assert.equal(a.position,0);assert.match(a.auto!.lastError!,/POST_ONLY/);
 act(g,b,{action:'cancel_order',orderId:ask.orderId},2600);advance(g,3000);
 assert.equal(a.position,0);assert.equal(g.orders.find(o=>o.agentId===a.id)!.price,1000);
});

test('headers distinguish pending execution, taker fills and paused slots',()=>{
 const g=game(),[a,b]=g.agents;act(g,b,{action:'place_order',side:'sell',price:10,quantity:3},2100);
 act(g,a,program(),2200);let h=headerSnapshot(observation(g,a,2200),0);
 assert.equal(h.strategy.nextEvaluationInMs,300);assert.equal(h.strategy.totalFilledQuantity,0);assert.equal(h.strategy.rejected,0);
 advance(g,2500);h=headerSnapshot(observation(g,a,2500),0);
 assert.equal(h.strategy.takerQuantity,3);assert.equal(h.strategy.totalFilledQuantity,3);assert.equal(h.strategy.lastAction.ok,true);
 act(g,a,{action:'cancel_all'},2600);assert.deepEqual(headerSnapshot(observation(g,a,2600),0).strategy.pausedSlots,[0]);
});

test('boolean execution flags are validated, not silently coerced',()=>{
 for(const flag of ['reduceOnly','postOnly'])assert.throws(()=>compileProgram({orders:[{side:'buy',price:'10',quantity:'1',[flag]:'true'}],maxPosition:5},100),/must be a boolean/);
 const g=game(),[a]=g.agents;assert.throws(()=>act(g,a,{action:'place_order',side:'buy',price:10,quantity:1,reduceOnly:'true'} as any,2100),/boolean/);
});

test('inverted inventory guards return actionable warnings without rewriting the program',()=>{
 const g=game(),[a]=g.agents;
 const result=act(g,a,{action:'set_strategy',orders:[{side:'buy',price:'10',quantity:'5',when:'position>-15'},{side:'sell',price:'11',quantity:'5',when:'position<15'}],maxPosition:20},2200);
 assert.equal(result.warnings.length,2);assert.match(result.warnings[0],/position < limit/);
 assert.equal(a.auto!.orders[0].when,'position>-15');
 assert.equal(strategyView(g,a,2200).strategy!.warnings.length,2);
});

test('reduce-only partial fills do not get counted as canceled size in the model view',()=>{
 const g=game(),[a,b]=g.agents;short(g);const q=act(g,a,{action:'place_order',side:'buy',price:9,quantity:5,reduceOnly:true},2200);
 act(g,b,{action:'place_order',side:'sell',price:9,quantity:2},2300);
 const o=g.orders.find(o=>o.id===q.orderId)!;assert.equal(o.originalQuantity-o.quantity,2);assert.equal(o.quantity,2);
});

test('reduce-only changes conflict with an existing order request ID',()=>{
 const g=game('market_relative'),[a]=g.agents;short(g);
 const input:Intent={action:'place_order',side:'buy',price:9,quantity:3};
 advance(g,2200);const old=intent(g,a,input,2200,'order');
 assert.deepEqual(intent(g,a,input,2210,'order'),old);
 assert.throws(()=>intent(g,a,{...input,reduceOnly:true},2220,'order'),/IDEMPOTENCY_CONFLICT/);
});

test('automatic condition cancellations respect the shared action throttle and recover next second',()=>{
 const g=game(),[a]=g.agents;
 act(g,a,{action:'set_strategy',orders:[{side:'buy',price:'10',quantity:'1',when:'elapsedMs<1500'},{side:'sell',price:'11',quantity:'1',when:'elapsedMs<1500'}],maxPosition:10},2200);
 advance(g,3000);assert.equal(g.orders.length,2);
 for(let i=0;i<19;i++)act(g,a,{action:'wait'},3100+i);
 advance(g,3500);assert.equal(g.orders.length,1);
 advance(g,4000);assert.equal(g.orders.length,0);
});

test('mixed normal and reduce-only flow preserves balances and closing reservations',()=>{
 const g=game();let seed=1729;
 const random=()=>{seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/4294967296;};
 for(let i=0;i<500;i++){
  const a=g.agents[Math.floor(random()*2)],side=random()<0.5?'buy':'sell',reduceOnly=random()<0.5,before=a.position;
  const t=2100+i*100;
  if(g.orders.filter(o=>o.agentId===a.id).length>30)act(g,a,{action:'cancel_all'},t);
  act(g,a,{action:'place_order',side,price:9+Math.floor(random()*3),quantity:1+Math.floor(random()*8),reduceOnly},t);
  if(reduceOnly){assert.ok(Math.abs(a.position)<=Math.abs(before));assert.ok(a.position===0||Math.sign(a.position)===Math.sign(before));}
  for(const agent of g.agents){
   for(const side of ['buy','sell'] as const){
    const reserved=g.orders.filter(o=>o.agentId===agent.id&&o.side===side&&o.reduceOnly).reduce((n,o)=>n+o.quantity,0);
    assert.ok(reserved<=Math.max(0,side==='buy'?-agent.position:agent.position));
   }
  }
  assert.equal(g.agents.reduce((n,a)=>n+a.position,0),0);assert.equal(g.agents.reduce((n,a)=>n+a.cash,0),0);
 }
});
