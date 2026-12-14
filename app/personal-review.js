import {npcLines} from './npc-lines.js';
import {soundPanel,voiceButtons,mountNpcAudio} from './npc-audio.js';
import {current,activeId,update} from './learning-progress.js';
import {levels,characters,GAME_VERSION,freshGame,levelPassed,taskIds,gamePassed} from './game-content.js';
let previewState=freshGame();
const $=s=>document.querySelector(s),e=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const avatar=(id,extra='')=>`<img class="npc-avatar ${extra}" src="/app/assets/${characters[id].img}.png" alt="${characters[id].name}教材头像">`;
export function renderPersonalReview(shell,navigate,preview=false){
 let state=structuredClone(preview?previewState:current().review);
 if(state.version!==GAME_VERSION){state=freshGame();if(!preview)update(activeId(),p=>{p.previousReview=p.review})}
 const save=()=>{if(preview)previewState=state;else update(activeId(),p=>p.review=state)};
 const draw=()=>renderPersonalReview(shell,navigate,preview);
 // Never allow a saved current-level pointer to bypass unsolved levels.
 const firstLocked=levels.findIndex((_,i)=>!state.badges[i]);
 let li=firstLocked<0?2:firstLocked;
 if(state.reviewing&&state.level!=null&&state.badges[state.level]){li=state.level}
 state.level=li;
 const level=levels[li],passed=levelPassed(state,li),total=Object.keys(state.solved).filter(id=>taskIds.includes(id)&&state.solved[id]).length;
 const feedbackTask=li!==0&&state.feedback?.ok?level.tasks.find(x=>x.id===state.feedback.taskId):null;
 const cursorTask=state.cursor?level.tasks.find(x=>x.id===state.cursor):null;
 const t=feedbackTask||(li===0&&state.selection.length&& !state.solved[level.tasks[state.selection[0]]?.id]?level.tasks[state.selection[0]]:(cursorTask||level.tasks.find(x=>!state.solved[x.id])||level.tasks[0]));
 const npc=li===0?'chen':li===1?'tian':t?.npc||'park';
 const fb=state.feedback,mood=fb?.ok?'✧':fb?'?':'…';
 const header=`<div class="game-title"><div><span class="eyebrow">GROWTH QUEST · 第12课</span><h1>成长秘籍大挑战</h1></div><span class="tag">个人闯关 · 约5—8分钟</span></div><div class="quest-track">${levels.map((l,i)=>{const cls=state.badges[i]?'won':i===li?'now':'sealed';const inner=`<span>${state.badges[i]?'✓':i>li?'🔒':l.symbol}</span><small>第${i+1}关</small><strong>${l.title}</strong>`;return state.badges[i]?`<button type="button" class="quest-stop ${cls}" data-jump="${i}" title="点击复习第${i+1}关">${inner}</button>`:`<div class="quest-stop ${cls}">${inner}</div>`}).join('')}</div>`;
 const audioKey=(id)=>`${preview?'preview':activeId()}:${id}:${state.attempts[id.split('-')[0]]||0}`;
 const bindTrack=()=>{document.querySelectorAll('[data-jump]').forEach(b=>b.onclick=()=>{const i=Number(b.dataset.jump);if(!state.badges[i])return;const p=levels[i].tasks;state.level=i;state.reviewing=true;state.cursor=p[p.length-1].id;state.selection=[];state.feedback=null;save();draw()})};
 const dialogue=(id,happy=false)=>{const line=npcLines[id];return `<div class="npc-dialogue"><div class="npc-face">${avatar(line.npc,happy?'happy':id.endsWith('-wrong')?'thinking':'')}<span class="face-reaction" aria-label="游戏表情">${happy?'😄':id.endsWith('-wrong')?'🤔':'🙂'}</span></div><div class="speech"><strong>${characters[line.npc].name}</strong><p id="npc-caption" data-line="${id}">${e(line.text)}</p>${voiceButtons()}</div></div>`};
 const home=soundPanel()+'<button data-nav="student" class="quest-back">← 返回首页，进度自动保存</button>';
 const party=Object.keys(characters).map(id=>`<div>${avatar(id)}<span>${characters[id].name}</span></div>`).join('');
 if(gamePassed(state)&&!(state.reviewing&&state.level!=null&&state.badges[state.level])){
 shell(`<div class="quest">${home}${header}<section class="passport"><div class="passport-seal">✓</div><span class="eyebrow">THREE BADGES · ALL CLEAR</span><h2>家庭调解员资格证</h2><p>词语、句式、课文线索，全部破解。</p><div class="npc-party">${party}</div>${dialogue("passport",true)}<div class="badge-shelf">${levels.map(l=>`<span>${l.symbol} ${l.badge}</span>`).join('')}</div><p>${taskIds.length}项任务全部答对 · 已解锁家庭调解室<br><small>先独立调查，再由教师将A、B身份配对。</small></p><div class="actions"><button data-nav="mediation" class="primary">带着资格证，进入家庭调解室 →</button><button data-nav="student">返回首页</button></div></section></div>`);mountNpcAudio("passport",audioKey("passport"));bindTrack();return;
 }
 if(!state.started){
 shell(`<div class="quest">${home}${header}<section class="quest-opening"><div class="quest-illustration"><div class="book-cover">成长<br>秘籍<span>生活 · 表达 · 理解</span></div><div class="npc-party">${party}</div></div><div><span class="eyebrow">你的语言闯关</span><h2>集齐三枚徽章，<br>拿到调解员资格证。</h2><p class="small">每关全对才能进下一关。答错可以再试，答对的会保留。</p>${dialogue("ready")}<button id="quest-start" class="primary">打开成长秘籍 →</button></div></section></div>`);
 mountNpcAudio('ready',audioKey('ready'));bindTrack();
 $('#quest-start').onclick=()=>{state.started=true;save();draw()};return;
 }
 if(passed&&!state.reviewing){
 shell(`<div class="quest">${home}${header}<section class="badge-reveal"><div class="badge-medal">${level.symbol}</div><span class="tag">第${li+1}关 · 100%正确</span><h2>${level.badge}</h2>${dialogue("win"+li,true)}${li===1?'<p class="small">试着用刚复习的句式，口头说一句自己的经历。不设唯一答案，也不计分。</p>':""}${state.feedback?.ok?`<p class="feedback">${e(state.feedback.message)}</p>`:""}<button id="claim-badge" class="primary">${li===2?'领取第三枚徽章和资格证':'领取徽章，解锁下一关 →'}</button></section></div>`);
 mountNpcAudio('win'+li,audioKey('win'+li),'win');bindTrack();
 $('#claim-badge').onclick=()=>{state.badges[li]=true;state.selection=[];state.feedback=null;state.cursor=null;state.reviewing=false;save();draw()};return;
 }
 const attempts=state.attempts[t.id]||0;
 const ti=level.tasks.indexOf(t);
 const selectedPieces=feedbackTask&&t.type==='order'?t.pieces.map((_,i)=>i):state.selection;
 const feedback=fb?`<div class="quest-feedback ${fb.ok?'success':'retry'}" role="status"><strong>${fb.ok?'✦ 解锁一条成长线索':'再试一次，答对的会保留'}</strong><p>${e(fb.message)}</p>${fb.source?`<small>${fb.source}</small>`:""}</div>`:'';
 const canPrev=ti>0||li>0;
 const prevLabel=ti>0?'← 上一题':(li>0?'← 上一关':'已是第一题');
 const prevBtn=li!==0&&!feedbackTask?`<div class="actions"><button id="prev-task" ${canPrev?'':'disabled'}>${prevLabel}</button></div>`:'';
 const resumeBtn=state.reviewing?`<div class="actions"><button id="resume-current" class="primary">返回继续当前关卡 →</button></div>`:'';
 const lineId=fb?.lineId||(li===0?'intro0':state.introduced?.[li]?t.id+'-prompt':'intro'+li);
 const npcLine=npcLines[lineId].text;
 let board='';
 if(li===0){
  const right=[2,0,3,1];
  board=`<p class="game-instruction">① 点左边的词　② 点右边的词</p><div class="match-board"><div>${level.tasks.map((x,i)=>`<button data-left="${i}" class="gift-token ${state.selection[0]===i?'selected':''} ${state.solved[x.id]?'solved':''}" ${state.solved[x.id]?'disabled':''}>${state.solved[x.id]?'✓':'◇'} ${x.left}</button>`).join('')}</div><div>${right.map(i=>`<button data-right="${i}" class="gift-token ${state.solved[level.tasks[i].id]?'solved':''}" ${state.solved[level.tasks[i].id]?'disabled':''}>${level.tasks[i].right} ${state.solved[level.tasks[i].id]?'✓':''}</button>`).join('')}</div></div>`;
 }else if(t.type==='order'){
  board=`<p class="case-number">${li===2?'档案关系':'句子修复'} · ${level.tasks.indexOf(t)+1} / ${level.tasks.length}</p><h3>${t.prompt}</h3><div class="sentence-slots" aria-label="已排列词块">${selectedPieces.length?selectedPieces.map((j,n)=>`<button data-remove="${n}" title="移回词块区">${t.pieces[j]} ×</button>`).join(''):'<span>按顺序点下面的词，放到这里</span>'}</div><div class="word-bank">${t.bank.map(j=>`<button data-piece="${j}" ${selectedPieces.includes(j)?'disabled':''}>${t.pieces[j]}</button>`).join('')}</div><div class="actions"><button id="check-order" class="primary" ${selectedPieces.length===t.pieces.length?'':'disabled'}>检查${li===2?'记录':'句子'}</button><button id="reset-order">重新来</button></div>`;
 }else{
  board=`<p class="case-number">${li===2?'侦探线索':'对话修复'} · ${level.tasks.indexOf(t)+1} / ${level.tasks.length}</p><h3>${t.prompt}</h3><div class="${t.type==='person'?'suspect-cards':'choice-tiles'}">${t.options.map((o,j)=>`<button data-option="${j}">${t.type==='person'?avatar(['chen','park','tian'][j]):''}<span>${o}</span></button>`).join('')}</div>`;
 }
 shell(`<div class="quest">${home}${header}<section class="quest-arena"><div class="arena-top"><span class="tag">${level.subtitle}</span><span>${total} / ${taskIds.length} 条秘籍已收集</span></div>${dialogue(lineId,!!fb?.ok)}<div class="challenge-board">${board}${prevBtn}${resumeBtn}${feedbackTask?'<button id="next-npc" class="primary">继续听下一条线索 →</button>':""}</div>${feedback}<details class="quest-hint" ${attempts>0?'open':''}><summary>需要提示吗？</summary><p>${t.hint}${attempts>=2&&li!==1?`<br>再看一下答案：${t.explain}`:''}</p></details><p class="asset-note">核验依据：${t.source}</p></section></div>`);
 mountNpcAudio(lineId,audioKey(lineId),fb?(fb.ok?'success':'retry'):null);bindTrack();
 const respond=(ok,task=t)=>{state.attempts[task.id]=(state.attempts[task.id]||0)+1;if(ok){state.solved[task.id]=true;state.cursor=null}state.introduced={...state.introduced,[li]:true};state.feedback={ok,taskId:task.id,lineId:task.id+(ok?'-correct':'-wrong'),message:ok?task.explain:npcLines[task.id+'-wrong'].text,source:task.source};state.selection=[];save();draw()};
 document.querySelectorAll('[data-left]').forEach(b=>b.onclick=()=>{state.selection=[Number(b.dataset.left)];state.feedback=null;save();draw()});
 document.querySelectorAll('[data-right]').forEach(b=>b.onclick=()=>{const chosen=state.selection[0];if(chosen===undefined){state.feedback={ok:false,lineId:'select-first',message:npcLines['select-first'].text};save();draw();return}const task=level.tasks[chosen];respond(chosen===Number(b.dataset.right),task)});
 if($('#next-npc')){document.querySelectorAll('[data-option],[data-piece],[data-remove],#check-order,#reset-order').forEach(b=>b.disabled=true);$('#next-npc').onclick=()=>{state.feedback=null;state.selection=[];state.cursor=null;save();draw()}}
 document.querySelectorAll('[data-piece]').forEach(b=>b.onclick=()=>{state.selection.push(Number(b.dataset.piece));save();draw()});
 document.querySelectorAll('[data-remove]').forEach(b=>b.onclick=()=>{state.selection.splice(Number(b.dataset.remove),1);save();draw()});
 if($('#reset-order'))$('#reset-order').onclick=()=>{state.selection=[];save();draw()};
 if($('#check-order'))$('#check-order').onclick=()=>respond(state.selection.every((j,i)=>j===i));
 document.querySelectorAll('[data-option]').forEach(b=>b.onclick=()=>respond(Number(b.dataset.option)===t.answer));
 if($('#prev-task'))$('#prev-task').onclick=()=>{const i=level.tasks.indexOf(t);if(i>0){state.cursor=level.tasks[i-1].id;state.selection=[];state.feedback=null;save();draw()}else if(li>0){const p=levels[li-1].tasks;state.level=li-1;state.reviewing=true;state.cursor=p[p.length-1].id;state.selection=[];state.feedback=null;save();draw()}};
 if($('#resume-current'))$('#resume-current').onclick=()=>{state.reviewing=false;state.level=firstLocked;state.cursor=null;state.selection=[];state.feedback=null;save();draw()};
}
