import Foundation
import JavaScriptCore
let root=URL(fileURLWithPath:CommandLine.arguments[1]),c=JSContext()!
var failed=false;c.exceptionHandler={_,v in failed=true;print("FAIL",v?.toString() ?? "unknown")}
for name in ["observer-data.js","observer-state.js"]{
 let code=try String(contentsOf:root.appendingPathComponent("app/"+name),encoding:.utf8).components(separatedBy:"\n").filter{!$0.hasPrefix("import ")}.joined(separator:"\n").replacingOccurrences(of:"export ",with:"")
 c.evaluateScript(code)
}
c.evaluateScript("""
const config=observerConfig;function assert(v,m){if(!v)throw Error(m)}
let a=freshObserver(),b=freshObserver();
assert(!observerCanEnter(a,1),'Cannot skip first level');
assert(!observerMatch(a,0,'early-chopsticks','talk-at-table').ok,'Wrong rule allows retry');
assert(!a.solved['early-chopsticks'],'Wrong attempt earns nothing');
assert(observerMatch(a,0,'early-chopsticks','wait-for-elders').ok,'First correct match');
assert(!observerLevelPassed(a,0),'One match is not enough');
assert(!observerMatch(a,0,'phone','wait-for-elders').ok&&a.solved['early-chopsticks'],'Retry keeps previous success');
a=JSON.parse(JSON.stringify(a));assert(a.solved['early-chopsticks']&&!a.solved.phone,'Saved JSON restores earned-only progress');
assert(observerMatch(a,0,'phone','talk-at-table').matched,'Both matches complete observation');
assert(!observerLevelPassed(a,0)&&!observerCanEnter(a,1),'Matching alone cannot skip required recording');
const proof=()=>({audioId:'observer-test-recording',revision:config.levels[0].recording.revision,duration:8,savedAt:Date.now()});
a.recordings={dining:{...proof(),duration:0}};assert(!observerLevelPassed(a,0),'Zero duration does not pass');
a.recordings.dining={...proof(),revision:'old-script'};assert(!observerLevelPassed(a,0),'Obsolete recording cannot pass');
a.recordings.dining=proof();assert(observerLevelPassed(a,0),'Saved recording completes the level');
a=JSON.parse(JSON.stringify(a));assert(observerLevelPassed(a,0),'Saved recording metadata survives reload');
assert(observerCanEnter(a,1),'Next-level button may now open upcoming preview');
assert(!observerAllPassed(a),'One sample never grants four-level completion');
assert(!observerCanEnter(a,2),'Unavailable second level cannot be bypassed');
assert(!b.solved['early-chopsticks']&&!observerLevelPassed(b,0),'Independent learner state');
const legacy={version:1,level:0,solved:{rice:true,phone:true},attempts:{},started:{dining:true}};
assert(!observerLevelPassed(legacy,0)&&legacy.solved.phone,'Old rice completion never completes new etiquette target; phone progress retained');
assert(observerMatch(legacy,0,'early-chopsticks','wait-for-elders').matched,'New etiquette answer completes retained phone matching');
assert(!observerLevelPassed(legacy,0),'Legacy matched progress still requires new recording');
assert(!observerRecordingValid({recordings:{dining:{...proof(),audioId:''}}},config.levels[0]),'Empty recording identity rejected');
for(const level of config.levels.filter(l=>l.available)){
 assert(level.rules.length===2&&level.hotspots.length===2,'Exactly two rules and targets');
 assert(new Set(level.hotspots.map(h=>h.rule)).size===2,'One target per rule');
 for(const h of level.hotspots){const r=h.region;assert(r.x>=0&&r.y>=0&&r.width>0&&r.height>0&&r.x+r.width<=100&&r.y+r.height<=100,'Percent hotspot inside image');assert(level.rules.some(rule=>rule.id===h.rule),'Valid mapping')}
}
assert(config.levels.filter(l=>l.available).length===1,'Only approved sample is implemented');
assert(config.categories.length===6,'Six teaching categories available for expansion');
""")
if failed{exit(1)}
print("PASS: wrong retry, earned-only persistence, independent learners, sequential gates, sample does not unlock four-level completion, valid hotspot geometry and mappings")
