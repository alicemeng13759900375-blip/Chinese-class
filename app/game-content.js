// All assessed content refers to textbook print pages. NPC instructions are game adaptations.
export const GAME_VERSION=4;
export const characters={chen:{name:'陈新阳',img:'chen',color:'#4c9c9d'},park:{name:'朴智慧',img:'park',color:'#c58359'},tian:{name:'田梦',img:'tian',color:'#667c55'}};
export const levels=[
{id:0,title:'成长礼物配对',subtitle:'词语复习',npc:'chen',badge:'生活词语收藏家',symbol:'✦',intro:'这些词语是成长的礼物。先选左边的词，再把合适的搭配送给它。',tasks:[
{id:'m0',left:'培养',right:'生活能力',hint:'想想妈妈希望你能独立做什么。',explain:'“培养生活能力”是本课的重点搭配。',source:'教材第131、133页'},
{id:'m1',left:'生活',right:'常识',hint:'“常识”是日常生活中需要知道的知识。',explain:'陈新阳的妈妈教她日常生活中的常识。',source:'教材第131、133页'},
{id:'m2',left:'与人',right:'交往',hint:'这个词表示与别人接触、交流。',explain:'教材用“与人交往”谈朴智慧学到的规矩。',source:'教材第131、133页'},
{id:'m3',left:'勤奋',right:'刻苦',hint:'这两个词都可以形容努力学习。',explain:'田梦的爸爸教育她学习要勤奋、刻苦。',source:'教材第131、133—134页'}]},
{id:1,title:'帮人物说完整',subtitle:'句式复习',npc:'tian',badge:'完整表达修复师',symbol:'❖',intro:'对话里的词块散开了。按课文的顺序点词块，让一句话重新连起来。',tasks:[
{id:'s0',type:'order',npc:'tian',prompt:'按课文顺序，还原田梦介绍爸爸的句子。',pieces:['他不但','辅导我学习，','还教育我','要勤奋、刻苦。'],bank:[2,0,3,1],hint:'先说辅导学习，再用“还”补充教育内容。',explain:'“不但……，还……”在这里连接爸爸做的两件事。',source:'教材第134页'},
{id:'s1',type:'choice',npc:'tian',prompt:'无论是出国旅游还是留学，______饿不着自己。',options:['才','都','因为'],answer:1,hint:'“无论……还是……”后面常用哪个词总括结果？',explain:'应选“都”。“无论是……还是……，都……”表示条件变化时结果仍然成立。',source:'教材第133页'},
{id:'s2',type:'order',npc:'tian',prompt:'按课文顺序，帮朴智慧把影响说完整。',pieces:['妈妈教我的这些规矩，','让我','与别人交往','变得更顺利了。'],bank:[3,1,0,2],hint:'先说妈妈教的规矩，再说它带来的影响。',explain:'“让……变得……”可以说明某种教育带来的变化。',source:'教材第133页'}]},
{id:2,title:'课文记忆侦探',subtitle:'课文回顾',npc:'park',badge:'课文线索侦探',symbol:'⌕',intro:'三份成长档案需要核对。读线索，找到人物，再检查证词与因果关系。',tasks:[
{id:'d0',npc:'park',type:'person',prompt:'线索01：妈妈教她生活常识，还让她跟着干活儿，注意培养生活能力。',options:['陈新阳','朴智慧','田梦'],answer:0,hint:'她的生活本领很强，出国旅游或留学也饿不着自己。',explain:'这是陈新阳的经历，重点是生活方面的教育。',source:'教材第133—134页'},
{id:'d1',npc:'chen',type:'person',prompt:'线索02：妈妈告诉她，跟不同身份的人交往，要注意用不同的说话方式。',options:['陈新阳','朴智慧','田梦'],answer:1,hint:'她和同学聊天比较随便，跟老师说话特别有礼貌。',explain:'这是朴智慧学到的规矩，重点是与人交往。',source:'教材第133页'},
{id:'d2',npc:'tian',type:'choice',prompt:'核验证词：田梦的爸爸对学习要求严格，还教育她勤奋、刻苦。',options:['与课文一致','与课文不一致'],answer:0,hint:'回忆爸爸有没有辅导她学习，是否强调不能怕累。',explain:'证词与课文一致。注意，这是田梦家庭的具体经历。',source:'教材第133—134页'},
{id:'d3',npc:'park',type:'order',prompt:'整理陈新阳的档案：按“教育内容 → 培养的能力 → 带来的好处”排列。',pieces:['妈妈教生活常识、让她干活儿','培养了她的生活能力','出国旅游或留学也饿不着自己'],bank:[2,0,1],hint:'先找妈妈教了什么，再找能力，最后看好处。',explain:'这条因果线索来自陈新阳的叙述，并与“教会了什么—有什么好处”的表达准备衔接。',source:'教材第133—134、136页'}]}
];
export const taskIds=levels.flatMap(l=>l.tasks.map(t=>t.id));
export function freshGame(){return {version:GAME_VERSION,started:false,solved:{},attempts:{},badges:[false,false,false],level:0,selection:[],feedback:null}}
export function levelPassed(s,i){return levels[i].tasks.every(t=>s.solved[t.id]===true)}
export function gamePassed(s){return !!s&&s.version===GAME_VERSION&&taskIds.every(id=>s.solved[id]===true)&&s.badges?.length===3&&s.badges.every(v=>v===true)}
