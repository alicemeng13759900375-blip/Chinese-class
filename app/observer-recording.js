import {audioStore} from './storage.js';
import {TurnRecorder,importRecording,flowRequest,base64Blob,esc,ownAccess} from './negotiation-transport.js';
import {observerAudioValid} from './observer-state.js';
// Reuse the existing local audio database and 16k PCM recorder. After saving,
// students confirm the transcript, then request a rule-based AI first review.
export function mountObserverRecording(root,{learner,level,entry,preview,onSave,onUpdate=()=>{},onMissing,onStatus,onStart=()=>{}}){
 let recorder=new TurnRecorder(),micAttempt=0;let disposed=false,phase='loading',blob=null,seconds=0,heard=false,url='',saved=null,timer=null,draft=false,transcript='',score=null;
 const alive=()=>!disposed&&root.isConnected;
 const busy=()=>['requesting','recording','processing','saving','transcribing','scoring'].includes(phase);
 const scoreReady=()=>!level.recording?.requireScore||!!(transcript.trim()&&score&&Number.isFinite(Number(score.total)));
 const ready=()=>!!saved&&!draft&&phase==='idle'&&scoreReady();
 const $=s=>root.querySelector(s),max=level.recording?.maxSeconds||90,min=level.recording?.minSeconds||2;
 root.innerHTML=`<div class="observer-record-actions"><button type="button" id="observer-record-start">开始录音</button><button type="button" id="observer-record-stop" disabled>停止录音</button><span id="observer-record-clock" role="timer">00:00</span></div><div id="observer-record-player"></div><div class="observer-record-actions"><button type="button" id="observer-record-save" class="primary" disabled>确认并保存录音</button><button type="button" id="observer-record-cancel" hidden>放弃本次录音</button></div><details class="observer-record-import"><summary>麦克风不可用？选择已有录音</summary><label>选择本人的音频文件<input id="observer-record-file" type="file" accept="audio/*"></label><p class="small">文字不能替代录音。</p></details><p id="observer-record-status" role="status">正在检查本机录音…</p><section class="observer-ai-panel" id="observer-ai" hidden><div class="observer-ai-head"><strong>AI 初评</strong><span>先核对文字，再看评价</span></div><p class="small">系统只根据你核对后的中文和录音时长评分，不评发音。</p><label>你的中文表达<textarea id="observer-ai-text" rows="4" maxlength="6000" placeholder="可以回听录音，把机器识别错的地方改过来。"></textarea></label><div class="observer-record-actions"><button type="button" id="observer-ai-run" class="primary" disabled>确认文字，生成 AI 初评</button></div><p id="observer-ai-status" role="status"></p><div id="observer-ai-result"></div></section>`;
 function message(text){if(alive())$('#observer-record-status').textContent=text}
 function aiMessage(text){if(alive())$('#observer-ai-status').textContent=text}
 function scoreHTML(value){
  if(!value)return '';
  const s=value.scores||{};
  const dims=[['完成度',s.completion],['要点',s.content],['衔接',s.coherence],['流利',s.fluency]];
  return `<section class="neg-score-card"><span class="tag">AI 初评</span><h4>${esc(value.grade)} · ${value.total} 分</h4><div class="neg-score-dims">${dims.map(([k,v])=>`<span>${k} ${v??'—'}</span>`).join('')}</div>${value.praise?`<p class="neg-score-praise"><strong>做得好的地方</strong>${esc(value.praise)}</p>`:''}${value.comments&&value.comments.length?`<div class="neg-score-tips"><strong>怎么改</strong><ul>${value.comments.map(c=>`<li>${esc(c)}</li>`).join('')}</ul></div>`:''}<small>AI 初评仅供参考，以教师复核为准。</small></section>`;
 }
 function refresh(){if(!alive())return;$('#observer-record-start').disabled=busy()||phase==='loading';$('#observer-record-start').textContent=saved?'重新录音':'开始录音';$('#observer-record-stop').disabled=!['requesting','recording'].includes(phase);$('#observer-record-stop').textContent=phase==='requesting'?'取消等待':'停止录音';$('#observer-record-file').disabled=busy()||phase==='loading';$('#observer-record-save').disabled=!draft||phase!=='idle';$('#observer-record-cancel').hidden=!draft||busy();$('#observer-record-clock').textContent=String(Math.floor(seconds/60)).padStart(2,'0')+':'+String(Math.floor(seconds%60)).padStart(2,'0');$('#observer-ai').hidden=!saved;const text=$('#observer-ai-text');if(document.activeElement!==text)text.value=transcript;$('#observer-ai-run').disabled=busy()||!saved||transcript.trim().length<5;$('#observer-ai-result').innerHTML=scoreHTML(score);onStatus({busy:busy()||draft,ready:ready()})}
 function clearPlayer(){root.querySelector('audio')?.pause();if(url)URL.revokeObjectURL(url);url='';$('#observer-record-player').innerHTML=''}
 function player(value){clearPlayer();url=URL.createObjectURL(value);const a=document.createElement('audio');a.controls=true;a.preload='metadata';a.src=url;a.setAttribute('aria-label','回听中文回答');a.onended=()=>{message(saved&&score?'回听完毕，AI 初评已保存。':'回听完毕，可以保存。')};$('#observer-record-player').append(a)}
 async function inspect(value){const data=await value.arrayBuffer(),v=new DataView(data);if(data.byteLength<46||v.getUint32(0)!==0x52494646||v.getUint16(22,true)!==1||v.getUint16(34,true)!==16||v.getUint32(24,true)!==16000)throw Error('录音格式无效，请重新录音。');const length=v.getUint32(40,true);if(length+44!==data.byteLength)throw Error('录音文件不完整，请重新录音。');const duration=length/32000;if(duration<min)throw Error(`录音不足${min}秒，请用中文完整说一句，再重新录制。`);if(duration>max+.5)throw Error(`录音超过${max}秒，请缩短后重试。`);let sum=0;for(let i=44;i<data.byteLength;i+=2)sum+=(v.getInt16(i,true)/32768)**2;if(Math.sqrt(sum/(length/2))<.002)throw Error('录音几乎没有声音，请检查麦克风后重新录制。');return duration}
 async function accept(value){const duration=await inspect(value);if(!alive())return;blob=value;seconds=duration;draft=true;player(blob);message('录音已就绪，可以回听，也可以直接保存。')}
 async function stop(){if(phase!=='recording')return;clearInterval(timer);phase='processing';refresh();try{const value=await recorder.stop();if(alive())await accept(value)}catch(e){message(e.message)}finally{if(alive()){phase='idle';refresh()}}}
 async function transcribe(){
  if(!alive()||!saved?.blob||phase!=='idle')return;
  phase='transcribing';message('录音已保存，正在转成文字…');aiMessage('正在离线识别，请稍等…');refresh();
  try{
   const token=await ownAccess();
   const v=await flowRequest('asr',{wav:await base64Blob(saved.blob)},token);
   if(!alive())return;
   const text=(v.text||'').trim();
   if(text){transcript=text;await onUpdate({transcript,score:null});aiMessage(v.asr_status==='local-sensevoice'?'识别完成，请核对文字，改掉识别错误。':'识别完成，请核对文字。')}
   else aiMessage('没有识别出文字，请回听并手动输入你说的话。')
  }catch(e){if(alive())aiMessage(e.status===401?'自动识别还没准备好，请回听并手动输入你说的话。':'自动识别暂不可用，请回听并手动输入你说的话。')}
  finally{if(alive()){phase='idle';refresh()}}
 }
 async function runScore(){
  if(!alive()||!saved||!transcript.trim()||phase!=='idle')return;
  phase='scoring';aiMessage('正在生成 AI 初评…');refresh();
  try{
   const v=await flowRequest('observer-score',{transcript:transcript.trim(),duration:saved.duration});
   if(!alive())return;
   score=v.score;saved={...saved,transcript:transcript.trim(),score};
   await onUpdate({transcript:transcript.trim(),score});
   aiMessage('AI 初评已生成。可以回听，也可以完成任务。');
  }catch(e){if(alive())aiMessage(e.message||'AI 初评暂不可用，请稍后再试。')}
  finally{if(alive()){phase='idle';refresh()}}
 }
 $('#observer-record-start').onclick=async()=>{onStart();const attempt=++micAttempt,currentRecorder=new TurnRecorder();recorder=currentRecorder;let permissionTimer;draft=false;blob=null;phase='requesting';clearPlayer();message('正在请求麦克风权限…');refresh();try{if(!navigator.mediaDevices?.getUserMedia)throw Error('当前页面无法使用麦克风。请用HTTPS或localhost打开，也可选择已有录音。');const request=currentRecorder.start();request.then(()=>{if(!alive()||attempt!==micAttempt)currentRecorder.dispose()},()=>{});await Promise.race([request,new Promise((_,reject)=>{permissionTimer=setTimeout(()=>reject(Error('麦克风授权等待超时，请检查权限或选择已有录音。')),15000)})]);clearTimeout(permissionTimer);if(!alive()||attempt!==micAttempt){currentRecorder.dispose();return}phase='recording';seconds=0;message('正在录音，请用中文说说你的想法。');timer=setInterval(()=>{if(!alive()){recorder.dispose();clearInterval(timer);return}seconds=(Date.now()-recorder.started)/1000;refresh();if(seconds>=max)stop()},250)}catch(e){clearTimeout(permissionTimer);currentRecorder.dispose();if(!alive()||attempt!==micAttempt)return;micAttempt++;phase='idle';if(saved)player(saved.blob);message(e.name==='NotAllowedError'?'麦克风未获允许，请检查浏览器权限，或选择已有录音。':e.message)}finally{refresh()}};
 $('#observer-record-stop').onclick=()=>{if(phase==='requesting'){micAttempt++;recorder.dispose();phase='idle';if(saved)player(saved.blob);message('已取消等待，可重新允许麦克风，或选择已有录音。');refresh()}else stop()};
  $('#observer-record-file').onchange=async e=>{const file=e.target.files[0];if(!file)return;if(file.size>15*1024*1024){message('请选择15MB以内的录音文件。');return}phase='processing';refresh();try{await accept(await importRecording(file))}catch(e){message(e.message||'音频无法读取，请重新选择。')}finally{if(alive()){phase='idle';refresh();$('#observer-record-file').value=''}}};
 $('#observer-record-cancel').onclick=()=>{draft=false;blob=null;if(saved){seconds=saved.duration;player(saved.blob);message(saved&&score?'已保留此前保存的录音和 AI 初评。':'已保留此前保存的录音。')}else{seconds=0;clearPlayer();message('请重新录制回答。')}refresh()};
 $('#observer-record-save').onclick=async()=>{if(!draft||!blob||phase!=='idle')return;phase='saving';refresh();try{const duration=await inspect(blob);if(!alive())return;const id='observer-'+learner+'-'+level.id+'-'+crypto.randomUUID(),record={audioId:id,duration,revision:level.recording.revision,savedAt:Date.now()};if(!preview)await audioStore('put',id,{blob,duration,learner,level:level.id,revision:record.revision});if(!alive())return;try{await onSave(record,{blob,duration})}catch(e){if(!preview)await audioStore('delete',id).catch(()=>{});throw e}saved={...record,blob};draft=false;transcript='';score=null;message(preview?'预览录音已确认；下面可以试看 AI 初评。':'录音已保存。下面核对文字，生成 AI 初评。');
 }catch(e){message(e.message||'保存失败，请检查浏览器存储后重试。')}finally{if(alive()){phase='idle';refresh()}}
 if(alive()&&saved&&!transcript)transcribe();};
 $('#observer-ai-text').oninput=e=>{transcript=e.target.value;if(score){score=null;saved&&(saved={...saved,transcript:transcript.trim(),score:null});Promise.resolve(onUpdate({transcript:transcript.trim(),score:null})).catch(()=>{})}refresh()};
 $('#observer-ai-run').onclick=runScore;
 refresh();
 (async()=>{try{if(observerAudioValid({recordings:{[level.id]:entry}},level)){const value=preview?entry:await audioStore('get',entry.audioId);if(!alive())return;if(value?.blob&&value.learner===learner&&value.level===level.id&&value.revision===level.recording.revision){seconds=await inspect(value.blob);saved={...entry,blob:value.blob};transcript=entry.transcript||'';score=entry.score||null;player(value.blob);message(score?'录音和 AI 初评已保存，可随时回听或重录。':'录音已保存，请核对文字并生成 AI 初评。');if(transcript)aiMessage('已载入上次核对过的文字。')}else{await onMissing();message('本机未找到完整录音，请重新录制后保存。')}}else message('请点击开始录音，用中文说说你的理由。')}catch{if(alive()){await onMissing();message('录音读取失败，请重新录制并保存。')}}finally{if(alive()){phase='idle';refresh()}}
 if(alive()&&saved&&!transcript)transcribe();})();
 function dispose(){disposed=true;micAttempt++;clearInterval(timer);recorder.dispose();root.querySelector('audio')?.pause();if(url)URL.revokeObjectURL(url)}
 return {get busy(){return busy()||draft},get ready(){return ready()},dispose};
}
