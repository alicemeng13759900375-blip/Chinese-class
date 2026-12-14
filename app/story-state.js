import {chapter} from './story-data.js';
const KEY='family-story-v2';
export function freshStory(group='',members=[]){return {chapter:chapter.id,version:chapter.version,group,members:[...members].sort(),watched:false,narrationBeforeSeen:false,narrationAfterSeen:false,phase:'before',node:'hub',line:0,visited:[],clues:[],history:[],updated:Date.now()}}
export const storyKey=(group,members)=>JSON.stringify([chapter.id,group,[...members].sort()]);
export function storyRecords(){try{return JSON.parse(localStorage.getItem(KEY))||{}}catch{return {}}}
export function readStory(group,members){const s=storyRecords()[storyKey(group,members)];if(s?.version===chapter.version)return s;
 const next=freshStory(group,members);try{const old=JSON.parse(localStorage.getItem('family-story-v1')||'{}')[storyKey(group,members)];if(old){next.watched=false;next.previousChapter={version:old.version,clues:old.clues,history:old.history}}}catch{}return next}
export function saveStory(s){const all=storyRecords();all[storyKey(s.group,s.members)]={...s,updated:Date.now()};localStorage.setItem(KEY,JSON.stringify(all))}
export const collected=s=>Object.keys(chapter.clues).filter(id=>s.clues.includes(id));
export const storyComplete=s=>s.watched&&s.narrationAfterSeen&&['mother','daughter'].every(role=>collected(s).filter(id=>chapter.clues[id].role===role).length>=2);
export const availableNodes=s=>Object.entries(chapter.nodes).filter(([id,n])=>!s.visited.includes(id)&&(n.requires||[]).every(c=>s.clues.includes(c)));
export function chooseNode(s,id){const n=chapter.nodes[id];if(!s.watched||!s.narrationAfterSeen||!n||(n.requires||[]).some(c=>!s.clues.includes(c)))return false;s.node=id;s.line=0;s.phase='investigation';return true}
export function rememberLine(s){const line=chapter.nodes[s.node]?.lines[s.line];if(line&&!s.history.includes(line.id))s.history.push(line.id)}
export function advanceLine(s){const n=chapter.nodes[s.node];if(!n)return null;rememberLine(s);if(s.line<n.lines.length-1){s.line++;return null}if(!s.visited.includes(s.node))s.visited.push(s.node);const reward=s.clues.includes(n.clue)?null:n.clue;if(reward)s.clues.push(n.clue);s.node='hub';s.line=0;s.phase='investigation';return reward}
