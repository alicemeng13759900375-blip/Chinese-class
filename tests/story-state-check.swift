import Foundation
import JavaScriptCore
let root=URL(fileURLWithPath:CommandLine.arguments[1]);let c=JSContext()!
var failed=false;c.exceptionHandler={_,value in failed=true;print("FAIL",value?.toString() ?? "unknown")}
c.evaluateScript("const localStorage={data:{},getItem(k){return this.data[k]||null},setItem(k,v){this.data[k]=v}};")
for file in ["app/story-data.js","app/story-state.js"]{
 let code=try String(contentsOf:root.appendingPathComponent(file),encoding:.utf8).components(separatedBy:"\n").filter{!$0.hasPrefix("import ")}.joined(separator:"\n").replacingOccurrences(of:"export ",with:"")
 c.evaluateScript(code)
}
c.evaluateScript("""
function assert(value,message){if(!value)throw Error(message)}
for(const path of [['safety','independence'],['independence','safety']]){
 let s=freshStory('test-'+path.join('-'),['b','a']);
 assert(!chooseNode(s,'safety'),'Video/narration prerequisites');s.watched=true;s.narrationAfterSeen=true;
 assert(availableNodes(s).length===2,'Initially only A/B');assert(!chooseNode(s,'preparation'),'C locked before core');assert(!chooseNode(s,'conversation'),'D locked before core');
 for(const id of path){
  assert(chooseNode(s,id),'Core branch accessible');rememberLine(s);saveStory(s);s=readStory(s.group,['a','b']);
  assert(s.node===id&&s.line===0,'Restore question');assert(!s.clues.includes(id),'No early answer leak');
  assert(advanceLine(s)===null,'Question not sufficient');assert(advanceLine(s)===id,'Answer unlocks clue');saveStory(s);
 }
 assert(storyComplete(s),'A/B alone unlock mediation');assert(s.clues.length===2,'Optional clues remain absent');assert(availableNodes(s).length===2,'C/D optional available');
 for(const id of ['conversation','preparation']){chooseNode(s,id);while(s.node!=='hub')advanceLine(s)}
 assert(s.clues.length===4&&storyComplete(s),'Optional investigation preserved');
 chooseNode(s,path[0]);while(s.node!=='hub')advanceLine(s);assert(s.clues.length===4,'Revisit without duplicates');
 assert(!storyComplete(readStory(s.group,['c','d'])),'Pair independence');
}
// Old narrative details must not be mislabeled as new discoveries; old data stays intact.
let old=freshStory('legacy',['a','b']);localStorage.setItem('family-story-v1',JSON.stringify({[storyKey('legacy',['a','b'])]:{version:1,watched:true,clues:['safety'],history:['safety-1']}}));
let migrated=readStory('legacy',['a','b']);assert(migrated.watched&&migrated.clues.length===0&&migrated.previousChapter.version===1,'Safe legacy migration');
assert(localStorage.getItem('family-story-v1').includes('safety-1'),'Old evidence archived');
""")
if failed{exit(1)};print("PASS: A/B in either order, C/D optional, narration gate, earned-only clues, refresh, revisit, independent pairs and legacy migration")
