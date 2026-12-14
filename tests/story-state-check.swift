import Foundation
import JavaScriptCore
let root=URL(fileURLWithPath:CommandLine.arguments[1]),c=JSContext()!;var failed=false
c.exceptionHandler={_,v in failed=true;print("FAIL",v?.toString() ?? "unknown")}
c.evaluateScript("const localStorage={data:{},getItem(k){return this.data[k]||null},setItem(k,v){this.data[k]=v}};")
for file in ["app/story-data.js","app/story-state.js"]{let code=try String(contentsOf:root.appendingPathComponent(file),encoding:.utf8).components(separatedBy:"\n").filter{!$0.hasPrefix("import ")}.joined(separator:"\n").replacingOccurrences(of:"export ",with:"");c.evaluateScript(code)}
c.evaluateScript("""
function assert(v,m){if(!v)throw Error(m)}
for(const path of [['mother-1','mother-2','daughter-1','daughter-2'],['daughter-4','mother-3','daughter-3','mother-4']]){
 let s=freshStory('test-'+path.join('-'),['b','a']);assert(!chooseNode(s,path[0]),'Video prerequisite');s.watched=true;s.narrationAfterSeen=true;assert(availableNodes(s).length===8,'All questions are reasonable choices');
 for(const id of path){assert(chooseNode(s,id),'Question accessible');rememberLine(s);saveStory(s);s=readStory(s.group,['a','b']);assert(!s.clues.includes(id),'No early clue');assert(advanceLine(s)===null,'Question alone gives no clue');assert(advanceLine(s)===id,'Answer completed gives clue');saveStory(s)}
 assert(storyComplete(s),'Any two questions per person complete inquiry');assert(s.clues.length===4,'Four optional clues remain hidden');
 chooseNode(s,path[0]);while(s.node!=='hub')advanceLine(s);assert(s.clues.length===4,'Replay never duplicates clues');assert(!storyComplete(readStory(s.group,['c','d'])),'Group independence');
}
let one=freshStory('one',['a']);one.watched=true;one.narrationAfterSeen=true;one.clues=['mother-1','mother-2','mother-3','mother-4'];assert(!storyComplete(one),'One character alone is insufficient');
let old=freshStory('legacy',['a','b']);localStorage.setItem('family-story-v1',JSON.stringify({[storyKey('legacy',['a','b'])]:{version:1,watched:true,clues:['safety'],history:['safety-1']}}));let migrated=readStory('legacy',['a','b']);assert(!migrated.watched&&migrated.clues.length===0&&migrated.previousChapter.version===1,'Old chapter does not pass new video/inquiry');assert(localStorage.getItem('family-story-v1').includes('safety-1'),'Archive retained');
""")
if failed{exit(1)};print("PASS: any two per person, all eight questions, earned-only clues, refresh, replay and safe legacy archive")
