import {queueLearnerSync,sharedPairReady,sharedAudioReceipt,shareAudioReceipt} from './classroom-client.js';
import {resolveLearnerIdentity} from './learner-identity.js';
import {freshGame,gamePassed} from './game-content.js';
// Personal game stays local. Its completion is synced to the authenticated shared pairing registry.
const KEY='family-learning-v4',ACTIVE='family-active-learner-v4';
// Snapshot legacy learners once. Older open tabs cannot overwrite the new game's records.
if(!localStorage.getItem(KEY)){
 const previous=JSON.parse(localStorage.getItem('family-learning-v3')||'{}');
 for(const p of Object.values(previous)){p.previousReview=p.review;p.review=freshGame()}
 localStorage.setItem(KEY,JSON.stringify(previous));
 const selected=sessionStorage.getItem('family-active-learner-v3')||localStorage.getItem('family-active-learner-v3');
 if(previous[selected]){sessionStorage.setItem(ACTIVE,selected);localStorage.setItem(ACTIVE,selected)}
}

export function learners(){return JSON.parse(localStorage.getItem(KEY)||'{}')}
export function activeId(){return sessionStorage.getItem(ACTIVE)||localStorage.getItem(ACTIVE)||''}
export function current(){return learners()[activeId()]||null}
export function update(id,fn){const all=learners();if(!all[id])throw Error('学习者不存在');fn(all[id]);localStorage.setItem(KEY,JSON.stringify(all));queueLearnerSync()}
export function addLearner(label){const id=crypto.randomUUID(),all=learners();all[id]={id,label,review:freshGame(),mediation:null,homeworkStarted:false,homeworkDone:false};localStorage.setItem(KEY,JSON.stringify(all));localStorage.setItem(ACTIVE,id);sessionStorage.setItem(ACTIVE,id);queueLearnerSync();return id}
export function selectLearner(id){if(!learners()[id])throw Error('请选择已建立的学习者');localStorage.setItem(ACTIVE,id);sessionStorage.setItem(ACTIVE,id)}
export function reviewDone(p=current()){return gamePassed(p?.review)}
export function pairReady(ids){return sharedPairReady(ids)}
export function classDone(p=current()){return !!p?.mediation?.audioSubmission||!!sharedAudioReceipt(p?.id)}
export function markStarted(ids,group){ids.filter(id=>learners()[id]).forEach(id=>update(id,p=>{p.mediation={...p.mediation,group,started:true}}))}
export function markAudioSubmitted(ids,group,submission){if(!pairReady(ids))throw Error('两名学生都需完成个人复习');ids.filter(id=>learners()[id]).forEach(id=>update(id,p=>{p.mediation={group,started:true,audioSubmission:submission}}));shareAudioReceipt(submission)}

export function enterLearner(value){
 const identity=resolveLearnerIdentity(value,learners());
 if(identity.existingId){selectLearner(identity.existingId);return {id:identity.existingId,created:false}}
 const id=crypto.randomUUID(),all=learners();all[id]={id,...identity,review:freshGame(),mediation:null,homeworkStarted:false,homeworkDone:false};
 localStorage.setItem(KEY,JSON.stringify(all));localStorage.setItem(ACTIVE,id);sessionStorage.setItem(ACTIVE,id);queueLearnerSync();return {id,created:true};
}

export const PRESET_ROSTER=Array.from({length:30},(_,i)=>({id:`preset-${i+1}`,name:String(i+1),studentNumber:String(i+1),label:`${i+1} ${i+1}`}));
