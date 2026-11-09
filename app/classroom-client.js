// Shared pairing transport; keeps the existing game and Agent implementations unchanged.
const CREDENTIALS='family-shared-identities-v1',ROOMS='family-shared-rooms-v1',RECEIPTS='family-shared-receipts-v1';
const read=k=>{try{return JSON.parse(localStorage.getItem(k)||'{}')}catch{return {}}};
const put=(k,v)=>localStorage.setItem(k,JSON.stringify(v));
export const sharedClassroom={connected:false,loading:true,error:'',self:null,roster:[],invitations:[],team:null};
let options=null,inflight=null,scheduled=null,pendingStory=null,lastSent={};
const credential=id=>read(CREDENTIALS)[id];
const roomFor=id=>read(ROOMS)[id]||options?.getRoom()||'FAMILY12';
async function api(path,body,identity=options?.getActive(),method=body?'POST':'GET'){
 const c=credential(identity);const response=await fetch('/api/classroom/'+path,{method,headers:{...(c?{Authorization:'Bearer '+c.token}:{}),...(body?{'Content-Type':'application/json'}:{})},...(body?{body:JSON.stringify(body)}:{}),signal:AbortSignal.timeout(10000)});
 const result=await response.json();if(!response.ok)throw Error(result.error||'共享组队服务暂不可用。');return result;
}
function notify(){options?.onChange(sharedClassroom)}
function accept(data){Object.assign(sharedClassroom,data,{connected:true,loading:false,error:''});notify()}
export function queueLearnerSync(){if(!options)return;clearTimeout(scheduled);scheduled=setTimeout(()=>syncClassroom(),180)}
export async function syncClassroom(){
 if(!options)return;if(inflight)return inflight;
 inflight=(async()=>{try{
  for(const p of Object.values(options.getLearners())){try{
   if(!credential(p.id)){const created=await api('register',{id:p.id,label:p.label,room:roomFor(p.id)},p.id);const all=read(CREDENTIALS);all[p.id]=created;put(CREDENTIALS,all)}
   const review={version:p.review?.version,solved:p.review?.solved||{},badges:p.review?.badges||[]};const payload={label:p.label,room:roomFor(p.id),review,legacyGroup:p.mediation?.started?p.mediation.group:''};const hash=JSON.stringify(payload);
   if(lastSent[p.id]!==hash){const result=await api('progress',payload,p.id);lastSent[p.id]=hash;if(p.id===options.getActive())accept(result)}
  }catch(e){if(p.id===options.getActive())throw e}}
  const identity=options.getActive();if(!identity){Object.assign(sharedClassroom,{connected:true,loading:false,self:null,team:null,roster:[],invitations:[]});notify();return}
  if(pendingStory){const item=pendingStory;const result=await api('story',{team:item.team,story:item.story});if(pendingStory===item)pendingStory=null;if(sharedClassroom.team?.id===item.team)sharedClassroom.team.story=result.story}
  // Sync any confirmed classroom-audio receipt; the original audio stays in its original IndexedDB.
  const receipts=read(RECEIPTS),receipt=receipts[identity];if(receipt){await api('receipt',{...receipt,hasAudio:true},identity);delete receipts[identity];put(RECEIPTS,receipts)}
  accept(await api('status'));
 }catch(e){sharedClassroom.connected=false;sharedClassroom.loading=false;sharedClassroom.error='共享组队连接失败：'+e.message;notify()}finally{inflight=null}})();return inflight;
}
export function startClassroom(config){options=config;syncClassroom();setInterval(()=>{if(!document.hidden)syncClassroom()},2500);document.addEventListener('visibilitychange',()=>{if(!document.hidden)syncClassroom()})}
export function sharedPairReady(ids){const t=sharedClassroom.team;return t?.ready&&ids.length===2&&new Set(ids).size===2&&t.members.every(p=>ids.includes(p.id)&&p.passed)}
export function sharedPeer(id){return sharedClassroom.team?.members.find(p=>p.id===id)||null}
export function sharedAudioReceipt(id){const t=sharedClassroom.team;return t?.ready&&t.members.some(p=>p.id===id)?t.audioReceipt:null}
export async function connectSharedRoom(room){const rooms=read(ROOMS),id=options.getActive(),target=room.trim().toUpperCase();rooms[id]=target;put(ROOMS,rooms);if(inflight)await inflight;delete lastSent[id];await syncClassroom();if(!sharedClassroom.connected)throw Error(sharedClassroom.error);if(sharedClassroom.self?.room!==target)throw Error('课堂切换尚未同步，请稍后刷新名单。')}
export async function joinSharedTeam(code,partner,room){
 await connectSharedRoom(room);
 await api('join',{code,partner});accept(await api('status'));return sharedClassroom.team;
}
export async function cancelSharedTeam(){await api('cancel',{});accept(await api('status'))}
export function shareStory(story){const team=sharedClassroom.team;if(!team?.ready)return;pendingStory={team:team.id,story:structuredClone(story)};queueLearnerSync()}
export function shareAudioReceipt(submission){const team=sharedClassroom.team;if(!team?.ready)throw Error('共享小组尚未就绪。');const all=read(RECEIPTS);all[options.getActive()]={team:team.id,submission};put(RECEIPTS,all);queueLearnerSync()}
export function mergeSharedStory(story,remote=sharedClassroom.team?.story){
 if(!remote||!sharedClassroom.team?.ready)return story;
 for(const k of ['watched','narrationBeforeSeen','narrationAfterSeen'])story[k]=!!(story[k]||remote[k]);
 for(const k of ['clues','visited','history','agentClues'])story[k]=[...new Set([...(story[k]||[]),...(remote[k]||[])])];
 story.agentEvidence={...remote.agentEvidence,...story.agentEvidence};return story;
}

export function classroomAccess(){return credential(options?.getActive())?.token||''}
