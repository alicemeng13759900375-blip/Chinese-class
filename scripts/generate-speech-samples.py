"""Local audition worker. No cloud inference, cloning, production replacement or playback edits.
Usage: tts-env/bin/python scripts/generate-speech-samples.py REQUEST.json RESULT.json
REQUEST: {root, engine, voice?, sample, rules}; or {root, batch:[...]}.
"""
import os,sys,json,time,hashlib,subprocess,tempfile,resource
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from pronunciation import plan,kokoro_phonemes
os.environ['HF_HUB_OFFLINE']='1';os.environ['HF_HUB_DISABLE_TELEMETRY']='1'
import numpy as np,soundfile as sf
MODELS={};CURRENT=None
def load(engine,root):
 global CURRENT,MODELS
 key='kokoro' if engine.startswith('kokoro') else engine
 import mlx.core as mx
 if CURRENT!=key:MODELS.clear();__import__('gc').collect();mx.clear_cache();CURRENT=key
 if key not in MODELS:
  from mlx_audio.tts.utils import load_model
  start=time.perf_counter();MODELS[key]=load_model(str(root/'private_assets/models/tts-audition'/key));elapsed=time.perf_counter()-start
 else:elapsed=0
 return MODELS[key],elapsed

def generate(job):
 root=Path(job.get('root',ROOT));config=json.loads((root/'config/speech-audition.json').read_text());engine=job['engine'];e=config['engines'][engine];sample=job['sample'];voice=job.get('voice') or e['roles'][sample['role']]
 if voice not in e['voices']:raise ValueError('未审核的音色。')
 prepared=plan(sample['text'],job['rules']);source={}
 if e.get('model_dir'):source=json.loads((root/'private_assets/models/tts-audition'/e['model_dir']/'source.json').read_text())
 identity=hashlib.sha256(json.dumps({'engine':engine,'voice':voice,'text':prepared['normalized'],'rules':prepared['rules_hash'],'source':source.get('revision'),'pipeline':3 if engine=='kokoro_controlled' else 2,'speed':1.0,'seed':42},ensure_ascii=False,sort_keys=True).encode()).hexdigest()
 folder=root/'private_assets/speech-review/audio';folder.mkdir(parents=True,exist_ok=True);folder.chmod(0o700);target=folder/(identity+'.wav');meta=folder/(identity+'.json')
 if meta.exists() and target.exists():return {**json.loads(meta.read_text()),'cached':True}
 t=time.perf_counter();load_seconds=0;surface=[];control=engine=='kokoro_controlled';generation_start=t
 if engine=='system':
  with tempfile.TemporaryDirectory() as tmp:
   aiff=Path(tmp)/'speech.aiff';subprocess.run(['say','-v',voice,'-r','175','-o',str(aiff)],input=prepared['normalized'].encode(),check=True,timeout=60)
   subprocess.run(['afconvert',str(aiff),str(target),'-f','WAVE','-d','LEI16'],check=True,timeout=30)
  audio,sr=sf.read(target)
 else:
  model,load_seconds=load(engine,root);generation_start=time.perf_counter()
  import mlx.core as mx;mx.random.seed(42)
  if engine=='qwen':
   results=model.generate_custom_voice(text=prepared['normalized'],speaker=voice,language='Chinese',temperature=0.7,max_tokens=2200,verbose=False)
   chunks=[];sr=24000
   for result in results:mx.eval(result.audio);chunks.append(np.array(result.audio).reshape(-1));sr=result.sample_rate
   audio=np.concatenate(chunks)
  elif engine=='kokoro':
   chunks=[];sr=24000
   for result in model.generate(text=prepared['normalized'],voice=voice,lang_code='z',speed=1.0):mx.eval(result.audio);chunks.append(np.array(result.audio).reshape(-1));sr=result.sample_rate
   audio=np.concatenate(chunks)
  else:
   pipe=model._get_pipeline('z');phone,surface=kokoro_phonemes(prepared)
   invalid=sorted(set(phone)-set(model.vocab))
   # Whitespace separates phonetic words; never allow the library to silently drop symbols.
   invalid=[x for x in invalid if not x.isspace()]
   if invalid:raise ValueError('模型音素表不支持：'+repr(invalid))
   chunks=[]
   # Bound chunks by punctuation, not arbitrary characters/phonemes.
   import re
   parts=re.findall(r'[^.!?;]+[.!?;]?',phone)
   for part in parts:
    if not part.strip():continue
    for result in pipe.generate_from_tokens(part.strip(),voice=voice,speed=1.0):mx.eval(result.audio);chunks.append(np.array(result.audio).reshape(-1))
   audio=np.concatenate(chunks);sr=24000
  sf.write(target,audio,sr,subtype='PCM_16')
 elapsed=time.perf_counter()-t;generation=time.perf_counter()-generation_start
 if audio.size<sr*.25 or not np.isfinite(audio).all():raise ValueError('音频为空、过短或含无效数值。')
 peak=float(np.abs(audio).max());rms=float(np.sqrt(np.mean(np.square(audio))))
 duration=len(audio)/sr;clip=float(np.mean(np.abs(audio)>=.999))
 warnings=list(prepared['warnings'])
 if not control:warnings.append('此后端未强制应用词典拼音；须试听验证，不宣称已纠正多音字。')
 if clip>.0001:warnings.append('存在接近满幅采样，请试听排查失真。')
 warnings.append('ASR只能辅助核对文字，不能验证声调、轻声、儿化或自然度。')
 if engine=='qwen':warnings.append('0.6B不支持情绪指令或已核实的逐词音素强制控制。')
 if control and any(r.get('erhua') for r in prepared['matches']):warnings.append('本样本的儿化控制未实现，禁止自动判为发音合格。')
 metadata={'id':identity,'sample':sample,'engine':engine,'voice':voice,'source':source,'prepared':prepared,'surface':surface,'control_applied':control,'duration':duration,'sample_rate':sr,'seconds':elapsed,'generation_seconds':generation,'load_seconds':load_seconds,'rtf':generation/duration,'peak':peak,'rms':rms,'clipping_fraction':clip,'rss_peak_mb':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024/1024,'warnings':warnings,'created':time.time(),'human_review':'pending','cached':False,'pipeline_version':3 if engine=='kokoro_controlled' else 2}
 if engine!='system':
  import mlx.core as mx;metadata['mlx_peak_gb']=mx.get_peak_memory()/1e9
 # Offline ASR checks lexical content only, separately from TTS latency.
 asr_python=root/'private_assets/runtime/speech-env/bin/python';asr_start=time.perf_counter()
 if asr_python.exists():
  try:
   from scipy.signal import resample_poly
   from math import gcd
   with tempfile.TemporaryDirectory() as tmp:
    check=Path(tmp)/'asr.wav';g=gcd(int(sr),16000);sf.write(check,resample_poly(audio,16000//g,int(sr)//g),16000,subtype='PCM_16')
    result=subprocess.run([str(asr_python),str(root/'scripts/transcribe-local.py'),str(check)],capture_output=True,text=True,check=True,timeout=45)
    metadata['asr_text']=json.loads(result.stdout)['text'];metadata['asr_seconds']=time.perf_counter()-asr_start
  except Exception as e:metadata['asr_error']=type(e).__name__
 active=np.flatnonzero(np.abs(audio)>.002)
 metadata['leading_quiet_seconds']=float(active[0]/sr) if len(active) else duration
 metadata['trailing_quiet_seconds']=float((len(audio)-1-active[-1])/sr) if len(active) else duration
 if metadata['trailing_quiet_seconds']>1.5:warnings.append('结尾静音较长，请试听句尾是否拖长或停顿异常。')
 target.chmod(0o600);meta.write_text(json.dumps(metadata,ensure_ascii=False,indent=2));meta.chmod(0o600)
 return metadata

def main():
 request=json.loads(Path(sys.argv[1]).read_text());jobs=request.get('batch',[request]);rows=[]
 for job in jobs:
  try:r=generate(job);rows.append(r);print(json.dumps({k:r[k] for k in ['id','engine','voice','seconds','duration','rtf']},ensure_ascii=False),flush=True)
  except Exception as e:
   import traceback;traceback.print_exc();rows.append({'error':str(e),'sample':job.get('sample'),'engine':job.get('engine')})
  Path(sys.argv[2]).write_text(json.dumps({'results':rows},ensure_ascii=False,indent=2))
if __name__=='__main__':main()
