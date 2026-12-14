import {observerConfig as config} from './observer-data.js';
export const observerActivity={id:'observation',recording:config.recording};
export const freshObserver=()=>({version:config.version,solved:{},attempts:{},started:false,recordings:{}});
export const observerHotspots=()=>config.scenes.flatMap(s=>s.hotspots);
export const observerTargets=()=>observerHotspots().filter(h=>h.rule);
export function observerMatched(state){const targets=observerTargets();return targets.length>0&&targets.every(h=>state.solved[h.id]===true)}
export function observerAudioValid(state,activity=observerActivity){const r=state?.recordings?.[activity.id];const valid=!!(r&&typeof r.audioId==='string'&&r.audioId.startsWith('observer-')&&r.revision===activity.recording.revision&&Number.isFinite(r.duration)&&r.duration>=activity.recording.minSeconds&&r.duration<=activity.recording.maxSeconds+.5&&Number.isFinite(r.savedAt));return !activity.recording?.required||valid}
export function observerRecordingValid(state,activity=observerActivity){if(!observerAudioValid(state,activity))return false;const r=state.recordings[activity.id];const scoreReady=!activity.recording?.requireScore||!!(typeof r.transcript==='string'&&r.transcript.trim()&&r.score&&Number.isFinite(Number(r.score.total)));return !activity.recording?.required||scoreReady}
export const observerPassed=state=>observerMatched(state)&&observerRecordingValid(state);
export const observerAllPassed=observerPassed;
export function observerSceneIndex(hotspotId){return config.scenes.findIndex(s=>s.hotspots.some(h=>h.id===hotspotId))}
export function observerMatch(state,hotspotId,ruleId){
 const hotspot=observerHotspots().find(h=>h.id===hotspotId);
 if(!hotspot||!config.rules.some(r=>r.id===ruleId))return {ok:false,reason:'invalid'};
 if(state.solved[hotspot.id])return {ok:true,already:true};
 state.started=true;
 state.attempts[hotspot.id]=(state.attempts[hotspot.id]||0)+1;
 const ok=!!hotspot.rule&&hotspot.rule===ruleId;if(ok)state.solved[hotspot.id]=true;
 return {ok,hotspot,matched:observerMatched(state),passed:observerPassed(state)};
}
