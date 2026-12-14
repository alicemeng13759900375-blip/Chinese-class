import {negotiationRounds,outcomeOptions} from './negotiation-data.js';
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const figure=(side,label)=>`<span class="neg-figure ${side}" aria-hidden="true"><i class="neg-figure-head"></i><i class="neg-figure-body"></i><i class="neg-figure-arm"></i></span><span class="neg-sr-only">${label}</span>`;
/* 进入调解室之前的情景描述：一位妈妈、一位女儿、两位家庭调解员。CSS 动画小人会呼吸、摆臂、逐个说话。 */
export function introHTML(quick=false){
 return `<section class="neg-intro-view" id="neg-intro">
 <div class="neg-intro-head"><span class="eyebrow">情景说明 · 进入调解室之前</span><h2>你们现在的身份：家庭调解员</h2></div>
 <div class="neg-intro-stage">
  <div class="neg-intro-person mom">${'<img src="/app/assets/vn-mother.webp" alt="妈妈的角色立绘">'}<span class="neg-intro-name">妈妈</span><span class="neg-intro-bubble b1">她一个人去外地，我怎么放心？</span></div>
  <div class="neg-intro-middle">
   <div class="neg-mediator a">${figure('left','调解员甲')}<b>调解员 A</b><span class="neg-mediator-bubble">我来听妈妈说</span></div>
   <div class="neg-mediator b">${figure('right','调解员乙')}<b>调解员 B</b><span class="neg-mediator-bubble">我来听女儿说</span></div>
  </div>
  <div class="neg-intro-person girl">${'<img src="/app/assets/vn-daughter.webp" alt="小雨的角色立绘">'}<span class="neg-intro-name">小雨（女儿）</span><span class="neg-intro-bubble b2">我已经不是小孩子了！</span></div>
 </div>
 <div class="neg-intro-note">
  ${quick?'<p><strong>讨论问题：</strong>小雨应该一个人去旅行吗？</p>':''}
  <p><strong>发生了什么：</strong>小雨想一个人去外地旅行，妈妈担心她的安全，两人吵了起来，谁也不肯让。于是妈妈和女儿各自请了一位家庭调解员——就是你们两位。</p>
  <p><strong>你们要做的事：</strong>代表被委托的一方，把她的担心和理由说清楚，也认真听懂对面那一位。${quick?'协商之后，一起判断你们有没有达成一致，再填写小组结果卡。':'三轮协商后，一起判断你们有没有达成一致，再填写小组结果卡。'}</p>
  <ul class="neg-intro-rules"><li>你不是来赢的，是来帮这个家找一个双方都能接受的办法。</li><li>代表立场不等于你个人赞同她。</li><li>先说对方最在意的事，再说自己的建议。</li></ul>
 </div>
 <div class="actions"><button id="neg-intro-start" class="primary">我了解自己的角色，${quick?'开始协商':'开始第一轮协商'}</button><button id="neg-intro-later">先不看，直接开始协商</button></div>
</section>`;
}
/* 三轮协商之后的独立判断页：选择结果，并用三个小动画表现它。 */
export function outcomeHTML(pick,quick=false){
 const anim=mode=>`<div class="neg-anim neg-anim-${mode}" aria-hidden="true">${figure('left','一方')}<b class="neg-anim-prop"></b>${figure('right','另一方')}</div>`;
 const options=Object.entries(outcomeOptions).map(([k,v])=>`<button type="button" class="neg-outcome-choice ${pick===k?'chosen':''}" data-outcome-pick="${k}" aria-pressed="${pick===k}"><span class="neg-outcome-anim">${anim(k)}</span><strong>${v.name}</strong><small>${k==='agreement'?'双方意见合并，有一个共同方案':k==='partial'?'一部分说拢了，还有分歧':'分歧仍在，各自坚持'}</small></button>`).join('');
 const caption=pick==='agreement'?'两位调解员把方案合到了一起。':pick==='partial'?'有一半的路走通了，剩下的还需要时间。':pick==='disagreement'?'这次没有合上，但把分歧说清楚也是成果。':'';
 return `<section class="neg-outcome-view">
 <div class="neg-outcome-head"><span class="eyebrow">${quick?'协商结束':'三轮协商结束'} · 小组共同判断</span><h2>你们是否达成一致？</h2><p>先一起决定这一个问题，再进入结果卡填写。结果卡仍可用录音输入。没有达成一致也是有效结果，不影响评分。</p></div>
 ${pick?`<div class="neg-outcome-stage" data-mode="${pick}">${anim(pick)}<p><strong>${outcomeOptions[pick].name}</strong> · ${esc(caption)}</p></div>`:'<div class="neg-outcome-stage empty"><p>选择你们的协商结果吧！</p></div>'}
 <div class="neg-outcome-choices">${options}</div>
 <div class="actions">${pick?'<button id="neg-outcome-next" class="primary">带着这个结果进入结果卡</button><button id="neg-outcome-reset">重新选择</button>':'<button id="neg-outcome-next" class="primary" disabled>请先选择你们的结果</button>'}</div>
</section>`;
}
/* 最后的小组总结卡：独立界面，前面的信息默认折叠，用一个大按钮一次展开。 */
export function summaryHTML(team,card,quick=false){
 const name=card?.data?.outcome?outcomeOptions[card.data.outcome]?.name:'—';
 const rounds=quick?negotiationRounds.slice(0,1):negotiationRounds;
 const archives=rounds.map((r,i)=>`<details class="neg-summary-sec neg-summary-round"><summary><span class="neg-summary-round-no">${i+1}</span><strong>第${i+1}轮 · ${esc(r.title)}</strong><small id="neg-summary-count-${i+1}"></small></summary><p class="small">${esc(r.task)}</p><div id="neg-summary-msg-${i+1}" class="neg-summary-messages"></div></details>`).join('');
 return `<section class="neg-summary-view">
 <div class="neg-summary-hero">
  <span class="eyebrow">小组总结卡 · 本轮课堂成果</span>
  <h2>${esc(team?.code||'本组')} 的调解结果</h2>
  <p class="neg-summary-outcome">${esc(name)}</p>
  <p class="small">${esc(team?.a_label||'A')}（妈妈方）　·　${esc(team?.b_label||'B')}（女儿方）</p>
  <button id="neg-expand-all" class="neg-expand-btn" aria-expanded="false" aria-controls="neg-summary-body">展开全部回顾 <span aria-hidden="true">↓</span></button>
  <p class="neg-summary-hint">协商过程、双方原话和结果理由都收在下面，需要时可以一次展开。</p>
 </div>
 <div id="neg-summary-body" class="neg-summary-body" data-open="false">
  <details class="neg-summary-sec"><summary><strong>协商结果与理由</strong></summary><div id="neg-summary-card"></div></details>
  ${archives}
  <p class="small">回看只读，不会改动已提交的小组结果。</p>
  <div class="actions"><button id="neg-summary-continue" class="primary">继续下一步</button><button id="neg-summary-home">返回学习首页</button></div>
 </div>
</section>`;
}
