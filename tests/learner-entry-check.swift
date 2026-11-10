import Foundation
import JavaScriptCore
let root=URL(fileURLWithPath:CommandLine.arguments[1]),c=JSContext()!;var failed=false
c.exceptionHandler={_,v in failed=true;print("FAIL",v?.toString() ?? "unknown")}
c.evaluateScript("""
function assert(v,m){if(!v)throw Error(m)}
function mustFail(fn,m){let threw=false;try{fn()}catch{threw=true}assert(threw,m)}
function memory(){const values={};return {getItem:k=>values[k]??null,setItem:(k,v)=>values[k]=String(v)}}
const localStorage=memory(),sessionStorage=memory();let nextId=0;
const crypto={randomUUID:()=>String(++nextId)},queueLearnerSync=()=>{},freshGame=()=>({started:false,solved:{},badges:[]}),gamePassed=p=>!!p?.passed;
""")
for f in ["app/learner-identity.js","app/learning-progress.js"]{
 let code=try String(contentsOf:root.appendingPathComponent(f),encoding:.utf8).components(separatedBy:"\n").filter{!$0.hasPrefix("import ")}.joined(separator:"\n").replacingOccurrences(of:"export ",with:"")
 c.evaluateScript(code)
}
c.evaluateScript("""
assert(learnerEntryFields(null).name===''&&learnerEntryFields(null).studentNumber==='','Empty separate fields');
assert(learnerEntryFields({label:'李明 20260001'}).name==='李明'&&learnerEntryFields({label:'李明 20260001'}).studentNumber==='20260001','Combined legacy values split into fields');
assert(learnerEntryFields({label:'旧学习者测试'}).studentNumber==='','Legacy name never invents a student number');
mustFail(()=>enterLearner(''),'Blank entry rejected');mustFail(()=>enterLearner('张三'),'Both name and student number required');
const first=enterLearner('张三 20260001');assert(first.created,'New entry created');assert(current().name==='张三'&&current().studentNumber==='20260001','Identity saved');
update(first.id,p=>{p.review.solved.m0=true;p.observer={solved:{phone:true}}});
const second=enterLearner('张三 20260002');assert(second.created&&second.id!==first.id,'Same name with different student number remains independent');assert(!current().review.solved.m0,'No borrowed review');
const resumed=enterLearner('  张三，２０２６０００１ ');assert(!resumed.created&&resumed.id===first.id,'Whitespace, comma, fullwidth number resume original');assert(current().review.solved.m0&&current().observer.solved.phone,'Original review and observer progress preserved');assert(Object.keys(learners()).length===2,'Repeated entry never creates duplicate');
mustFail(()=>enterLearner('李四 20260001'),'Different name cannot silently borrow same student number');assert(activeId()===first.id,'Rejected entry does not change active learner');
const third=enterLearner('Anna Maria A260003');assert(current().name==='Anna Maria','Multiword names accepted');
assert(enterLearner('Anna Maria a260003').id===third.id,'Student number case normalized');
const legacy=addLearner('旧学习者测试');update(legacy,p=>p.review.solved.d0=true);assert(enterLearner('旧学习者测试').id===legacy&&current().review.solved.d0,'Legacy classroom records preserved');
""")
if failed{exit(1)}
print("PASS: name/number identity parsing, new/resumed records, independent student numbers, conflict protection, legacy preservation")
