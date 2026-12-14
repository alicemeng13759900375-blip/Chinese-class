"""Teacher-only, local speech auditions. Deliberately has no production activation API."""
import concurrent.futures,hashlib,json,os,re,secrets,shutil,subprocess,threading,time
from pathlib import Path
from pronunciation import plan,validate_rules
from agent_service import AgentError
class SpeechReviewService:
 def __init__(self,root,agents):
  self.root=Path(root);self.agents=agents;self.private=self.root/'private_assets/speech-review';self.private.mkdir(parents=True,exist_ok=True);self.private.chmod(0o700);self.lock=threading.RLock();self.pool=concurrent.futures.ThreadPoolExecutor(max_workers=1);self.jobs={}
 def auth(self,token):self.agents.require_admin(token)
 def config(self):return json.loads((self.root/'config/speech-audition.json').read_text(encoding='utf-8'))
 def rules(self):
  p=self.private/'pronunciation-overrides.json';return json.loads(p.read_text(encoding='utf-8')) if p.exists() else {**json.loads((self.root/'config/pronunciation.json').read_text(encoding='utf-8')),'revision':0}
 def write(self,path,value):
  temp=path.with_suffix('.tmp');temp.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8');temp.chmod(0o600);os.replace(temp,path)
 def approvals(self):
  p=self.private/'approvals.json';return json.loads(p.read_text(encoding='utf-8')) if p.exists() else {}
 def state(self,token):
  self.auth(token);rules=self.rules();cfg=self.config();h=plan('中文语音审核',rules['rules'])['rules_hash'];approved=self.approvals();clips=[]
  for path in sorted((self.private/'audio').glob('*.json'),key=lambda p:p.stat().st_mtime,reverse=True)[:200]:
   try:
    item=json.loads(path.read_text(encoding='utf-8'))
    if item.get('engine')=='kokoro_controlled' and item.get('pipeline_version',0)<3:continue
    a=approved.get(item['id']);item['approval']=a;item['approval_current']=bool(a and item['prepared']['rules_hash']==h);clips.append(item)
   except (ValueError,KeyError):continue
  engines={k:{**v,'installed':k=='system' or (self.root/'private_assets/models/tts-audition'/v.get('model_dir','')/'config.json').is_file()} for k,v in cfg['engines'].items()}
  return {'samples':cfg['samples'],'engines':engines,'pronunciation':rules,'clips':clips,'jobs':[dict(j) for j in list(self.jobs.values())[-12:]],'mode':'audition-only','notice':'试听审核不改变任何正式语音或视频。'}
 def analyze(self,token,data):self.auth(token);return plan(data.get('text'),self.rules()['rules'])
 def save_rules(self,token,data):
  self.auth(token)
  with self.lock:
   old=self.rules()
   if data.get('revision')!=old['revision']:raise AgentError('另一处已修改发音词典，请重新载入再合并。',409)
   try:rules=validate_rules(data.get('rules'))
   except ValueError as e:raise AgentError(str(e))
   if (self.private/'pronunciation-overrides.json').exists():shutil.copy2(self.private/'pronunciation-overrides.json',self.private/f'pronunciation-r{old["revision"]}.json')
   new={**old,'revision':old['revision']+1,'rules':rules,'updated':time.time()};self.write(self.private/'pronunciation-overrides.json',new)
  return new
 def generate(self,token,data):
  self.auth(token);cfg=self.config();engine=data.get('engine');base=next((s for s in cfg['samples'] if s['id']==data.get('sample')),None)
  if engine not in cfg['engines'] or not base:raise AgentError('请选择已配置的模型和测试材料。')
  voice=data.get('voice') or cfg['engines'][engine]['roles'][base['role']]
  if voice not in cfg['engines'][engine]['voices']:raise AgentError('未配置的音色。')
  sample={**base,'text':data.get('text',base['text'])};rules=self.rules()['rules']
  try:prepared=plan(sample['text'],rules)
  except ValueError as e:raise AgentError(str(e))
  runtime=self.root/'private_assets/runtime/tts-env/bin/python'
  if not runtime.exists():raise AgentError('独立TTS环境未安装。',503)
  key=hashlib.sha256(json.dumps([engine,voice,sample,prepared['rules_hash']],sort_keys=True,ensure_ascii=False).encode()).hexdigest()
  with self.lock:
   for j in self.jobs.values():
    if j['key']==key and j['status'] in ['queued','running']:return j
   if sum(j['status'] in ['queued','running'] for j in self.jobs.values())>=4:raise AgentError('已有试听任务等待，请稍后。',429)
   id=secrets.token_hex(12);job={'id':id,'key':key,'status':'queued','engine':engine,'voice':voice,'created':time.time()};self.jobs[id]=job
   self.pool.submit(self._run,id,{'root':str(self.root),'engine':engine,'voice':voice,'sample':sample,'rules':rules})
  return dict(job)
 def _run(self,id,request):
  directory=self.private/'jobs';directory.mkdir(exist_ok=True);directory.chmod(0o700);source=directory/(id+'.json');out=directory/(id+'-result.json');log=directory/(id+'.log');self.write(source,request);job=self.jobs[id];job['status']='running'
  try:
   with log.open('w') as stream:subprocess.run([str(self.root/'private_assets/runtime/tts-env/bin/python'),str(self.root/'scripts/generate-speech-samples.py'),str(source),str(out)],stdout=stream,stderr=stream,timeout=240,check=True)
   result=json.loads(out.read_text(encoding='utf-8'))['results'][0]
   if 'error' in result:raise ValueError(result['error'])
   job.update(status='done',clip=result['id'],finished=time.time())
  except Exception as e:job.update(status='error',error=str(e)[:500],finished=time.time())
 def audio(self,token,id):
  self.auth(token)
  if not isinstance(id,str) or not re.fullmatch(r'[a-f0-9]{64}',id):raise AgentError('无效的试听编号。',404)
  p=self.private/'audio'/(id+'.wav')
  if not p.is_file():raise AgentError('试听文件不存在。',404)
  return p.read_bytes()
 def approve(self,token,data):
  self.auth(token);id=data.get('id');self.audio(token,id);metadata=json.loads((self.private/'audio'/(id+'.json')).read_text(encoding='utf-8'))
  if metadata.get('engine')=='kokoro_controlled' and metadata.get('pipeline_version',0)<3:raise AgentError('旧前端试听版本已失效，请重新生成。',409)
  if metadata['prepared']['rules_hash']!=plan(metadata['sample']['text'],self.rules()['rules'])['rules_hash']:raise AgentError('发音词典已有更新，请重新生成最新版本后试听。',409)
  checks=data.get('checks') or {}
  if not all(checks.get(k) is True for k in ['pronunciation','naturalness','caption_match','no_distortion']):raise AgentError('请先试听并分别确认读音、音色、文字一致性及音频质量。')
  with self.lock:
   if metadata['prepared']['rules_hash']!=plan(metadata['sample']['text'],self.rules()['rules'])['rules_hash']:raise AgentError('发音词典已有更新，请重新生成后确认。',409)
   values=self.approvals();values[id]={'at':time.time(),'checks':checks,'notes':str(data.get('notes',''))[:1000],'audio_sha256':hashlib.sha256(self.audio(token,id)).hexdigest(),'rules_hash':metadata['prepared']['rules_hash'],'activation':'not-activated'};self.write(self.private/'approvals.json',values)
   folder=self.private/'approved';folder.mkdir(exist_ok=True);folder.chmod(0o700);shutil.copy2(self.private/'audio'/(id+'.wav'),folder/(id+'.wav'));(folder/(id+'.wav')).chmod(0o600)
   # Pin teacher-confirmed context readings for future configuration regression checks.
   fixtures=self.private/'pronunciation-regressions.json';cases=json.loads(fixtures.read_text(encoding='utf-8')) if fixtures.exists() else {}
   cases[id]={'text':metadata['sample']['text'],'expected':{r['phrase']:r['pinyin'] for r in metadata['prepared']['matches']},'rules_hash':metadata['prepared']['rules_hash'],'voice':metadata['voice'],'engine':metadata['engine'],'audio_sha256':values[id]['audio_sha256']}
   self.write(fixtures,cases)
  return {'saved':True,'approval':values[id],'notice':'已保存确认的试听版本，未替换正式语音。'}
