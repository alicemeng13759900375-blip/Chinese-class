import {activeId,current} from './learning-progress.js';
import {classroomAccess,connectSharedRoom} from './classroom-client.js';
import {mountFixedInquiry,fixedBoardHTML} from './fixed-inquiry.js';
import {fixedInquiry as inquiryConfig} from './fixed-inquiry-data.js';
import {chapter} from './story-data.js';
import {scene,scaffolds} from './content.js';
import {storySound,stopStoryAudio} from './story-audio.js';
import {audioStore} from './storage.js';
import {esc,flowRequest,ownAccess,loadVoice,base64Blob,TurnRecorder,importRecording} from './negotiation-transport.js';
import {speechSupported,attachSpeechButton} from './speech-input.js';
import {representatives,negotiationRounds,outcomeOptions,cardPhrases,cornerPhrases,quickScaffolds,quickWordBank,quickExamples} from './negotiation-data.js';
import {introHTML,outcomeHTML,summaryHTML} from './mediation-views.js';
let mounted=null,summaryCache={};
export const workflowBusy=()=>!!(mounted?.recorder?.recording||mounted?.recorder?.pending);
export const workflowHomeworkDone=id=>!!summaryCache[id]?.homework;
export const workflowStarted=id=>!!summaryCache[id]?.student?.watched;
export const workflowClassDone=id=>summaryCache[id]?.card?.status==='submitted';
export const workflowHomeworkReady=id=>workflowClassDone(id)&&!!summaryCache[id]?.control.homework_open;
export async function refreshWorkflowProgress(){if(!activeId()||!classroomAccess())return;try{const s=await flowRequest('state'),old=summaryCache[activeId()];summaryCache[activeId()]=s;if(old?.card?.status!==s.card?.status||old?.control.homework_open!==s.control.homework_open)window.dispatchEvent(new Event('workflow-progress'))}catch{}}
export function renderNegotiation(shell,{mode='mediation',go}){
 if(mounted?.root.isConnected&&mounted.identity===activeId()&&mounted.mode===mode)return;
 mounted?.recorder?.dispose();mounted?.fixed?.dispose();shell('<section id="neg-root" class="neg-root"><p>正在连接课堂共享状态…</p></section>');
 const root=document.querySelector('#neg-root'),identity=activeId(),ctx={root,identity,mode,recorder:new TurnRecorder(),state:null,key:'',view:null,urls:[],pendingVoice:null,blob:null,uploading:false,cardDirty:false};mounted=ctx;
 const $=s=>root.querySelector(s),alive=()=>root.isConnected&&activeId()===identity;
 const error=message=>{if($('#neg-error'))$('#neg-error').textContent=message};
 const introKey=()=>`neg-intro-seen:${identity}:${ctx.state?.team?.id||''}`;
 const pickKey=()=>`neg-outcome-pick:${identity}:${ctx.state?.team?.id||''}`;
 const pairKey=()=>`neg-paired-seen:${identity}:${ctx.state?.team?.id||''}`;
 const gachaKey=()=>`neg-gacha-seen:${identity}:${ctx.state?.team?.id||''}`;
 const seenKey=()=>`neg-summary-seen:${identity}:${ctx.state?.team?.id||''}:${ctx.state?.card?.version||0}`;
 const act=async(path,body)=>{try{const data=await flowRequest(path,body);error('');ctx.view=null;if(data.learner)receive(data);else await poll();return data}catch(e){error(e.message);throw e}};
 function playGachaReveal(s){
  if(!s.team||localStorage.getItem(gachaKey()))return;
  const mate=s.student.role==='A'?s.team.b_label:s.team.a_label;
  const mateRole=s.student.role==='A'?'女儿方（B）':'妈妈方（A）';
  const overlay=document.createElement('div');overlay.className='gacha-overlay';
  overlay.innerHTML=`<button class="gacha-skip">跳过动画</button><div class="gacha-stage"><span class="eyebrow">扭蛋配对</span><h2>扭一扭，看看你的搭档是谁</h2><div class="gacha-machine"><div class="gacha-dome"><span class="gacha-pill p1"></span><span class="gacha-pill p2"></span><span class="gacha-pill p3"></span><span class="gacha-pill p4"></span><span class="gacha-pill p5"></span></div><div class="gacha-body"><div class="gacha-knob"><span></span></div><div class="gacha-outlet"></div></div><div class="gacha-capsule"><span class="cap half-top"></span><span class="cap half-bottom"></span></div><div class="gacha-burst"><i></i><i></i><i></i><i></i><i></i></div></div><div class="gacha-reveal"><div class="gacha-card"><span class="gacha-tag">你的搭档</span><strong class="gacha-name">${esc(mate||'')}</strong><span class="gacha-role">代表${esc(mateRole)} · 小组 ${esc(s.team.code||'')}</span></div><button class="gacha-done">查看我的搭档 →</button></div></div>`;
  document.body.append(overlay);
  overlay.classList.add('play');
  const timer=setTimeout(()=>overlay.classList.add('open'),2100);
  const close=()=>{clearTimeout(timer);localStorage.setItem(gachaKey(),'1');overlay.remove()};
  overlay.querySelector('.gacha-done').onclick=close;
  overlay.querySelector('.gacha-skip').onclick=close;
 }
 function header(s,eff){const bt=backTarget(s,eff);return `<div class="row"><div><span class="eyebrow">家庭调解室 · A/B立场协商</span><h1>${mode==='homework'?'汉语角 · 各国家庭教育面面观':'小雨可以一个人去旅行吗？'}</h1></div><button id="neg-home">返回学习首页</button></div>${flowTrack(s,eff)}${bt?`<button id="neg-back" class="back">← 返回上一步：${bt.label}</button>`:''}<p id="neg-error" role="alert" class="offline"></p><div id="neg-live-notice" class="small"></div>`}
 function stage(s){if(mode==='homework')return 'homework';if(!s.learner.passed&&!s.control.bypass_certificate&&!s.control.quick_mode)return 'certificate';if(!s.student.watched&&!s.control.quick_mode)return 'video';if(!s.student.role)return 'role';if(!s.student.done||ctx.exploring)return 'inquiry';if(s.team&&!localStorage.getItem(pairKey()))return 'paired';if(s.team?.both_done&&(s.control.discussion_open||s.team.round>1||s.messages.length||s.card))return 'discussion';return 'waiting'}
 const FLOW=[{key:'certificate',label:'资格证'},{key:'video',label:'情境观察'},{key:'role',label:'选择立场'},{key:'inquiry',label:'独立调查'},{key:'waiting',label:'教师配对'},{key:'paired',label:'配对成功'},{key:'discussion',label:'三轮协商'},{key:'homework',label:'个人反思'}];
 const flowFor=s=>s.control?.quick_mode?FLOW.filter(n=>!['waiting','video','certificate'].includes(n.key)):FLOW;
 const rank=(key,s)=>flowFor(s).findIndex(n=>n.key===key);
 function completed(key,s){switch(key){case 'certificate':return !!s.learner.passed;case 'video':return !!s.student.watched;case 'inquiry':return !!s.student.done;case 'role':return !!s.student.role;case 'waiting':return !!(s.team&&s.team.both_done&&(s.control.discussion_open||s.team.round>1||s.messages.length||s.card));case 'paired':return !!s.team;case 'discussion':return s.card?.status==='submitted';case 'homework':return !!s.homework}return false}
 function canView(key,s){switch(key){case 'certificate':case 'video':case 'inquiry':case 'role':case 'homework':return true;case 'waiting':case 'paired':return !!s.team;case 'discussion':return !!(s.team&&s.team.both_done)}return false}
 function blockedHTML(key,s){const n=FLOW.find(x=>x.key===key)||{key,label:key};const label=n.key==='discussion'&&s.control.quick_mode?'协商':n.label;return `<section class="card neg-blocked"><span class="tag">${esc(label)}</span><h2>这一步还没解锁</h2><p>先完成前面的环节，再回到这里。也可以直接点上方步骤条回到别的步骤。</p><div class="actions"><button id="neg-blocked-current" class="primary">回到当前步骤 →</button></div></section>`}
 function backTarget(s,curKey){for(let i=rank(curKey,s)-1;i>=0;i--){const n=flowFor(s)[i];if(n&&completed(n.key,s))return n}return null}
 function flowTrack(s,eff){const cur=stage(s),steps=flowFor(s);return `<ol class="neg-flow">${steps.map((n,i)=>{const done=completed(n.key,s),current=n.key===eff||n.key===cur,cls=done?'done':current?'current':'sealed',inner=`<small>${String(i+1).padStart(2,'0')}</small><strong>${n.key==='discussion'&&s.control.quick_mode?'协商':n.key==='role'&&s.control.auto_role?'我的立场':n.label}</strong>`;return `<li><button type="button" class="neg-flow-stop ${cls}" data-flow="${n.key}" title="点击进入：${n.label}">${inner}</button></li>`}).join('')}</ol>`}
 function receive(s){if(!alive())return;ctx.state=s;const oldDone=summaryCache[identity]?.card?.status,oldHomework=summaryCache[identity]?.control.homework_open;summaryCache[identity]=s;if(oldDone!==s.card?.status||oldHomework!==s.control.homework_open)window.dispatchEvent(new Event('workflow-progress'));
  const next=stage(s);let eff=next;if(ctx.blockKey)eff='blocked';else if(ctx.view){if(canView(ctx.view,s))eff=ctx.view;else ctx.view=null}
  if(!ctx.state.team)ctx.pairedHold=false;
  if(ctx.roleHold&&next!=='role'&&!ctx.view)eff='role'
  if(ctx.pairedHold&&(next==='discussion'||next==='waiting'))eff='paired'
  if((next==='discussion'||next==='homework')&&s.card?.status==='submitted'&&!ctx.view&&(ctx.showSummary||!localStorage.getItem(seenKey())||!s.control.homework_open))eff='summary';
  const key=(eff==='blocked'?'blocked:'+ctx.blockKey:eff)+':'+(eff==='inquiry'?'':s.student.role||'')+(['discussion','waiting','homework','summary'].includes(eff)?':'+(s.team?.id||''):'')+(eff==='discussion'?':'+(s.team?.round||0)+(ctx.cardStage?'-card':'-pick')+(ctx.roundReview?'-review':'')+(s.control.quick_mode?':q':''):'');
  if(key!==ctx.key){if(workflowBusy()||ctx.uploading){if($('#neg-live-notice'))$('#neg-live-notice').textContent='教师更新了课堂状态，当前操作结束后更新界面。';return}ctx.key=key;draw(eff)}
  update(s,eff);
 }
 async function poll(){if(!alive())return;try{receive(await flowRequest('state'));if($('#neg-connection'))$('#neg-connection').textContent='已连接共享服务器';if(ctx.videoPending&&$('#neg-video')?.ended){ctx.videoPending=false;act('video',{completed:true}).catch(()=>{ctx.videoPending=true})}}catch(e){if($('#neg-connection'))$('#neg-connection').textContent='暂时离线';error('连接中断或会话失效：'+e.message+' 草稿保留，请重试。')}}
 function draw(which){ctx.fixed?.dispose();ctx.fixed=null;const s=ctx.state,r=representatives[s.student.role];let body='';if(which==='blocked')body=blockedHTML(ctx.blockKey,s);
  if(which==='certificate')body='<section class="card"><h2>先获得家庭调解员资格证</h2><p>每人独立完成词语、句式和课文三关，全部答对并领取三枚徽章。</p><button id="neg-review" class="primary">进入个人复习</button></section>';
  if(which==='video')body=`<section class="card"><h2>第一章：一个人的旅行</h2><p>${esc(chapter.narrations.before.text)}</p><div class="actions"><button id="neg-play-video">开始观看视频</button><button id="neg-skip-video">跳过视频，直接进入调查</button></div><video id="neg-video" src="${chapter.video}" poster="${chapter.poster}" controls playsinline preload="metadata"><track kind="subtitles" src="${inquiryConfig.video.subtitle}" srclang="zh" label="中文字幕" default></video><p id="neg-video-status">观看15秒情境视频，再与两位人物交流。</p><details><summary>视频无法播放：查看对白</summary>${inquiryConfig.video.lines.map(([n,t])=>`<p><strong>${n}：</strong>${esc(t)}</p>`).join('')}<label><input id="neg-read" type="checkbox">已完整阅读对白</label><button id="neg-read-done" disabled>确认阅读，进入人物调查</button></details></section>`;
  if(which==='role')ctx.roleHold=true;
  if(which==='role'&&s.student.role)body=roleConfirmHTML(s);
  else if(which==='role'&&s.control.auto_role)body=quickRoleHTML(s);
  else if(which==='role')body=`<section class="card"><div class="row"><h2>选择协商时代表的立场</h2><span id="neg-role-open" class="tag"></span></div><p>代表某个角色，不意味着你个人必须赞同她。你已了解双方。选择协商时代表的立场；系统会按学号自动配对，你完成调查后就能看到同伴。</p><div class="neg-role-grid">${Object.entries(representatives).map(([id,role])=>{const line=role.character==='mother'?'“她一个人去那么远，我怎么能放心？”':'“我已经长大了，让我自己试一次吧。”';return `<section class="neg-role neg-role-${id.toLowerCase()}"><div class="neg-role-figure"><img src="${chapter.characters[role.character].portrait}" alt="${role.name}的调查对象"><span class="neg-role-bubble">${line}</span></div><h3>${id} · ${role.name}</h3><p>${role.task}</p><p id="neg-cap-${id}"></p><button data-claim-role="${id}" class="primary">选择${id}身份</button></section>`}).join('')}</div></section>`;
  if(which==='inquiry')body='<section id="neg-fixed-inquiry"></section>';
  if(which==='paired')ctx.pairedHold=true;
  if(which==='paired')body=`<section class="card neg-paired"><div class="neg-pair-stage"><span class="neg-pair-figure a">A</span><span class="neg-pair-heart">✧</span><span class="neg-pair-figure b">B</span><span class="neg-pair-spark s1"></span><span class="neg-pair-spark s2"></span><span class="neg-pair-spark s3"></span></div><span class="tag">配对成功</span><h2>恭喜你与 ${esc(s.student.role==='A'?s.team.b_label:s.team.a_label)} 成功配对！</h2><p>你的搭档代表${s.student.role==='A'?'女儿方（B）':'妈妈方（A）'}，你代表${s.student.role==='A'?'妈妈方（A）':'女儿方（B）'}。</p><p class="small">${esc(s.team.code)} · ${s.team.both_done?'双方调查都已完成。':'你已完成调查；同伴还在调查中，完成后就能一起开始协商。'}</p><p id="neg-pair-note"></p><div class="actions"><button id="neg-paired-go" class="primary">${s.control.discussion_open||s.team.round>1||s.messages.length||s.card?'教师已开放协商，开始 →':(s.control.quick_mode?'已配对 · 等待开放协商':'现在请找到你的搭档 →')}</button></div></section>`;
  if(which==='waiting'){const m=String(s.learner.label||'').match(/^\s*(\d+)/),target=m?(Number(m[1])%2?Number(m[1])+1:Number(m[1])-1):null;body=`<section class="card"><span class="tag">调查已完成</span><h2>${target?'正在等 '+target+' 号进入配对':'等待同伴进入配对'}</h2><p>${target?'配对固定按相邻学号：1–2、3–4……29–30。'+target+' 号选择立场后，系统会自动把你和对方配成一组，不会跳到别的号。':'系统只按固定邻号配对，不会跨号凑对。'}</p><p id="neg-pair-note"></p><button id="neg-private-clues">查看我的线索板</button><button id="neg-refresh">刷新课堂状态</button><button id="neg-revisit">继续调查人物</button></section>`;}
  if(which==='discussion')body=discussionBody(s);
  if(which==='summary')body=summaryHTML(s.team,s.card,s.control.quick_mode);
  if(which==='homework')body=`<section class="card"><h2>先整理课堂讨论，再表达自己的观点</h2><p id="neg-homework-gate"></p><ol><li>简要回顾母女争吵的背景。</li><li>介绍你代表的立场、调查材料与协商过程。</li><li>说明小组协商结果及理由。</li><li>表达你真正的个人观点，可以不同于课堂代表立场。</li><li>联系自己的国家或熟悉的家庭，以具体事例比较，并解释差异可能的原因。</li></ol><p>避免“中国父母都很严格”等笼统判断。可用亲身经历、真实观察，或明确说明是假设的例子。</p><details><summary>个人表达句式支架</summary><ul>${cornerPhrases.map(p=>`<li>${p}</li>`).join('')}</ul></details></section><section id="neg-homework-context" class="card"></section><div class="actions"><button id="neg-home-summary">查看小组总结卡</button></div><section class="card"><h2>个人2—3分钟口语表达</h2>${voiceBox('homework')}<div id="neg-homework-result"></div></section>`;
  root.innerHTML=header(s,which)+`<div class="neg-room-line"><span>课堂 ${esc(s.student.room)} · ${esc(s.learner.label)}</span><span id="neg-connection">已连接共享服务器</span></div>`+(!s.student.role?`<form id="neg-room-form" class="actions"><label>教师提供的课堂邀请码<input id="neg-room-code" value="${esc(s.student.room)}" maxlength="24" required></label><button>连接课堂</button></form>`:'')+body+`<details class="neg-privacy"><summary>本课堂展示与数据说明</summary><label><input id="neg-share-consent" type="checkbox" ${s.student.share_consent?'checked':''}>同意教师在本课堂匿名展示我的发言和小组结果（可不选）</label><p class="small">课堂发言保存在教师本机，只供本人、当前同伴和登录教师查看；个人作业录音保存在本机，不上传云端。不把一个家庭概括为整个国家。</p></details>`;
  $('#neg-home').onclick=()=>go('student');$('#neg-share-consent').onchange=e=>act('consent',{value:e.target.checked}).catch(()=>{});$('#neg-review')?.addEventListener('click',()=>go('personal'));
  $('#neg-back')?.addEventListener('click',()=>{const t=backTarget(ctx.state,which);if(t){ctx.roleHold=false;ctx.view=t.key;ctx.key='';receive(ctx.state)}});
  root.querySelectorAll('[data-flow]').forEach(b=>b.onclick=()=>{const k=b.dataset.flow;ctx.pairedHold=false;ctx.roleHold=(k==='role');if(!canView(k,ctx.state)){ctx.blockKey=k;ctx.view=null;ctx.key='';receive(ctx.state);return}ctx.blockKey=null;ctx.view=k;ctx.key='';receive(ctx.state)});$('#neg-blocked-current')?.addEventListener('click',()=>{ctx.blockKey=null;ctx.view=null;ctx.key='';receive(ctx.state)});
  $('#neg-room-form')?.addEventListener('submit',async e=>{e.preventDefault();try{await connectSharedRoom($('#neg-room-code').value);ctx.key='';await poll();error('')}catch(e){error(e.message)}});$('#neg-refresh')?.addEventListener('click',poll);$('#neg-private-clues')?.addEventListener('click',openClues);$('#neg-paired-go')?.addEventListener('click',()=>{const s=ctx.state,open=s.control.discussion_open||s.team?.round>1||s.messages?.length||s.card;if(!open){if($('#neg-pair-note'))$('#neg-pair-note').textContent='已配对。可以先看线索板，等教师开放协商后再开始。';return}ctx.pairedHold=false;localStorage.setItem(pairKey(),'1');ctx.key='';receive(ctx.state)});
  if(which==='paired')playGachaReveal(s);
  const refreshView=()=>{ctx.key='';receive(ctx.state)};
  $('#neg-intro-start')?.addEventListener('click',()=>{localStorage.setItem(introKey(),'1');ctx.introAgain=false;refreshView()});
  $('#neg-intro-later')?.addEventListener('click',()=>{localStorage.setItem(introKey(),'1');ctx.introAgain=false;refreshView()});
  $('#neg-intro-open')?.addEventListener('click',()=>{ctx.introAgain=true;refreshView()});
  $('#neg-rounds-back')?.addEventListener('click',()=>{ctx.roundReview=false;refreshView()});
  $('#neg-back-outcome')?.addEventListener('click',()=>{ctx.cardStage=false;refreshView()});
  $('#neg-review-rounds')?.addEventListener('click',()=>{ctx.roundReview=true;refreshView()});
  $('#neg-outcome-next')?.addEventListener('click',()=>{ctx.cardStage=true;refreshView()});
  $('#neg-outcome-reset')?.addEventListener('click',()=>{localStorage.removeItem(pickKey());ctx.cardStage=false;refreshView()});
  root.querySelectorAll('[data-outcome-pick]').forEach(b=>b.onclick=()=>{localStorage.setItem(pickKey(),b.dataset.outcomePick);ctx.cardStage=false;refreshView()});
  $('#neg-expand-all')?.addEventListener('click',()=>{const body=$('#neg-summary-body'),btn=$('#neg-expand-all'),open=body.dataset.open!=='true';body.dataset.open=open?'true':'false';body.querySelectorAll('details').forEach(d=>d.open=open);btn.setAttribute('aria-expanded',open?'true':'false');btn.innerHTML=open?'收起全部回顾 <span aria-hidden="true">↑</span>':'展开全部回顾 <span aria-hidden="true">↓</span>';if(open)body.scrollIntoView({behavior:'smooth',block:'start'})});
  $('#neg-summary-continue')?.addEventListener('click',()=>{localStorage.setItem(seenKey(),'1');ctx.showSummary=false;ctx.key='';receive(ctx.state)});
  $('#neg-summary-home')?.addEventListener('click',()=>{localStorage.setItem(seenKey(),'1');ctx.showSummary=false;go('student')});
  $('#neg-home-summary')?.addEventListener('click',()=>{ctx.showSummary=true;ctx.key='';receive(ctx.state)});
  if(which==='video'){storySound(chapter.narrations.before);$('#neg-play-video').onclick=()=>{stopStoryAudio();$('#neg-video').play().catch(()=>error('请点击视频自身的播放按钮。'))};$('#neg-video').onplay=stopStoryAudio;$('#neg-video').onerror=()=>error('视频暂时无法播放，请检查文件或阅读下方当前对白。');$('#neg-video').onended=()=>{ctx.videoPending=true;act('video',{completed:true}).then(()=>{ctx.videoPending=false}).catch(()=>error('视频已播放完成，连接恢复后将重试保存观看进度。'))};$('#neg-read').onchange=e=>$('#neg-read-done').disabled=!e.target.checked;$('#neg-read-done').onclick=()=>act('video',{completed:true}).catch(()=>{});$('#neg-skip-video')?.addEventListener('click',()=>act('video',{completed:true}).catch(()=>error('暂时无法保存，请稍后重试。')))}
  if($('#neg-role-go')&&s.control.auto_role){
   $('#neg-role-go').onclick=()=>{clearTimeout(ctx.roleTimer);ctx.roleTimer=null;const auto=quickAutoRole(ctx.state);if(!auto){error('学号里没有数字，请联系教师手动选择立场。');return}ctx.roleHold=false;act('role',{role:auto}).catch(()=>{})};
  }
  $('#neg-role-continue')?.addEventListener('click',()=>{ctx.roleHold=false;ctx.view=null;ctx.key='';receive(ctx.state)});
  const reviewingRole=which!==stage(s);root.querySelectorAll('[data-claim-role]').forEach(b=>{if(reviewingRole){b.disabled=true;return}b.onclick=()=>{ctx.roleHold=true;act('role',{role:b.dataset.claimRole}).catch(()=>{})}});
  $('#neg-revisit')?.addEventListener('click',()=>{ctx.exploring=true;ctx.key='';receive(ctx.state)});
  if(which==='inquiry')ctx.fixed=mountFixedInquiry($('#neg-fixed-inquiry'),{state:s.inquiry,onBoard:openClues,onStart:question=>flowRequest('inquiry-start',{question}),onComplete:async(question,attempt)=>(await act('inquiry-complete',{question,attempt})).inquiry,onFinish:async()=>{ctx.exploring=false;try{await act('inquiry-done',{})}catch{ctx.exploring=true}}});
  if(which==='homework'&&$('#neg-record'))bindVoice('homework');
  if(which==='discussion'&&$('#neg-send-text'))bindText(ctx.state.control.quick_mode?'quick':'discussion');
  if(which==='discussion'&&$('#neg-round-done'))$('#neg-round-done').onclick=()=>act('round-done',{team:ctx.state.team.id,round:ctx.state.team.round}).catch(()=>{});

 }
 function roleConfirmHTML(s){const id=s.student.role,r=representatives[id]||{},c=chapter.characters[r.character]||{},line=r.character==='mother'?'“她一个人去那么远，我怎么能放心？”':'“我已经长大了，让我自己试一次吧。”';return `<section class="card neg-role-intro settled"><div class="neg-role-figure settled"><img src="${c.portrait||''}" alt=""><span class="neg-role-bubble">${line}</span></div><span class="tag">已选择立场</span><h2>你现在的立场：${esc(id)} · ${esc(r.name||'')}</h2><p>代表这个角色，不意味着你个人必须赞同${id==='A'?'妈妈':'女儿'}。</p><p class="small">${esc(s.learner.label)} · 之后进入独立调查，再与同伴配对。</p><div class="actions"><button id="neg-role-continue" class="primary">进入独立调查 →</button></div></section>`}
 function quickAutoRole(s){const m=String(s.learner?.label||'').match(/^\s*(\d+)/);return m?(Number(m[1])%2?'A':'B'):''}
 function roleIntroKey(){return `role-intro-seen:${identity}:${ctx.state?.student?.room||'solo'}`}
 function quickRoleHTML(s){
  if(s.student.role)return roleConfirmHTML(s);
  const auto=quickAutoRole(s),side=auto==='A'?'妈妈方（A）':'女儿方（B）',word=auto==='A'?'妈妈':'女儿',c=chapter.characters[(representatives[auto]||{}).character]||{};
  const seen=!!sessionStorage.getItem(roleIntroKey());
  return `<section class="card neg-role-intro ${seen?'settled':'playing'}"><div class="neg-role-quick"><div class="neg-role-badge" aria-hidden="true"><span class="neg-role-ring"></span><em>${auto}</em></div><img class="neg-role-quick-img" src="${c.portrait||''}" alt="${esc(c.name||word)}"></div><span class="tag">系统已按学号分配立场</span><h2>你现在的立场是：${side}</h2><p>请你作为${word}的调解师为她发言吧！</p><p class="small">${esc(s.learner.label)} · ${auto==='A'?'奇数号 → 妈妈方 A':'偶数号 → 女儿方 B'}</p><div class="actions"><button id="neg-role-go" class="primary">${seen?'开始调查 →':'我知道了，开始调查 →'}</button></div></section>`;
 }
 function quickGuideHTML(s){
  const role=s.student.role,sc=quickScaffolds[role]||[],ex=quickExamples[role]||'';
  return `<section class="card neg-quick neg-quick-guide">
   <p id="neg-controls-notice" role="status" class="small"></p>
   <span class="tag">快速协商 · 面对面讨论</span>
   <h2>讨论问题：小雨应该一个人去旅行吗？</h2>
   <p>和同伴讨论，一个代表妈妈，一个代表小雨。</p>
   <div class="neg-question-box">小雨应该一个人去旅行吗？</div>
   <div class="neg-quick-steps">
    <article><em>1</em><strong>交换线索</strong><p>你在调查里了解到了什么。</p></article>
    <article><em>2</em><strong>说清立场</strong><p>你代表的一方最担心什么？最想要什么？</p></article>
    <article><em>3</em><strong>回应对方</strong><p>回答对方问题，提出你不同意哪里。</p></article>
    <article><em>4</em><strong>提一个办法</strong><p>没有达成一致也可以。</p></article>
   </div>
   <p class="small">下面的句式和词语可以参考。</p>
   <div class="actions"><button id="neg-private-clues">查看双方线索</button><button id="neg-round-done" class="primary">我们讨论完了</button></div>
   <p id="neg-ack-status" role="status" class="small"></p>
   <details class="neg-guide-scaffold"><summary>需要时再看：句式支架、范例和词语</summary>
    <div class="neg-scaffold-cards">${sc.map(x=>`<article><em>${x.step}</em><strong>${esc(x.label)}</strong><p>${esc(x.text).replace(/______/g,'<span class="neg-blank">______</span>')}</p></article>`).join('')}</div>
    <details class="neg-example"><summary>范例，可以照着说，也可以用自己的话</summary><p>${esc(ex)}</p></details>
    <div class="neg-word-bank">${Object.entries(quickWordBank).map(([k,v])=>`<section><strong>${esc(k)}</strong><p>${v.map(w=>`<span class="neg-word">${esc(w)}</span>`).join('')}</p></section>`).join('')}</div>
   </details>
  </section>`;
 }
 function quickBody(s){return quickGuideHTML(s)}
 function discussionBody(s){
  const phase=s.team.round,quick=s.control.quick_mode,introSeen=!!localStorage.getItem(introKey());
  if((!introSeen||ctx.introAgain)&&phase<=3)return introHTML(quick);
  if(ctx.roundReview)return roundsBody(s);
  if(phase>=4){
   const pick=localStorage.getItem(pickKey())||'';
   if(!pick)return outcomeHTML('',quick);
   if(!ctx.cardStage)return outcomeHTML(pick,quick);
   return `<div class="actions neg-subnav"><button id="neg-back-outcome">← 修改是否达成一致</button><button id="neg-review-rounds">回看三轮对话</button></div><section id="neg-card-area"></section>`;
  }
  return quick?quickBody(s):roundsBody(s);
 }
 function roundsBody(s){
  const phase=s.team.round,latest=Math.max(1,Math.min(phase,3)),review=ctx.roundReview,archives=[];
  for(let r=1;r<latest;r++)archives.push(`<details class="neg-round-archive"><summary><span>第${r}轮</span>${esc(negotiationRounds[r-1].title)}<small id="neg-arch-count-${r}"></small></summary><div id="neg-msg-r${r}"></div></details>`);
  return `<div class="neg-group-header"><div><h2>${esc(s.team.code)} · A/B立场协商</h2><p>A：${esc(s.team.a_label)}（妈妈方）　B：${esc(s.team.b_label)}（女儿方）</p></div><div class="actions"><button id="neg-private-clues">查看我的调查线索</button><button id="neg-revisit">回访人物</button><button id="neg-intro-open">查看情景说明</button></div></div><div id="neg-controls-notice" role="status"></div><ol id="neg-round-track" class="neg-round-track"></ol><section class="card neg-round-card"><h2 id="neg-round-title"></h2><p id="neg-round-task"></p><button id="neg-round-done" class="primary">我已交流并回应，完成本轮</button><p id="neg-ack-status" class="small"></p></section><div class="neg-two-col"><section class="card neg-chat-card"><h2>本轮对话 · 第${latest}轮</h2><p class="small">只展开最新一轮，前面的轮次收在下方。</p><section class="neg-latest-round"><h3>第${latest}轮 · ${esc(negotiationRounds[latest-1].title)}</h3><div id="neg-msg-r${latest}"></div></section>${archives.join('')}</section><section class="card neg-voice-card"><h2>我的文字回应</h2><div class="neg-voice-flex"><aside class="neg-scaffold"><strong>本轮句式支架</strong><p class="small">挑一句合适的，换成你的内容。</p><ul id="neg-round-phrases"></ul></aside><div class="neg-voice-main">${textBox('discussion')}</div></div></section></div>${review?'<div class="actions"><button id="neg-rounds-back">← 回到结果卡</button></div>':''}<details class="card neg-scaffold-wide"><summary>词语与思路支架</summary>${Object.entries(scaffolds).filter(([title])=>title!=='句式帮助').map(([title,items])=>`<h3>${esc(title)}</h3><ul>${items.map(text=>`<li>${esc(text)}</li>`).join('')}</ul>`).join('')}</details>`;
 }
 function syncGroupedMessages(messages,phase){
  for(let r=1;r<=3;r++){const box=$('#neg-msg-r'+r);if(box){const list=messages.filter(m=>m.round===r);syncMessages(box,list);const n=$('#neg-arch-count-'+r);if(n)n.textContent=`${list.length} 条`}}
  if($('#neg-messages-cur'))syncMessages($('#neg-messages-cur'),messages.filter(m=>m.round===Math.min(phase,3)));
 }
 function update(s,which){
  if(which==='inquiry')ctx.fixed?.update(s.inquiry);
  if($('#neg-role-open'))$('#neg-role-open').textContent=s.control.selection_open?'身份选择已开放':'教师暂未开放身份选择';
  for(const role of ['A','B']){const remaining=s.control[role==='A'?'limit_a':'limit_b']-s.counts[role];if($('#neg-cap-'+role))$('#neg-cap-'+role).textContent=`剩余 ${remaining} / ${s.control[role==='A'?'limit_a':'limit_b']} 名额`;const b=$(`[data-claim-role="${role}"]`);if(b)b.disabled=!!ctx.view||!s.control.selection_open||remaining<=0}
  if($('#neg-paired-go'))$('#neg-paired-go').textContent=(s.control.discussion_open||s.team?.round>1||s.messages?.length||s.card)?'教师已开放协商，开始 →':(s.control.quick_mode?'已配对 · 等待开放协商':'现在请找到你的搭档 →');
  if($('#neg-pair-note'))$('#neg-pair-note').textContent=s.team?`${s.control.quick_mode?'已自动配对':'教师已配对'}：${s.team.code}；同伴${s.student.role==='A'?s.team.b_label:s.team.a_label}，${s.team.both_done?'双方调查已完成':'尚有同伴未完成调查'}。`:'教师尚未配对。先完成自己的调查，不必等待同伴。';
  if(which==='discussion'){
   const phase=s.team.round,round=negotiationRounds[phase-1],open=s.control.discussion_open&&!s.control.paused;
   if($('#neg-controls-notice'))$('#neg-controls-notice').textContent=open?(s.control.quick_mode?'教师已开放协商。请和同伴面对面讨论。':'教师已开放协商。直接在下面写文字。'):s.control.paused?'教师已暂停协商；文字草稿会保留。':'教师已结束协商；仍可查看文字记录。';
   if($('#neg-round-track'))$('#neg-round-track').innerHTML=negotiationRounds.map((r,i)=>`<li class="${phase>i+1?'done':phase===i+1?'current':''}">${i+1} ${r.title}</li>`).join('');
   if($('#neg-round-title'))$('#neg-round-title').textContent=round?`第${phase}轮：${round.title}`:'三轮协商流程已完成';
   if($('#neg-round-task'))$('#neg-round-task').textContent=round?.task||'三轮协商已经完成。请先判断你们是否达成一致，再填写结果卡。';
   if($('#neg-round-phrases'))$('#neg-round-phrases').innerHTML=(round?.phrases||cardPhrases).map(p=>`<li>${p}</li>`).join('');
   if(s.control.quick_mode){
    if($('#neg-round-done')){$('#neg-round-done').disabled=!open||s.team.acks.includes(identity);$('#neg-round-done').textContent='我们讨论完了'}
    if($('#neg-ack-status'))$('#neg-ack-status').textContent=!open?'教师尚未开放协商，或协商已结束。':s.team.acks.includes(identity)?`${s.team.acks.length}/2 已点完成；等同伴也点一次。`:'和同伴讨论完，两人各点一次「我们讨论完了」。';
   }else{
    const bothSpoke=['A','B'].every(role=>s.messages.some(m=>m.role===role&&m.round===phase&&m.confirmed));
    if($('#neg-round-done'))$('#neg-round-done').disabled=!round||!open||!bothSpoke||s.team.acks.includes(identity);
    if($('#neg-ack-status'))$('#neg-ack-status').textContent=round?(bothSpoke?`${s.team.acks.length}/2 已确认完成本轮`:'本轮双方各发送至少一条文字后，再分别确认完成。'):'三轮已结束。没有达成一致也可以提交有效的协商结果。';
   }
   if($('#neg-messages-cur')||$('#neg-msg-r'+Math.min(phase,3)))syncGroupedMessages(s.messages,phase);
   if($('#neg-send-text'))$('#neg-send-text').disabled=!open;
   if($('#neg-text-input'))$('#neg-text-input').disabled=!open;
   if($('#neg-card-area')&&phase>=4&&!ctx.roundReview)mountCard();
  }
  if(which==='summary'){
   const c=s.card,cont=$('#neg-summary-continue');if(cont)cont.hidden=!s.control?.homework_open;
   if($('#neg-summary-card'))$('#neg-summary-card').innerHTML=c?`<p><strong>结果：</strong>${esc(outcomeOptions[c.data.outcome]?.name||'—')}</p><p><strong>协商结果：</strong>${esc(c.data.result)}</p><p><strong>理由：</strong>${esc(c.data.reason)}</p><p><strong>教师评语：</strong>${esc(c.comment||'暂无')}</p><p class="small">提交时间 ${c.submitted?new Date(c.submitted*1000).toLocaleString('zh-CN'):'—'}</p>`:'<p class="small">还没有已提交的结果。</p>';
   for(let r=1;r<=3;r++){const box=$('#neg-summary-msg-'+r);if(box)syncMessages(box,s.messages.filter(m=>m.round===r));const n=$('#neg-summary-count-'+r);if(n)n.textContent=`${s.messages.filter(m=>m.round===r).length} 条`}
  }
  if(which==='homework'){
   const allowed=s.control.homework_open&&s.card?.status==='submitted';$('#neg-homework-gate').textContent=allowed?`任务已发布，教师建议约${Math.round(s.control.homework_seconds/60)}分钟。请独立完成。`:'须小组结果卡正式提交，并由教师发布课后汉语角任务。';updateVoicePermission(allowed);
   const c=$('#neg-homework-context');if(c&&!c.dataset.ready&&s.team){c.dataset.ready='1';c.innerHTML=`<h3>回看本组协商结果</h3><div id="neg-home-card"></div><details><summary>课堂文字记录</summary><div id="neg-home-messages"></div></details>`}
   if($('#neg-home-card'))$('#neg-home-card').innerHTML=s.card?`<span class="tag">${outcomeOptions[s.card.data.outcome]?.name||'尚未提交'}</span><p>${esc(s.card.data.result)}</p><p><strong>理由：</strong>${esc(s.card.data.reason)}</p><p><strong>教师反馈：</strong>${esc(s.card.comment||'暂无')}</p>`:'尚无小组结果';if($('#neg-home-messages'))syncMessages($('#neg-home-messages'),s.messages);
   const hw=$('#neg-homework-result'),hwKey=JSON.stringify(s.homework);if(hw.dataset.key!==hwKey){hw.dataset.key=hwKey;hw.innerHTML=s.homework?`<div class="feedback"><h3>个人作业已提交</h3><p>${esc(s.homework.transcript)}</p>${scoreHTML(s.homework.score)}<button id="neg-play-homework">回听个人作业</button><p>教师反馈：${esc(s.homework.feedback||'暂无')}</p></div>`:'';$('#neg-play-homework')?.addEventListener('click',()=>playVoice(s.homework.voice,$('#neg-homework-result')));}
  }
 }
 function openClues(){const s=ctx.state,d=document.createElement('dialog');d.className='clue-dialog';const total=s.inquiry?.thresholds?.minTotal||3;d.innerHTML='<h2>我的调解线索板</h2>'+fixedBoardHTML(s.clues,total)+(s.control?.quick_mode&&s.team?`<h2>同伴的线索 · ${esc(s.team.a===identity?s.team.b_label:s.team.a_label)}</h2>`+fixedBoardHTML(s.team.peer_clues||[],total):'')+'<button>收起线索板</button>';document.body.append(d);d.querySelector('button').onclick=()=>d.close();d.onclose=()=>d.remove();d.showModal()}
 async function playVoice(id,container){try{let player=container.querySelector(`audio[data-voice-id="${id}"]`);if(!player){const url=await loadVoice(id);ctx.urls.push(url);player=document.createElement('audio');player.controls=true;player.src=url;player.dataset.voiceId=id;container.append(player)}document.querySelectorAll('audio').forEach(a=>{if(a!==player)a.pause()});player.play().catch(()=>{})}catch(e){error(e.message)}}
 function scoreHTML(score){
  if(!score)return '';
  const s=score.scores||{};
  const dims=[['完成度',s.completion],['要点',s.content],['衔接',s.coherence],['流利',s.fluency]];
  return `<section class="neg-score-card"><span class="tag">AI 初评</span><h4>${esc(score.grade)} · ${score.total} 分</h4><div class="neg-score-dims">${dims.map(([k,v])=>`<span>${k} ${v??'—'}</span>`).join('')}</div>${score.praise?`<p class="neg-score-praise"><strong>做得好的地方</strong>${esc(score.praise)}</p>`:''}${score.comments&&score.comments.length?`<div class="neg-score-tips"><strong>怎么改</strong><ul>${score.comments.map(c=>`<li>${esc(c)}</li>`).join('')}</ul></div>`:''}<small>AI 初评仅供参考，以教师复核为准。</small></section>`;
 }
 function syncMessages(container,messages){if(!container)return;for(const [index,m] of messages.entries()){let node=container.querySelector(`[data-message="${m.id}"]`);if(!node){node=document.createElement('article');node.className='neg-message';node.dataset.message=m.id;node.innerHTML=`<strong>${esc(m.role)} · ${m.role==='A'?'妈妈方':'女儿方'}</strong><span class="small"> 第${m.round}轮 · ${new Date(m.created*1000).toLocaleTimeString('zh-CN',{hour:'2-digit',minute:'2-digit'})}</span><p class="neg-message-text"></p>`;container.append(node)}
   node.querySelector('.neg-message-text').textContent=m.transcript||'（没有文字）';
   const before=container.children[index];if(before!==node)container.insertBefore(node,before||null);
  }if(!messages.length&&!container.children.length)container.innerHTML='<p class="neg-empty small">还没有发言。</p>';else if(messages.length)container.querySelector('.neg-empty')?.remove()}
 function voiceBox(kind){return `<div class="neg-voice-box"><p class="small">建议2—3分钟。录完核对文字再提交。</p><div class="actions"><button id="neg-record">开始录音</button><button id="neg-stop" disabled>停止录音</button><span id="neg-record-time">00:00</span></div><label>或选择本机已有录音<input id="neg-audio-file" type="file" accept="audio/*"></label><div id="neg-draft-preview"></div><p id="neg-voice-status" role="status"></p><div id="neg-voice-confirm" hidden><details><summary>未经修改的机器转写</summary><p id="neg-raw-draft"></p></details><label>请核对并修正实际说出的内容<textarea id="neg-transcript" maxlength="6000"></textarea><button type="button" id="neg-voice-speak" class="voice-input-btn" title="说一段话，自动转成文字填入">🎙 语音输入</button></label><button id="neg-send-voice" class="primary">确认文字并提交个人作业</button></div><button id="neg-retry-upload" hidden>重试上传保留的录音</button></div>`}
 function textBox(kind,quick=false){return `<div class="neg-text-box"><p class="small">${quick?'B 先说，A 后说。写三句话：立场 → 回应 → 建议。':'用三句话：立场 → 回应 → 建议。'}</p><label>我的发言<textarea id="neg-text-input" maxlength="2000" rows="5" placeholder="${quick?'先写你的立场，再回应同伴，最后给一个建议。':'先回应同伴一句，再说你的理由和建议。'}"></textarea></label><div class="actions"><button id="neg-send-text" class="primary">发送给同伴</button></div><p id="neg-text-status" role="status" class="small"></p></div>`}
function bindText(kind){const key=`neg-text-draft:${identity}:${ctx.state.team?.id}:${ctx.state.team.round}:${kind}`,area=$('#neg-text-input'),status=t=>{if($('#neg-text-status'))$('#neg-text-status').textContent=t};if(!area)return;area.value=localStorage.getItem(key)||'';area.oninput=()=>localStorage.setItem(key,area.value);$('#neg-send-text').onclick=async()=>{const text=area.value.trim();if(text.length<2){status('先写一句再发送。');return}const btn=$('#neg-send-text');btn.disabled=true;status('正在发送…');localStorage.removeItem(key);try{await act('message',{team:ctx.state.team.id,text});if($('#neg-text-input'))$('#neg-text-input').value='';if($('#neg-text-status'))$('#neg-text-status').textContent='已发送给同伴。'}catch(e){localStorage.setItem(key,text);if($('#neg-text-input'))$('#neg-text-input').value=text;status('没有发送成功，文字还在，可以再试。');if($('#neg-send-text'))$('#neg-send-text').disabled=false}}}
 function updateVoicePermission(allowed){ctx.voiceAllowed=allowed;if($('#neg-record'))$('#neg-record').disabled=!allowed||ctx.recorder.recording||ctx.recorder.pending||ctx.uploading;if($('#neg-audio-file'))$('#neg-audio-file').disabled=!allowed||ctx.recorder.recording||ctx.uploading;if($('#neg-send-voice'))$('#neg-send-voice').disabled=!allowed||ctx.uploading;}
 async function bindVoice(kind){const key=`neg-voice-draft:${identity}:${ctx.state.team?.id}:${kind}`;ctx.voiceKey=key;ctx.voiceKind=kind;ctx.pendingVoice=null;ctx.blob=null;
  const status=t=>{if($('#neg-voice-status'))$('#neg-voice-status').textContent=t};
  async function keep(blob,recover=false){ctx.blob=blob;const existing=recover?JSON.parse(localStorage.getItem(key)||'null'):null;ctx.voiceMeta={clientId:existing?.clientId||crypto.randomUUID(),team:ctx.state.team.id,kind};localStorage.setItem(key,JSON.stringify(ctx.voiceMeta));await audioStore('put',key,blob);const url=URL.createObjectURL(blob);ctx.urls.push(url);$('#neg-draft-preview').innerHTML=`<audio controls src="${url}"></audio><a download="我的录音.wav" href="${url}">保存录音副本</a>`;await upload()}
  async function upload(){if(!ctx.blob||ctx.uploading)return;
  const check=(()=>{if(ctx.blob.size<46)return '这段录音是空的，请重新录一次。';return ''})();
  if(check){status(check);$('#neg-retry-upload').hidden=false;return}
  ctx.uploading=true;updateVoicePermission(ctx.voiceAllowed);status('正在保存到教师本机并离线识别，尚未发送给同伴…');try{const v=await flowRequest('voice',{...ctx.voiceMeta,wav:await base64Blob(ctx.blob)});if(!alive())return;ctx.pendingVoice=v;$('#neg-voice-confirm').hidden=false;$('#neg-transcript').value=v.transcript||v.raw_transcript;$('#neg-raw-draft').textContent=v.raw_transcript||'识别不可用，请据实填写，不会自动编造转写。';status(v.asr_status==='manual-required'?'离线识别未完成，请回听并手动填写。':'识别已完成，请核对文字后再确认。');$('#neg-retry-upload').hidden=true}catch(e){status(e.message+' 录音已保留在本浏览器，可点「重试上传」；若反复失败，请重新录一段（3秒以上、安静环境）。');$('#neg-retry-upload').hidden=false}finally{ctx.uploading=false;updateVoicePermission(ctx.voiceAllowed)}}
  $('#neg-record').onclick=async()=>{try{document.querySelectorAll('audio').forEach(a=>a.pause());await ctx.recorder.start();$('#neg-stop').disabled=false;updateVoicePermission(ctx.voiceAllowed);status('正在录音…结束后可回听，语音不会自动发送。')}catch(e){status('麦克风未能开启，请检查本机权限；可选择已有录音。')}};
  $('#neg-stop').onclick=async()=>{const blob=await ctx.recorder.stop();$('#neg-stop').disabled=true;updateVoicePermission(ctx.voiceAllowed);if(blob)await keep(blob)};
  $('#neg-audio-file').onchange=async e=>{if(e.target.files[0]){try{await keep(await importRecording(e.target.files[0]))}catch(err){status(err.message)}}};$('#neg-retry-upload').onclick=upload;
  $('#neg-send-voice').onclick=async()=>{if(!ctx.pendingVoice)return;try{const data=await act('voice-confirm',{id:ctx.pendingVoice.id,version:ctx.pendingVoice.version,transcript:$('#neg-transcript').value});localStorage.removeItem(key);await audioStore('delete',key);ctx.pendingVoice=null;ctx.blob=null;$('#neg-voice-confirm').hidden=true;$('#neg-draft-preview').innerHTML='';status('个人作业已提交。')}catch{}};
  const speakBtn=$('#neg-voice-speak');if(speakBtn){const ta=$('#neg-transcript');if(speechSupported())attachSpeechButton(speakBtn,ta,status);else speakBtn.disabled=true;}
  try{if(localStorage.getItem(key)){const blob=await audioStore('get',key);if(blob&&alive())await keep(blob,true)}}catch{status('旧录音草稿读取失败，请保留本机音频副本。')}
 }
 let cardController=null;
 function mountCard(){const area=$('#neg-card-area');if(!area)return;if(!area.dataset.mounted){area.dataset.mounted='1';cardController=createCard(area,()=>ctx.state,poll,error,()=>alive())}cardController?.update(ctx.state)}
 function tickQuick(){}
 const ticker=setInterval(()=>{if(!alive()){clearInterval(ticker);ctx.recorder.dispose();ctx.urls.forEach(URL.revokeObjectURL);return}if(ctx.recorder.recording&&$('#neg-record-time')){const n=Math.floor((Date.now()-ctx.recorder.started)/1000);$('#neg-record-time').textContent=`${String(Math.floor(n/60)).padStart(2,'0')}:${String(n%60).padStart(2,'0')}`;if(n>=(ctx.voiceKind==='homework'?600:120))$('#neg-stop').click()}tickQuick()},1000);
 const interval=setInterval(()=>{if(!alive())clearInterval(interval);else poll()},2500);
 ownAccess().then(poll).catch(e=>{if(alive())root.innerHTML=`<section class="card"><h2>请先连接个人学习会话</h2><p>${esc(e.message)}</p><button id="neg-return">返回首页</button></section>`;$('#neg-return')?.addEventListener('click',()=>go('student'))});
}
function createCard(area,getState,poll,error,alive){
 const s=getState(),key=`neg-card-draft:${s.learner.id}:${s.team.id}`,pick=localStorage.getItem(`neg-outcome-pick:${s.learner.id}:${s.team.id}`)||'';let current=null,dirty=null,sequence=0,saving=false,timer,conflict=null;
 try{dirty=JSON.parse(localStorage.getItem(key)||'null')}catch{}
 area.innerHTML=`<section class="card neg-outcome-card"><span class="eyebrow">共同成果 · A/B分别确认</span><h2>家庭调解·协商结果卡</h2><p>${esc(s.team.code)} · A ${esc(s.team.a_label)}（妈妈方代表） · B ${esc(s.team.b_label)}（女儿方代表）</p><p>情境：《一个人的旅行》</p><p id="neg-card-save-status" role="status"></p><fieldset><legend>一、你们是否达成一致？</legend>${Object.entries(outcomeOptions).map(([k,v])=>`<label><input type="radio" name="neg-outcome" value="${k}">${v.name}</label>`).join('')}</fieldset><label><span id="neg-result-prompt">二、你们的协商结果是什么？</span><div class="neg-field-row"><textarea id="neg-result" maxlength="2000"></textarea><button type="button" class="voice-input-btn" data-voice-input="result" title="录一段语音，自动转成文字填入">🎙 语音输入</button></div></label><label><span id="neg-reason-prompt">三、为什么会得到这样的结果？</span><div class="neg-field-row"><textarea id="neg-reason" maxlength="2000"></textarea><button type="button" class="voice-input-btn" data-voice-input="reason" title="录一段语音，自动转成文字填入">🎙 语音输入</button></div></label><details><summary>句式支架 · 请用自己的内容</summary><ul>${cardPhrases.map(t=>`<li>${t}</li>`).join('')}</ul></details><p class="small">“没有达成一致”也是有效结果，不扣分。结果和理由各至少8字，系统只核验填写完整，不判断哪一方正确。</p><div id="neg-card-conflict" role="alert"></div><p id="neg-card-confirmations"></p><div class="actions"><button id="neg-save-card">保存草稿</button><button id="neg-confirm-card">我确认这份协商结果</button><button id="neg-submit-card" class="primary">正式提交小组结果</button></div><p id="neg-card-comment"></p></section>`;
 const $=sel=>area.querySelector(sel),status=t=>$('#neg-card-save-status').textContent=t;
 function read(){return {outcome:$('[name="neg-outcome"]:checked')?.value||'',result:$('#neg-result').value,reason:$('#neg-reason').value}}
 function prompts(){const o=outcomeOptions[read().outcome];$('#neg-result-prompt').textContent='二、'+(o?.result||'你们的协商结果是什么？');$('#neg-reason-prompt').textContent='三、'+(o?.reason||'为什么会得到这样的结果？')}
 function fill(data){const outcome=data.outcome||pick;area.querySelectorAll('[name="neg-outcome"]').forEach(n=>n.checked=n.value===outcome);$('#neg-result').value=data.result||'';$('#neg-reason').value=data.reason||'';prompts()}
 function changed(){sequence++;dirty={team:getState().team.id,version:dirty?.version??current?.version??0,data:read(),requestId:crypto.randomUUID()};localStorage.setItem(key,JSON.stringify(dirty));prompts();status('本机草稿已保留，正在同步…');clearTimeout(timer);timer=setTimeout(save,700)}
 area.querySelectorAll('textarea,[name="neg-outcome"]').forEach(n=>n.addEventListener('input',changed));
 function showConflict(card){conflict=card;$('#neg-card-conflict').innerHTML=`<div class="feedback"><strong>另一位同伴已保存新版本，你的草稿没有被覆盖。</strong><p>服务器第${card.version}版：${esc(outcomeOptions[card.data.outcome]?.name||'未选择')}</p><p>${esc(card.data.result)}</p><p>理由：${esc(card.data.reason)}</p><p>请对比当前输入框中的草稿，先手动合并，再保存。</p><button id="neg-card-merge">已核对并合并，保存我的修改</button><button id="neg-card-use-remote">采用服务器版本</button></div>`;$('#neg-card-merge').onclick=()=>{dirty={team:getState().team.id,version:conflict.version,data:read(),requestId:crypto.randomUUID()};localStorage.setItem(key,JSON.stringify(dirty));conflict=null;$('#neg-card-conflict').innerHTML='';save()};$('#neg-card-use-remote').onclick=()=>{dirty=null;localStorage.removeItem(key);fill(conflict.data);current=conflict;conflict=null;$('#neg-card-conflict').innerHTML='';update(getState())}}
 async function save(){if(!dirty||saving||conflict)return;const s=getState();if(!s.control.card_open||!s.team.submit_allowed||s.control.paused||!s.control.discussion_open){status('教师尚未开放或暂时关闭提交；草稿在本机保留。');return}const sent=structuredClone(dirty),seq=sequence;saving=true;status('正在同步草稿…');try{const result=await flowRequest('card',sent);if(!alive())return;current=result.card;if(seq===sequence){dirty=null;localStorage.removeItem(key);fill(current.data)}else{dirty.version=current.version;localStorage.setItem(key,JSON.stringify(dirty))}status(`已同步 · 第${current.version}版`);await poll()}catch(e){if(e.card)showConflict(e.card);status(e.message+' 本机草稿保留。')}finally{saving=false;if(dirty&&!conflict&&sequence!==seq)timer=setTimeout(save,700)}}
 async function confirm(submit){await save();if(dirty||saving||conflict){status('请先解决草稿同步或版本冲突。');return}try{const result=await flowRequest(submit?'card-submit':'card-confirm',{team:getState().team.id,version:current.version});current=result.card;await poll()}catch(e){if(e.card){current=e.card;fill(current.data)}status(e.message)}}
 $('#neg-save-card').onclick=save;$('#neg-confirm-card').onclick=()=>confirm(false);$('#neg-submit-card').onclick=()=>confirm(true);
 let cardRec=null,asrBusy=false,cardOpen=true;
 async function toggleVoice(btn){
  const target=btn.dataset.voiceInput,ta=$('#neg-'+target);
  if(asrBusy)return;
  if(cardRec&&cardRec.recording){
   asrBusy=true;area.querySelectorAll('[data-voice-input]').forEach(b=>b.disabled=true);btn.textContent='识别中…';
   try{
    const blob=await cardRec.stop();
    if(blob){const v=await flowRequest('asr',{wav:await base64Blob(blob)});const text=(v.text||'').trim();
     if(text){const cur=ta.value.replace(/\s+$/,'');ta.value=cur?cur+'，'+text:text;changed()}
     status(v.asr_status==='manual-required'?'离线识别未完成，请手动填写。':'语音已转写，请核对后再保存。')}
   }catch(e){status(e.message||'语音识别失败，可直接输入文字。')}
   finally{cardRec=null;asrBusy=false;area.querySelectorAll('[data-voice-input]').forEach(b=>{b.textContent='🎙 语音输入';b.disabled=!cardOpen})}
  }else{
   try{cardRec=new TurnRecorder();await cardRec.start();btn.textContent='■ 结束并识别';area.querySelectorAll('[data-voice-input]').forEach(b=>{if(b!==btn)b.disabled=true})}
   catch(e){cardRec=null;status('麦克风未能开启，可直接输入文字。')}
  }
 }
 area.querySelectorAll('[data-voice-input]').forEach(b=>{
  const ta=$('#neg-'+b.dataset.voiceInput);
  if(speechSupported()) attachSpeechButton(b,ta,status);
  else b.onclick=()=>toggleVoice(b);
 });
 function update(s){if(!s.card)return;const c=s.card;if(!current||c.version>=current.version)current=c;if(!dirty)fill(current.data);else if(!saving&&!conflict&&current.version!==dirty.version)showConflict(current);
  const open=s.team.submit_allowed&&s.control.card_open&&s.control.discussion_open&&!s.control.paused&&c.status!=='submitted';cardOpen=open;area.querySelectorAll('textarea,input').forEach(n=>n.disabled=!open);area.querySelectorAll('[data-voice-input]').forEach(b=>b.disabled=!open||asrBusy);$('#neg-save-card').disabled=!open||saving;$('#neg-confirm-card').disabled=!open||!!dirty||!!conflict;$('#neg-submit-card').disabled=!open||!!dirty||c.a_confirm!==c.version||c.b_confirm!==c.version;$('#neg-card-confirmations').textContent=`第${c.version}版 · A${c.a_confirm===c.version?'已确认':'未确认'} · B${c.b_confirm===c.version?'已确认':'未确认'}`;$('#neg-card-comment').textContent='教师评语：'+(c.comment||'暂无');if(c.status==='submitted'){status('已正式提交 · '+new Date(c.submitted*1000).toLocaleString('zh-CN'));localStorage.removeItem(key);dirty=null}else if(!dirty&&!saving)status(open?`已同步 · 第${c.version}版。任何修改都会取消双方确认。`:'等待教师开放结果卡提交。');if(dirty&&!saving&&!conflict&&open)save();
 }
 if(dirty)fill(dirty.data);return {update};
}
window.addEventListener('beforeunload',e=>{if(workflowBusy()){e.preventDefault();e.returnValue=''}});
