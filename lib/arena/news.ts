import catalog from './news-catalog-v1.json' with {type:'json'};
// Story text is public at publication time. The numerical state stays on the server until settlement.
export type NewsStory = {id:number; time:number; source:string; headline:string; body:string; follows?:number};
export type ScheduledStory = {story:NewsStory; center:number};

const {dispatches,projects}=catalog;

export function scheduleStories(draw:()=>number, start:number, end:number, initialCenter:number):ScheduledStory[] {
  const duration=end-start;
  const count=Math.min(12,Math.max(4,Math.ceil(duration/180_000)));
  const recap=1+Math.floor(draw()*(count-1));
  const plan:ScheduledStory[]=[];
  let center=initialCenter;
  for(let i=0;i<count;i++){
    const id=i+1;
    const time=start+Math.floor(duration*(i+0.55+0.4*draw())/(count+0.4));
    if(i===recap){
      const prior=plan[i-1].story;
      plan.push({story:{id,time,source:'Evening Business Review',headline:'In the business digest: '+prior.headline,
        body:'The digest cites the earlier '+prior.source+' report. '+prior.body,follows:prior.id},center});
      continue;
    }
    const item=dispatches[Math.floor(draw()*dispatches.length)];
    const regional=draw()<0.5;
    // A local contract or cost change moves value less than one spanning several regions.
    const cents=(regional?190:65)+Math.floor(draw()*(regional?211:111));
    center=Math.max(0,Math.min(10_000,center+item.direction*cents));
    const scope=regional?'Company staff say several operating regions are affected.':'The change applies to one local operating site.';
    plan.push({story:{id,time,source:item.source,headline:item.headline+' at '+projects[i],body:item.body+' '+scope},center});
  }
  return plan;
}

export function centerAt(initial:number,plan:ScheduledStory[],time:number):number {
  let center=initial;
  for(const entry of plan){
    if(entry.story.time>time)break;
    center=entry.center;
  }
  return center;
}

export function publishedStories(plan:ScheduledStory[],time:number,afterId=0){
  const published=plan.filter(entry=>entry.story.time<=time);
  return {latestId:published.at(-1)?.story.id??0,stories:published.filter(entry=>entry.story.id>afterId).map(entry=>entry.story)};
}
