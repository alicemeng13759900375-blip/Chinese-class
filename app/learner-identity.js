// Shared local identity matching; never borrows another student's progress.
export function normalizeIdentityText(value){return String(value||'').normalize('NFKC').trim().replace(/\s*[,，;；/]\s*/g,' ').replace(/\s+/g,' ')}
export function parseLearnerIdentity(value){
 const text=normalizeIdentityText(value),parts=text.split(' '),studentNumber=(parts.pop()||'').toUpperCase(),name=parts.join(' ');
 if(!name||!/[\p{L}\p{N}]/u.test(name)||!/^(?=.*\d)[A-Z0-9_-]{1,30}$/.test(studentNumber))throw Error('请输入姓名和学号，例如：李明 20260001。');
 const label=name+' '+studentNumber;
 if(label.length>24)throw Error('姓名和学号合计请不超过24个字。');
 return {name,studentNumber,label};
}
export function resolveLearnerIdentity(value,profiles){
 const text=normalizeIdentityText(value);if(!text)throw Error('请填写姓名和学号。');
 const all=Object.values(profiles),legacy=all.find(p=>normalizeIdentityText(p.label)===text);
 if(legacy)return {existingId:legacy.id}; // Keeps existing classroom/test profiles recoverable.
 const identity=parseLearnerIdentity(text);
 const existing=all.find(p=>{if(p.studentNumber)return p.studentNumber.toUpperCase()===identity.studentNumber;try{return parseLearnerIdentity(p.label).studentNumber===identity.studentNumber}catch{return false}});
 if(existing){let name=existing.name;try{name??=parseLearnerIdentity(existing.label).name}catch{}
  if(normalizeIdentityText(name).toLocaleLowerCase()!==identity.name.toLocaleLowerCase())throw Error('该学号已有学习记录，请检查姓名和学号。');
  return {...identity,existingId:existing.id};
 }
 return identity;
}

export function learnerEntryFields(profile){
 if(!profile)return {name:'',studentNumber:''};
 if(profile.name&&profile.studentNumber)return {name:profile.name,studentNumber:profile.studentNumber};
 try{return parseLearnerIdentity(profile.label)}catch{return {name:profile.label||'',studentNumber:''}};
}
