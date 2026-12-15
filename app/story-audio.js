const AUDIO_VERSION='20261215b';
export const audioUrl=src=>!src?src:(src+(src.includes('?')?'&':'?')+'v='+AUDIO_VERSION);
const player=new Audio();player.id='story-audio-player';player.hidden=true;document.body.append(player);
let prefs;try{prefs=JSON.parse(localStorage.getItem('family-story-sound-v1'))}catch{}
let enabled=prefs?.enabled??true,volume=prefs?.volume??.65,token=0,currentLine=null,activated=false,pending=null;
document.addEventListener('click',()=>activated=true,{capture:true});
const unlock=()=>{if(activated||!pending)return;activated=true;const line=pending;pending=null;storySound(line)};
['pointerdown','keydown','touchstart'].forEach(t=>document.addEventListener(t,unlock,{capture:true}));
export const storyAudioActivated=()=>activated;
function caption(){const node=document.querySelector('#narration-caption');if(!node||!currentLine)return;const segment=currentLine.captions?.find(c=>player.currentTime>=c.start&&player.currentTime<c.end);const text=enabled&&!player.paused?(segment?.text||currentLine.captions?.at(-1)?.text||currentLine.text):currentLine.text;if(node.textContent!==text)node.textContent=text}
const paint=()=>{document.querySelectorAll('.vn-scene,.narration-card').forEach(n=>n.classList.toggle('talking',!player.paused&&player.dataset.kind==='voice'));const status=document.querySelector('#story-audio-status');if(status)status.textContent=!enabled?'已静音 · 可阅读全文':player.paused?'可重播或继续阅读':'正在播放 · 可随时跳过';caption()};
export function stopStoryAudio(){token++;player.pause();player.onended=null;player.onerror=null;player.ontimeupdate=null;paint()}
function play(src,kind,t,next){if(t!==token||!enabled)return;player.src=audioUrl(src);player.volume=volume;player.dataset.kind=kind;player.ontimeupdate=caption;player.onended=()=>{if(t===token){paint();next?.()}};player.onerror=paint;player.play()?.then(paint).catch(()=>{if(t===token)pending=currentLine;paint();const s=document.querySelector('#story-audio-status');if(s)s.textContent='点击重播启用语音，文字可继续阅读'})}
export function storySound(line=null,cue=null){pending=null;stopStoryAudio();currentLine=line;caption();if(!enabled)return;const t=token;const voice=()=>{if(line?.audio)play(line.audio,'voice',t)};if(cue)play(`/app/audio/${cue}.wav`,'effect',t,voice);else voice()}
export function storySoundUI(){return `<div class="vn-sound"><button id="story-mute" aria-pressed="${!enabled}">${enabled?'声音：开':'声音：关'}</button><label>音量 <input id="story-volume" type="range" min="0" max="100" value="${Math.round(volume*100)}"></label><span id="story-audio-status" aria-live="polite">点击重播可播放语音</span></div>`}
export function bindStorySound(line,onSkip=stopStoryAudio){currentLine=line;const save=()=>localStorage.setItem('family-story-sound-v1',JSON.stringify({enabled,volume}));const b=document.querySelector('#story-mute');if(b)b.onclick=()=>{enabled=!enabled;save();stopStoryAudio();b.textContent=enabled?'声音：开':'声音：关';b.setAttribute('aria-pressed',String(!enabled))};const v=document.querySelector('#story-volume');if(v)v.oninput=e=>{volume=Number(e.target.value)/100;player.volume=volume;save()};const r=document.querySelector('#story-replay');if(r)r.onclick=()=>storySound(line);const skip=document.querySelector('#story-skip');if(skip)skip.onclick=onSkip;paint()}
document.addEventListener('visibilitychange',()=>{if(document.hidden)stopStoryAudio()});window.addEventListener('pagehide',stopStoryAudio);

export const storySoundPreferences=()=>({enabled,volume});
export function setStorySoundPreferences(value){if(typeof value.enabled==='boolean')enabled=value.enabled;if(Number.isFinite(value.volume))volume=Math.max(0,Math.min(1,value.volume));localStorage.setItem('family-story-sound-v1',JSON.stringify({enabled,volume}));player.volume=volume;if(!enabled)stopStoryAudio()}
