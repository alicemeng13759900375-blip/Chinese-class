// All assessed content refers to textbook print pages. NPC instructions are game adaptations.
export const GAME_VERSION=4;
export const characters={chen:{name:'陈新阳',img:'chen',color:'#4c9c9d'},park:{name:'朴智慧',img:'park',color:'#c58359'},tian:{name:'田梦',img:'tian',color:'#667c55'}};
export const levels=[
{id:0,title:'成长礼物配对',subtitle:'词语复习',npc:'chen',badge:'生活词语收藏家',symbol:'✦',intro:'这些词语是成长的礼物。先选左边的词，再把合适的搭配送给它。',tasks:[
{id:'m0',left:'培养',right:'生活能力',hint:'想想妈妈希望你能独立做什么。',explain:'“培养生活能力”是本课的重点搭配。',source:'教材第131、133页'},
{id:'m1',left:'生活',right:'常识',hint:'常识是每天生活里要知道的事。',explain:'陈新阳的妈妈教她日常生活中的常识。',source:'教材第131、133页'},
{id:'m2',left:'与人',right:'交往',hint:'这个词表示与别人接触、交流。',explain:'教材用“与人交往”谈朴智慧学到的规矩。',source:'教材第131、133页'},
{id:'m3',left:'勤奋',right:'刻苦',hint:'这两个词都可以形容努力学习。',explain:'田梦的爸爸教育她学习要勤奋、刻苦。',source:'教材第131、133—134页'}]},
{id:1,title:'帮人物说完整',subtitle:'句式复习',npc:'tian',badge:'完整表达修复师',symbol:'❖',intro:'句子乱了。按课文顺序点词，把句子排好。',tasks:[
{id:'s0',type:'order',npc:'tian',prompt:'按课文顺序，排好田梦说爸爸的句子。',pieces:['他不但','辅导我学习，','还教育我','要勤奋、刻苦。'],bank:[2,0,3,1],hint:'先说辅导学习，再用“还”补充教育内容。',explain:'“不但……，还……”在这里连接爸爸做的两件事。',source:'教材第134页'},
{id:'s1',type:'choice',npc:'tian',prompt:'无论是出国旅游还是留学，______饿不着自己。',options:['才','都','因为'],answer:1,hint:'“无论……还是……”，后面用哪个词？',explain:'应选“都”。“无论是……还是……，都……”表示条件变化时结果仍然成立。',source:'教材第133页'},
{id:'s2',type:'order',npc:'tian',prompt:'按课文顺序，说出规矩带来的变化。',pieces:['妈妈教我的这些规矩，','让我','与别人交往','变得更顺利了。'],bank:[3,1,0,2],hint:'先说妈妈教的规矩，再说它带来的影响。',explain:'“让……变得……”可以说明某种教育带来的变化。',source:'教材第133页'}]},
{id:2,title:'课文记忆侦探',subtitle:'课文回顾',npc:'park',badge:'课文线索侦探',symbol:'⌕',intro:'三份成长档案需要核对。',tasks:[
{id:'d0',npc:'park',type:'person',prompt:'线索01：妈妈教她生活常识，让她学着做事，培养生活能力。',options:['陈新阳','朴智慧','田梦'],answer:0,hint:'她生活能力强，出国也饿不着。',explain:'这是陈新阳的经历，重点是生活方面的教育。',source:'教材第133—134页'},
{id:'d1',npc:'chen',type:'person',prompt:'线索02：妈妈告诉她，跟不同的人说话要用不同的方式。',options:['陈新阳','朴智慧','田梦'],answer:1,hint:'她和同学聊天比较随便，跟老师说话特别有礼貌。',explain:'这是朴智慧学到的规矩，重点是与人交往。',source:'教材第133页'},
{id:'d2',npc:'tian',type:'choice',prompt:'田梦的爸爸怎样教她学习？',options:['要求严格，让她勤奋、刻苦','很少管她的学习','只看成绩，不要求努力'],answer:0,hint:'想一想：爸爸辅导她学习吗？他说不能怕累吗？',explain:'田梦的爸爸对学习要求严格，教育她勤奋、刻苦；这是田梦家庭的具体经历。',source:'教材第133—134页'}]}
];
export const taskIds=levels.flatMap(l=>l.tasks.map(t=>t.id));
export function freshGame(){return {version:GAME_VERSION,started:false,solved:{},attempts:{},badges:[false,false,false],level:0,selection:[],feedback:null,cursor:null,reviewing:false}}
export function levelPassed(s,i){return levels[i].tasks.every(t=>s.solved[t.id]===true)}
export function gamePassed(s){return !!s&&s.version===GAME_VERSION&&taskIds.every(id=>s.solved[id]===true)&&s.badges?.length===3&&s.badges.every(v=>v===true)}
