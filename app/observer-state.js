import {observerConfig as config} from './observer-data.js';
export const freshObserver=()=>({version:config.version,level:0,solved:{},attempts:{},started:{}});
export function observerLevelPassed(state,index){const level=config.levels[index];return !!level?.available&&level.hotspots.length===2&&level.hotspots.every(h=>state.solved[h.id]===true)}
export const observerAllPassed=state=>config.levels.every((_,i)=>observerLevelPassed(state,i));
export function observerCanEnter(state,index){return Number.isInteger(index)&&index>=0&&index<config.levels.length&&config.levels.slice(0,index).every((_,i)=>observerLevelPassed(state,i))}
export function observerMatch(state,index,hotspotId,ruleId){
 if(!observerCanEnter(state,index))return {ok:false,reason:'locked'};
 const level=config.levels[index],hotspot=level.hotspots.find(h=>h.id===hotspotId);
 if(!hotspot||!level.rules.some(r=>r.id===ruleId))return {ok:false,reason:'invalid'};
 if(state.solved[hotspot.id])return {ok:true,already:true};
 state.attempts[hotspot.id]=(state.attempts[hotspot.id]||0)+1;
 const ok=hotspot.rule===ruleId;if(ok)state.solved[hotspot.id]=true;
 return {ok,hotspot,passed:observerLevelPassed(state,index),allPassed:observerAllPassed(state)};
}
