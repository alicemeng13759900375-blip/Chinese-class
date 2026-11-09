const KEY='family-teaching-v1';
export function read(){try{return JSON.parse(localStorage.getItem(KEY))||{code:'FAMILY12',stage:0,submissions:[],groups:{}}}catch{return {code:'FAMILY12',stage:0,submissions:[],groups:{}}}}
export function write(value){localStorage.setItem(KEY,JSON.stringify(value));}
function db(){return new Promise((resolve,reject)=>{const r=indexedDB.open('family-audio-v1',1);r.onupgradeneeded=()=>r.result.createObjectStore('audio');r.onsuccess=()=>resolve(r.result);r.onerror=()=>reject(r.error)})}
export async function audioStore(method,id,blob){const d=await db();return new Promise((resolve,reject)=>{const t=d.transaction('audio',method==='get'?'readonly':'readwrite');const s=t.objectStore('audio');const r=method==='put'?s.put(blob,id):method==='delete'?s.delete(id):s.get(id);t.oncomplete=()=>{resolve(r.result);d.close()};t.onerror=()=>{reject(t.error);d.close()}})}
