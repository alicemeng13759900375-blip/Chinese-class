import {npcLines} from './npc-lines.js';
let settings;try{settings=JSON.parse(localStorage.getItem('family-npc-sound-v1'))}catch{}
settings={enabled:settings?.enabled??true,volume:Math.min(1,Math.max(0,settings?.volume??.65))};
const player=new Audio();player.id='npc-voice-player';player.hidden=true;player.preload='auto';document.body.append(player);
let activated=false,generation=0,current=null,status='尚未播放',phase='idle';
const seen=new Set();
let pending=false;
const unlock=()=>{if(activated)return;activated=true;if(pending){pending=false;playCurrent()}};
['pointerdown','keydown','touchstart'].forEach(t=>document.addEventListener(t,unlock,{capture:true}));
function persist(){localStorage.setItem('family-npc-sound-v1',JSON.stringify(settings))}
function paint(){
 const speaking=phase==='speech'&&!player.paused;
 document.querySelectorAll('.npc-dialogue').forEach(n=>n.classList.toggle('speaking',speaking));
 const label=document.querySelector('#npc-audio-status');if(label){label.textContent=settings.enabled?status:'已静音 · 文字反馈完整保留';label.dataset.phase=phase;label.dataset.line=current?.lineId||''}
 const toggle=document.querySelector('#npc-sound-toggle');if(toggle){toggle.textContent=settings.enabled?'声音：开':'声音：关';toggle.setAttribute('aria-pressed',String(settings.enabled))}
}
export function stopNpcAudio(){generation++;player.pause();player.onended=null;player.onerror=null;phase='idle';status='已跳过语音，可继续操作';paint()}
function playFile(src,kind,token,next){
 if(token!==generation||!settings.enabled)return;
 phase=kind;status=kind==='speech'?'正在加载人物语音…':'正在加载提示音…';player.src=src;player.volume=settings.volume;
 player.onended=()=>{if(token!==generation)return;if(next)next();else{phase='idle';status='播放结束 · 可重播';paint()}};
 player.onerror=()=>{if(token!==generation)return;phase='idle';status='音频未能加载，请重播；可继续看文字';paint()};
 const promise=player.play();paint();
 promise?.then(()=>{if(token===generation){status=kind==='speech'?'人物正在讲话，可跳过':'提示音播放中';paint()}}).catch(()=>{if(token===generation){phase='idle';status='点击重播启用声音，文字可继续学习';paint()}});
}
function playCurrent(cue=null){
 if(!current)return;pending=false;stopNpcAudio();if(!settings.enabled)return;
 if(!activated){pending=true;status='点击页面任意位置即开始播放，也可点 ↻ 重播';paint();return}
 const token=generation,line=npcLines[current.lineId];
 const speak=()=>playFile(line.src,'speech',token);
 if(cue)playFile(`/app/audio/${cue}.wav`,'effect',token,speak);else speak();
}
export function soundPanel(){return `<div class="sound-panel"><button id="npc-sound-toggle" aria-pressed="${settings.enabled}">声音：${settings.enabled?'开':'关'}</button><label>音量<input id="npc-volume" type="range" min="0" max="100" value="${Math.round(settings.volume*100)}"></label><span id="npc-audio-status" aria-live="polite">${settings.enabled?'点重播启用声音，或静音继续':'已静音 · 文字反馈完整保留'}</span></div>`}
export function voiceButtons(){return '<div class="voice-actions"><button id="npc-replay" class="icon-btn" title="重播语音" aria-label="重播语音">↻</button><button id="npc-skip">跳过</button><span class="voice-wave" aria-hidden="true"><i></i><i></i><i></i><i></i></span></div>'}
export function mountNpcAudio(lineId,key,cue=null){
 if(!npcLines[lineId])throw Error(`Missing NPC line: ${lineId}`);
 if(current&&current.lineId!==lineId)stopNpcAudio();
 current={lineId,key};
 document.querySelector('#npc-replay').onclick=()=>{activated=true;if(!settings.enabled){status='声音已关闭，请先开启声音';paint();return}playCurrent()};
 document.querySelector('#npc-skip').onclick=stopNpcAudio;
 document.querySelector('#npc-sound-toggle').onclick=()=>{activated=true;settings.enabled=!settings.enabled;persist();if(!settings.enabled)stopNpcAudio();else playCurrent();paint()};
 document.querySelector('#npc-volume').oninput=e=>{settings.volume=Number(e.target.value)/100;player.volume=settings.volume;persist();paint()};
 paint();
 if(!seen.has(key)){seen.add(key);playCurrent(cue)}
}
document.addEventListener('visibilitychange',()=>{if(document.hidden)stopNpcAudio()});
window.addEventListener('pagehide',stopNpcAudio);

// Shared sound preferences for additional personal warm-up activities.
export function npcSoundPreferences(){return {...settings}}
export function setNpcSoundPreferences(value){settings={enabled:typeof value.enabled==='boolean'?value.enabled:settings.enabled,volume:Number.isFinite(value.volume)?Math.max(0,Math.min(1,value.volume)):settings.volume};persist();if(!settings.enabled)stopNpcAudio();player.volume=settings.volume;paint()}
