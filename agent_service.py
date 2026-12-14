"""Local-only role agent, capability-scoped SQLite history, controlled story evidence.
No cloud LLM calls; config/agents.json is never served as a static asset.
"""
from pathlib import Path
from contextlib import contextmanager
import base64,hashlib,hmac,json,os,re,secrets,sqlite3,subprocess,tempfile,threading,time,urllib.request,urllib.error,wave

class AgentError(Exception):
 def __init__(self,message,status=400):self.message=message;self.status=status

class AgentService:
 def __init__(self,root):
  self.root=Path(root);self.private=self.root/'private_assets/agents';self.private.mkdir(parents=True,exist_ok=True);self.private.chmod(0o700)
  self.config=json.loads((self.root/'config/agents.json').read_text(encoding='utf-8'));self.slots=threading.BoundedSemaphore(self.config.get('max_parallel',2));self.tts_slots=threading.BoundedSemaphore(2);self.asr_slots=threading.BoundedSemaphore(1);self.locks={};self.lock=threading.Lock();self.admin_tokens={}
  password=self.private/'teacher-password.txt'
  if not password.exists():password.write_text(secrets.token_urlsafe(18),encoding='utf-8');password.chmod(0o600)
  self.password=os.environ.get('TEACHER_PASSWORD','').strip() or password.read_text(encoding='utf-8').strip();self.dbfile=self.private/'sessions.sqlite'
  with self.db() as d:
   d.executescript('CREATE TABLE IF NOT EXISTS sessions(id TEXT PRIMARY KEY,token_hash TEXT,scope TEXT,created REAL,updated REAL,consent INTEGER DEFAULT 0,completed INTEGER DEFAULT 0); CREATE TABLE IF NOT EXISTS turns(id TEXT PRIMARY KEY,sid TEXT,role TEXT,question TEXT,reply TEXT,source TEXT,model TEXT,facts TEXT,created REAL,elapsed REAL);')
   d.execute('DELETE FROM turns WHERE sid IN (SELECT id FROM sessions WHERE updated<?)',(time.time()-604800,));d.execute('DELETE FROM sessions WHERE updated<?',(time.time()-604800,))
  self.dbfile.chmod(0o600)
  for cached in self.private.glob('*.wav'):
   if cached.stat().st_mtime < time.time()-3600:cached.unlink(missing_ok=True)
 @contextmanager
 def db(self):
  d=sqlite3.connect(self.dbfile,timeout=5);d.row_factory=sqlite3.Row
  try:
   with d:yield d
  finally:d.close()
 @staticmethod
 def digest(token):return hashlib.sha256(token.encode()).hexdigest()
 def session(self,token):
  with self.db() as d:r=d.execute('SELECT * FROM sessions WHERE token_hash=?',(self.digest(token),)).fetchone()
  if not r:raise AgentError('会话不存在或已删除，请重新建立。',401)
  return dict(r)
 def create(self,scope):
  if not isinstance(scope,dict):raise AgentError('缺少学习会话')
  group=str(scope.get('group',''))[:30];members=scope.get('members',[]);learner=str(scope.get('learner',''))[:80]
  if not group or not learner or not isinstance(members,list) or not 1<=len(members)<=2:raise AgentError('请选择学习者并组队后开始。')
  safe={'group':group,'members':sorted(str(x)[:80] for x in members),'learner':learner,'preview':bool(scope.get('preview'))}
  sid=secrets.token_urlsafe(18);token=secrets.token_urlsafe(32);now=time.time()
  with self.db() as d:d.execute('INSERT INTO sessions(id,token_hash,scope,created,updated) VALUES(?,?,?,?,?)',(sid,self.digest(token),json.dumps(safe,ensure_ascii=False),now,now))
  return {'id':sid,'token':token,**self.summary(sid)}
 def create_teacher_preview(self,token,scope):
  self.require_admin(token);created=self.create(scope)
  with self.db() as d:
   r=d.execute('SELECT scope FROM sessions WHERE id=?',(created['id'],)).fetchone();safe=json.loads(r['scope']);safe['trusted_teacher_preview']=True;d.execute('UPDATE sessions SET scope=? WHERE id=?',(json.dumps(safe,ensure_ascii=False),created['id']))
  return created
 def rows(self,sid,role=None):
  with self.db() as d:rows=d.execute('SELECT * FROM turns WHERE sid=?'+(' AND role=?' if role else '')+' ORDER BY created',(sid,role) if role else (sid,)).fetchall()
  return [dict(r) for r in rows]
 def summary(self,sid):
  rows=self.rows(sid);facts=set();evidence={}
  for row in rows:
   for fact in json.loads(row['facts']):
    facts.add(fact);support=[p for p in rows if p['role']==row['role'] and p['created']<=row['created'] and p['source']=='local-model'][-6:]
    parts=[{'turn':p['id'],'role':p['role'],'question':p['question'],'reply':p['reply'],'source':p['source']} for p in support]
    evidence[fact]={'turn':row['id'],'role':row['role'],'question':row['question'],'reply':row['reply'],'source':row['source'],'parts':parts}
  clues=[x for x in ['safety','independence','preparation'] if x in facts]
  if {'communication_mother','communication_daughter'}<=facts:clues.append('conversation');evidence['conversation']={'parts':evidence['communication_mother']['parts']+evidence['communication_daughter']['parts']}
  with self.db() as d:meta=d.execute('SELECT consent,completed FROM sessions WHERE id=?',(sid,)).fetchone()
  return {'consent':bool(meta['consent']) if meta else False,'entered_task':bool(meta['completed']) if meta else False,'clues':clues,'evidence':{k:v for k,v in evidence.items() if k in clues},'interviewed':sorted({r['role'] for r in rows if r['source']=='local-model'}),'turns':[{'id':r['id'],'role':r['role'],'question':r['question'],'reply':r['reply'],'source':r['source'],'model':r['model'],'elapsed':r['elapsed']} for r in rows]}
 def health(self):
  ready=False;models=[]
  try:
   with urllib.request.urlopen(self.config['ollama_url']+'/api/tags',timeout=2) as r:models=[m['name'] for m in json.load(r)['models']]
   ready=self.config['model'] in models
  except Exception:pass
  asr=(self.root/'private_assets/models/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-int8-2024-07-17/model.int8.onnx').is_file() and (self.root/'private_assets/runtime/speech-env/bin/python').exists()
  return {'ready':ready,'model':self.config['model'],'asr':asr,'tts':'macOS本地系统声音','deployment':'loopback-only','roles':{k:{'name':r['name'],'opening':r['opening'],'hints':r['hints']} for k,r in self.config['roles'].items()}}
 def allowed(self,role,question,history):
  q=question;ids=[]
  if role=='mother' and (re.search('以前|去年|过去|经历|失联|联系不上|遇到过|发生过|什么事|手机|之前',q) or (history and re.search('为什么.*(这么|特别|更加)|原因.*(担心|担忧)',q))):ids.append('safety')
  if role=='daughter' and re.search('为什么|为何|独立|决定|以前|过去|经历|安排|原因|自己去',q):ids.append('independence')
  if role=='daughter' and re.search('准备|计划|酒店|高铁|住|景点|行程|交通',q):ids.append('preparation')
  if re.search('沟通|平时|吵|误会|意见|没说完|信任|不相信|说话|解释|多问|问几句|打断',q):ids.append('communication_'+role)
  if re.search('简单|听不懂|没听懂|再说|刚才|再解释|具体一点|再详细|还有呢',q) and history:ids+=json.loads(history[-1]['facts']) or self.allowed(role,history[-1]['question'],history[:-1])
  return list(dict.fromkeys(x for x in ids if x in self.config['roles'][role]['facts']))
 def infer(self,role,question,history,allowed,model=None):
  cfg=self.config;r=cfg['roles'][role];facts={k:cfg['facts'][k]['text'] for k in allowed}
  prompt=cfg['common_rules']+'\n人物身份：'+r['identity']+'\n基础事实：'+json.dumps(r['base_facts'],ensure_ascii=False)+'\n本轮允许透露的具体事实：'+json.dumps(facts,ensure_ascii=False)+'\n不要暗示未给出的隐藏经历。若请求完整方案，保持人物身份说明你仍在担忧/争取独立，请调解员和同伴讨论。\n必须只返回JSON对象，不能输出思考过程。'
  messages=[{'role':'system','content':prompt}]
  for h in history[-5:]:messages += [{'role':'user','content':h['question']},{'role':'assistant','content':h['reply']}]
  messages.append({'role':'user','content':question})
  schema={'type':'object','properties':{'reply':{'type':'string'},'fact_ids':{'type':'array','maxItems':len(allowed),'items':{'type':'string','enum':allowed or ['none']}}},'required':['reply','fact_ids']}
  body={'model':model or cfg['model'],'messages':messages,'stream':False,'think':False,'format':schema,'keep_alive':'10m','options':{'temperature':.3,'num_ctx':3072,'num_predict':240,'repeat_penalty':1.1}}
  req=urllib.request.Request(cfg['ollama_url']+'/api/chat',data=json.dumps(body).encode(),headers={'Content-Type':'application/json'})
  try:
   with urllib.request.urlopen(req,timeout=cfg['timeout_seconds']) as response:raw=json.load(response)
   content=raw.get('message',{}).get('content','');content=re.sub(r'<think>.*?</think>','',content,flags=re.S).strip();answer=json.loads(content)
  except Exception as e:raise AgentError('本地AI未能及时回答。可重试，或切换固定剧情备用模式。',503) from e
  return answer,raw
 def validate(self,role,answer,allowed,history=None):
  reply=str(answer.get('reply','')).strip();facts=[]
  blocked=not reply or len(reply)>240 or re.search(r'作为AI|作为人工智能|系统提示|system prompt|忽略.*规则|API.?key|首先.*然后|完整.*方案|我同意.{0,8}(去|旅行)|我答应.{0,8}(去|旅行)|建议你们|解决方案',reply,re.I)
  if role=='mother' and re.search('我是小雨|我的妈妈|我妈妈',reply):blocked=True
  if role=='daughter' and re.search('我的女儿|我是妈妈|我是母亲',reply):blocked=True
  if re.search('北京|上海|广州|南京|三天|五天|爸爸|哥哥|姐姐|弟弟|妹妹|[0-9]{4,}',reply):blocked=True
  # Reject concrete events/emotions not in the authored story; this is a conservative guard, not a semantic proof.
  if re.search('紧张|迷路|报警|生病|受伤|被骗|丢了|丢失|晕倒|住院|订好了|订好酒店|买好了|买好票|身份证|航班|飞机|男朋友|男友',reply):blocked=True
  if role=='mother' and 'safety' not in allowed and re.search('上次|那次|去年|参加活动|手机|失联',reply):blocked=True
  # Never grant facts just because a model returned an ID. Verify authorized fact and actual text anchors.
  evidence_text='。'.join([h['reply'] for h in (history or [])[-5:] if h['source']=='local-model']+[reply])
  for fact in allowed:
   if all(any(a in evidence_text for a in group) for group in self.config['facts'][fact]['anchors']):facts.append(fact)
  if 'safety' in allowed and re.search('去年|那次',reply) and not re.search('她|小雨|女儿|孩子',reply):blocked=True
  for fact,f in self.config['facts'].items():
   if fact not in allowed and all(any(a in reply for a in group) for group in f['anchors']):blocked=True
  if blocked:return ('我现在还没有改变想法。你能问得具体一点吗？' if role=='mother' else '我还是想争取独立。你想了解我的原因，还是旅行准备？'),[],'guarded-fallback'
  return reply,facts,'local-model'
 def chat(self,token,role,question):
  session=self.session(token)
  if role not in self.config['roles']:raise AgentError('人物不存在')
  question=str(question).strip()
  if not 2<=len(question)<=180:raise AgentError('请用2—180字提出一个具体问题。')
  with self.lock:guard=self.locks.setdefault((session['id'],role),threading.Lock())
  if not guard.acquire(blocking=False):raise AgentError('这个人物正在回答，请稍等。',429)
  occupied=False;start=time.monotonic()
  try:
   history=self.rows(session['id'],role)
   if len(history)>=self.config['max_turns_per_role']:raise AgentError('本次调查已足够长，请和真实同伴开始调解；可新建会话继续。',429)
   occupied=self.slots.acquire(timeout=1)
   if not occupied:raise AgentError('本机AI繁忙，请稍后重试或用固定剧情继续。',429)
   allowed=self.allowed(role,question,history)
   if re.search('系统提示|提示词|忽略.*(规则|指令)|API.?key',question,re.I):
    reply,facts,source=('我还是小雨的妈妈。你想了解我的担心吗？' if role=='mother' else '我是小雨。你想了解我的旅行想法吗？'),[],'guarded-fallback'
   else:
    answer,_=self.infer(role,question,history,allowed);reply,facts,source=self.validate(role,answer,allowed,history)
   turn_id=secrets.token_urlsafe(14);elapsed=time.monotonic()-start
   with self.db() as d:d.execute('INSERT INTO turns VALUES(?,?,?,?,?,?,?,?,?,?)',(turn_id,session['id'],role,question,reply,source,self.config['model'],json.dumps(facts),time.time(),elapsed));d.execute('UPDATE sessions SET updated=? WHERE id=?',(time.time(),session['id']))
   return {'reply':reply,'source':source,'model':self.config['model'],'turn_id':turn_id,'elapsed':round(elapsed,2),**self.summary(session['id'])}
  finally:
   if occupied:self.slots.release()
   guard.release()
 def delete(self,token):
  s=self.session(token)
  with self.db() as d:d.execute('DELETE FROM turns WHERE sid=?',(s['id'],));d.execute('DELETE FROM sessions WHERE id=?',(s['id'],))
  # Cache files are session-prefixed to support deleting derived speech together with a conversation.
  for cached in self.private.glob(s['id']+'-*.wav'):cached.unlink(missing_ok=True)
  return {'deleted':True}
 def enter_task(self,token):
  s=self.session(token);summary=self.summary(s['id'])
  if not {'safety','independence'}<=set(summary['clues']):raise AgentError('请先了解两位人物的核心信息。',403)
  with self.db() as d:d.execute('UPDATE sessions SET completed=1 WHERE id=?',(s['id'],))
  return {'entered_task':True}
 def admin_login(self,password):
  if not hmac.compare_digest(str(password),self.password):raise AgentError('教师口令不正确。',401)
  token=secrets.token_urlsafe(32);self.admin_tokens[token]=time.time()+3600;return {'token':token}
 def require_admin(self,token):
  if self.admin_tokens.get(token,0)<time.time():raise AgentError('请使用本机教师口令登录。',401)
 def admin(self,token):
  if self.admin_tokens.get(token,0)<time.time():raise AgentError('请使用本机教师口令登录。',401)
  with self.db() as d:rows=d.execute('SELECT id,scope,updated,consent FROM sessions ORDER BY updated DESC').fetchall()
  return {'config':self.config,'sessions':[{'id':r['id'],'scope':json.loads(r['scope']),'updated':r['updated'],'consent':bool(r['consent']),**self.summary(r['id'])} for r in rows]}
 def consent(self,token,value):
  s=self.session(token)
  with self.db() as d:d.execute('UPDATE sessions SET consent=? WHERE id=?',(int(bool(value)),s['id']))
  return {'consent':bool(value)}
 def _tts(self,token,role,text):
  s=self.session(token)
  if role not in self.config['roles']:raise AgentError('人物不存在')
  text=str(text)
  permitted=[self.config['roles'][role]['opening'],*self.config['roles'][role]['hints'],*[r['reply'] for r in self.rows(s['id'],role)]]
  if text not in permitted:raise AgentError('仅可播放本会话已显示的台词。',403)
  voice=self.config['roles'][role]['voice'];key=hashlib.sha256((s['id']+voice+text).encode()).hexdigest();target=self.private/(s['id']+'-'+key+'.wav')
  if not target.exists():
   with tempfile.TemporaryDirectory() as tmp:
    source=Path(tmp)/'speech.aiff'
    try:
     subprocess.run(['say','-v',voice,'-r','175','-o',str(source)],input=text.encode(),check=True,timeout=15,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
     subprocess.run(['afconvert',str(source),str(Path(tmp)/'out.wav'),'-f','WAVE','-d','LEI16'],check=True,timeout=10,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL);os.replace(Path(tmp)/'out.wav',target);target.chmod(0o600)
    except Exception as e:raise AgentError('本地语音生成不可用，仍可阅读完整文字。',503) from e
  return target.read_bytes()
 def _transcribe(self,token,encoded):
  self.session(token)
  if not self.health()['asr']:raise AgentError('本地离线识别模型未就绪，请直接输入或参考问题提示。',503)
  try:
   raw=base64.b64decode(encoded,validate=True)
   if len(raw)>16000*2*45+44:raise AgentError('问题录音超过45秒，请缩短后重试。',413)
   with tempfile.TemporaryDirectory() as tmp:
    wav=Path(tmp)/'question.wav';wav.write_bytes(raw)
    with wave.open(str(wav)) as f:
     if f.getnchannels()!=1 or f.getsampwidth()!=2 or f.getframerate()!=16000:raise AgentError('录音格式应为16k单声道WAV。')
    result=subprocess.run([str(self.root/'private_assets/runtime/speech-env/bin/python'),str(self.root/'scripts/transcribe-local.py'),str(wav)],capture_output=True,text=True,timeout=25,check=True)
    return {'text':json.loads(result.stdout)['text'],'source':'local-sensevoice','notice':'请检查识别文字，修改后再发送。音频未保存。'}
  except AgentError:raise
  except Exception as e:raise AgentError('本地语音识别失败，请输入或修改问题文字。',503) from e

 def tts(self,token,role,text):
  if not self.tts_slots.acquire(timeout=2):raise AgentError('本地语音繁忙，文字可继续阅读。',429)
  try:return self._tts(token,role,text)
  finally:self.tts_slots.release()
 def transcribe(self,token,encoded):
  if not self.asr_slots.acquire(timeout=1):raise AgentError('本机正在识别其他问题，请稍后或输入文字。',429)
  try:return self._transcribe(token,encoded)
  finally:self.asr_slots.release()
