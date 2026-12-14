// 浏览器自带语音识别（Web Speech API）。
// 识别在学生浏览器内完成，不经过后端离线模型；浏览器不支持时由调用方回退到文字输入。
const SR = window.SpeechRecognition || window.webkitSpeechRecognition;

export function speechSupported(){ return !!SR }

/**
 * 给一个按钮绑定语音转文字：点击开始，再次点击结束；识别结果实时填入目标文本框。
 * 最终结果逐段累加，临时（interim）结果只做实时预览、结束后不落盘，避免重复堆叠。
 * @param {HTMLButtonElement} button 语音按钮
 * @param {HTMLTextAreaElement} textarea 回填的文本框
 * @param {(text:string)=>void} [status] 状态提示回调
 */
export function attachSpeechButton(button, textarea, status){
  if(!button || !textarea) return;
  const setStatus = typeof status === 'function' ? status : ()=>{};
  if(!SR){ button.disabled = true; button.title = '当前浏览器不支持语音识别，请直接输入文字'; return; }
  let recog = null, active = false, base = '', finalText = '';
  const finish = ()=>{ active = false; button.textContent = '🎙 语音输入' };
  const compose = interim => [base, finalText, interim].map(s=>String(s||'').trim()).filter(Boolean).join('，');
  button.addEventListener('click', ()=>{
    if(active){ try{ recog && recog.stop() }catch{}; finish(); return; }
    try{
      recog = new SR();
      recog.lang = 'zh-CN';
      recog.continuous = true;
      recog.interimResults = true;
      base = textarea.value.replace(/\s+$/,'');
      finalText = '';
      recog.onresult = e=>{
        let interim = '';
        for(let i = e.resultIndex; i < e.results.length; i++){
          const alt = e.results[i][0];
          if(e.results[i].isFinal) finalText += alt.transcript;
          else interim += alt.transcript;
        }
        textarea.value = compose(interim);
        textarea.dispatchEvent(new Event('input',{bubbles:true}));
      };
      recog.onerror = ()=> setStatus('语音识别没听清，请重试或直接输入文字。');
      recog.onend = ()=>{
        // 结束时清掉临时预览段，只保留原文与已确认的最终结果。
        textarea.value = compose('');
        textarea.dispatchEvent(new Event('input',{bubbles:true}));
        finish();
      };
      recog.start();
      active = true;
      button.textContent = '■ 结束识别';
      setStatus('正在听你说话…说完再点一次结束。');
    }catch(e){ finish(); setStatus('麦克风未能开启，可直接输入文字。'); }
  });
}
