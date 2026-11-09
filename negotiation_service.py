"""Teacher-led A/B inquiry, authenticated voice messages and versioned joint outcomes.
Reuses classroom identities, private SQLite, the existing local Agents and offline ASR.
"""
from pathlib import Path
import base64,json,secrets,sqlite3,subprocess,tempfile,time,wave
from agent_service import AgentError

class CardConflict(AgentError):
 def __init__(self,card):super().__init__('已有新版本；你的草稿仍保留，请比对合并后再保存。',409);self.card=card

class NegotiationService:
 def __init__(self,root,pairing,agents):
  self.root=Path(root);self.pairing=pairing;self.agents=agents;self.audio=self.root/'private_assets/negotiation/audio';self.audio.mkdir(parents=True,exist_ok=True);self.audio.chmod(0o700)
  with self.db() as d:d.executescript('''
CREATE TABLE IF NOT EXISTS n_rooms(room TEXT PRIMARY KEY,selection_open INTEGER DEFAULT 1,limit_a INTEGER DEFAULT 10,limit_b INTEGER DEFAULT 10,discussion_open INTEGER DEFAULT 0,paused INTEGER DEFAULT 0,card_open INTEGER DEFAULT 0,homework_open INTEGER DEFAULT 0,homework_seconds INTEGER DEFAULT 180,counter INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS n_students(learner TEXT PRIMARY KEY,room TEXT NOT NULL,watched INTEGER DEFAULT 0,role TEXT,done INTEGER DEFAULT 0,agent_sid TEXT,agent_token TEXT,share_consent INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS n_teams(id TEXT PRIMARY KEY,room TEXT NOT NULL,code TEXT NOT NULL,a TEXT NOT NULL,b TEXT NOT NULL,active INTEGER DEFAULT 1,round INTEGER DEFAULT 1,submit_allowed INTEGER DEFAULT 1,created REAL NOT NULL);
CREATE UNIQUE INDEX IF NOT EXISTS n_one_a ON n_teams(a) WHERE active=1;
CREATE UNIQUE INDEX IF NOT EXISTS n_one_b ON n_teams(b) WHERE active=1;
CREATE TABLE IF NOT EXISTS n_ack(team TEXT,round INTEGER,learner TEXT,PRIMARY KEY(team,round,learner));
CREATE TABLE IF NOT EXISTS n_voices(id TEXT PRIMARY KEY,team TEXT,owner TEXT NOT NULL,role TEXT,kind TEXT NOT NULL,round INTEGER,file TEXT NOT NULL,duration REAL NOT NULL,raw_transcript TEXT NOT NULL,transcript TEXT DEFAULT '',confirmed INTEGER DEFAULT 0,version INTEGER DEFAULT 0,created REAL NOT NULL,client_id TEXT NOT NULL,asr_status TEXT,UNIQUE(owner,client_id));
CREATE TABLE IF NOT EXISTS n_cards(team TEXT PRIMARY KEY,version INTEGER DEFAULT 0,data TEXT NOT NULL DEFAULT '{"outcome":"","result":"","reason":""}',a_confirm INTEGER,b_confirm INTEGER,status TEXT DEFAULT 'draft',submitted REAL,comment TEXT DEFAULT '',updated REAL);
CREATE TABLE IF NOT EXISTS n_card_edits(team TEXT,request_id TEXT,learner TEXT,version INTEGER,PRIMARY KEY(team,request_id));
CREATE TABLE IF NOT EXISTS n_homeworks(learner TEXT PRIMARY KEY,team TEXT,voice TEXT,submitted REAL,feedback TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS n_audit(id INTEGER PRIMARY KEY,room TEXT,action TEXT,details TEXT,created REAL);
''')
 def db(self):return self.pairing.db()
 def admin(self,token):self.agents.require_admin(token)
 def _student(self,d,token):
  a=self.pairing.actor(d,token);self._room(d,a['room']);row=d.execute('SELECT * FROM n_students WHERE learner=?',(a['id'],)).fetchone()
  if not row:d.execute('INSERT INTO n_students(learner,room) VALUES(?,?)',(a['id'],a['room']));row=d.execute('SELECT * FROM n_students WHERE learner=?',(a['id'],)).fetchone()
  s=dict(row)
  if s['room']!=a['room']:
   if s['role']:raise AgentError('已确认身份，请由教师调整课堂归属。',409)
   d.execute('UPDATE n_students SET room=? WHERE learner=?',(a['room'],a['id']));s['room']=a['room']
  return dict(a),s
 def _room(self,d,room):
  row=d.execute('SELECT * FROM n_rooms WHERE room=?',(room,)).fetchone()
  if not row:d.execute('INSERT INTO n_rooms(room) VALUES(?)',(room,));row=d.execute('SELECT * FROM n_rooms WHERE room=?',(room,)).fetchone()
  return dict(row)
 def _team(self,d,identity):
  r=d.execute('SELECT * FROM n_teams WHERE active=1 AND (a=? OR b=?)',(identity,identity)).fetchone();return dict(r) if r else None
 def _owned_team(self,d,a,team):
  t=self._team(d,a['id'])
  if not t or t['id']!=team:raise AgentError('当前配对不匹配，不能访问其他小组。',403)
  return t
 def _ready(self,d,t):return d.execute('SELECT COUNT(*) FROM n_students WHERE learner IN (?,?) AND done=1',(t['a'],t['b'])).fetchone()[0]==2
 def _discussion(self,d,t):
  c=self._room(d,t['room'])
  if not t['active'] or not self._ready(d,t) or not c['discussion_open'] or c['paused']:raise AgentError('须双方完成调查，并由教师开放双人协商。',403)
  return c
 def _card_gate(self,d,t):
  c=self._discussion(d,t)
  if t['round']!=4 or not c['card_open'] or not t['submit_allowed']:raise AgentError('三轮完成且教师开放结果卡提交后才可确认或提交。',403)
 def _card(self,d,team):
  d.execute('INSERT OR IGNORE INTO n_cards(team,updated) VALUES(?,?)',(team,time.time()));r=dict(d.execute('SELECT * FROM n_cards WHERE team=?',(team,)).fetchone());r['data']=json.loads(r['data']);return r
 def _private_clues(self,s):
  if not s['agent_sid']:return []
  rows=self.agents.rows(s['agent_sid']);facts={k for row in rows if row['source']=='local-model' for k in json.loads(row['facts'])}
  own=['safety','communication_mother'] if s['role']=='A' else ['independence','preparation','communication_daughter']
  names={'safety':'过去的担忧经历','independence':'独立决策的愿望','preparation':'部分准备与尚未决定的住宿','communication_mother':'妈妈眼中的沟通困难','communication_daughter':'小雨眼中的沟通困难'}
  return [{'id':k,'title':names[k],'text':self.agents.config['facts'][k]['text'],'evidence':[{'question':r['question'],'reply':r['reply']} for r in rows if k in json.loads(r['facts'])]} for k in own if k in facts]
 def _voices(self,d,t,owner=None):
  rows=d.execute('SELECT * FROM n_voices WHERE team=? AND kind=\'discussion\' AND (confirmed=1 OR owner=?) ORDER BY created,id',(t['id'],owner or '')).fetchall()
  return [{k:r[k] for k in ['id','owner','role','round','duration','raw_transcript','transcript','confirmed','version','created','asr_status']} for r in rows]
 def state(self,token):
  with self.db() as d:
   a,s=self._student(d,token);c=self._room(d,s['room']);counts={r: d.execute('SELECT COUNT(*) FROM n_students WHERE room=? AND role=?',(s['room'],r)).fetchone()[0] for r in ['A','B']};t=self._team(d,a['id']);out={'learner':{'id':a['id'],'label':a['label'],'passed':bool(a['passed'])},'student':{k:s[k] for k in ['room','role','watched','done','share_consent']},'control':c,'counts':counts,'clues':self._private_clues(s),'team':None,'messages':[],'card':None,'homework':None}
   if t:
    t['a_label']=d.execute('SELECT label FROM learners WHERE id=?',(t['a'],)).fetchone()[0];t['b_label']=d.execute('SELECT label FROM learners WHERE id=?',(t['b'],)).fetchone()[0];t['both_done']=self._ready(d,t);t['acks']=[r[0] for r in d.execute('SELECT learner FROM n_ack WHERE team=? AND round=?',(t['id'],t['round']))];out['team']=t
    out['messages']=self._voices(d,t,a['id']);out['card']=self._card(d,t['id']) if t['round']==4 else None
   h=d.execute('SELECT h.*,v.duration,v.raw_transcript,v.transcript,v.asr_status FROM n_homeworks h JOIN n_voices v ON v.id=h.voice WHERE h.learner=?',(a['id'],)).fetchone();out['homework']=dict(h) if h else None
   return out
 def video(self,token,data):
  with self.db() as d:
   a,s=self._student(d,token)
   if not a['passed']:raise AgentError('请先独立完成三关并领取家庭调解员资格证。',403)
   if data.get('completed') is not True:raise AgentError('请先观看视频或完整阅读对白。')
   d.execute('UPDATE n_students SET watched=1 WHERE learner=?',(a['id'],))
  return self.state(token)
 def choose_role(self,token,data):
  role=data.get('role')
  if role not in ['A','B']:raise AgentError('请选择A或B。')
  with self.db() as d:
   d.execute('BEGIN IMMEDIATE');a,s=self._student(d,token);c=self._room(d,s['room'])
   if not a['passed'] or not s['watched']:raise AgentError('请先获得资格证并观看情境视频。',403)
   if s['role'] and s['role']!=role:raise AgentError('身份已确认，需要更改请联系教师。',409)
   if not s['role']:
    if not c['selection_open']:raise AgentError('教师尚未开放身份选择。',403)
    used=d.execute('SELECT COUNT(*) FROM n_students WHERE room=? AND role=?',(s['room'],role)).fetchone()[0]
    if used>=c['limit_a' if role=='A' else 'limit_b']:raise AgentError('这个身份已满额，请选择另一方或联系教师。',409)
    d.execute('UPDATE n_students SET role=? WHERE learner=?',(role,a['id']))
  return self.state(token)
 def bind_agent(self,token):
  with self.db() as d:
   d.execute('BEGIN IMMEDIATE');a,s=self._student(d,token)
   if not a['passed'] or not s['watched'] or not s['role']:raise AgentError('先完成复习、观看视频并确认A/B身份。',403)
   if s['agent_token']:
    try:self.agents.session(s['agent_token']);return {'id':s['agent_sid'],'token':s['agent_token'],**self.agents.summary(s['agent_sid'])}
    except AgentError:pass
   assigned='mother' if s['role']=='A' else 'daughter';created=self.agents.create({'group':'独立调查:'+s['room'],'members':[a['id']],'learner':a['id'],'flowOwner':a['id'],'assignedRole':assigned,'workflow':True})
   # AgentService persists only trusted fields below; arbitrary client scopes never set these permissions.
   with self.agents.db() as ad:
    row=ad.execute('SELECT scope FROM sessions WHERE id=?',(created['id'],)).fetchone();scope=json.loads(row['scope']);scope.update({'flowOwner':a['id'],'assignedRole':assigned,'workflow':True});ad.execute('UPDATE sessions SET scope=? WHERE id=?',(json.dumps(scope,ensure_ascii=False),created['id']))
   d.execute('UPDATE n_students SET agent_sid=?,agent_token=? WHERE learner=?',(created['id'],created['token'],a['id']))
   return created
 def guard_agent(self,token,role=None):
  session=self.agents.session(token);scope=json.loads(session['scope'])
  if not scope.get('workflow'):
   if not scope.get('trusted_teacher_preview'):raise AgentError('旧版调查已归档，请从新版A/B身份入口开始。',403)
   return
  with self.db() as d:s=d.execute('SELECT role,agent_sid FROM n_students WHERE learner=?',(scope['flowOwner'],)).fetchone()
  assigned='mother' if s and s['role']=='A' else 'daughter'
  if not s or s['agent_sid']!=session['id'] or not s['role'] or assigned!=scope['assignedRole'] or (role and assigned!=role):raise AgentError('你只能向所代表人物的Agent调查。',403)
 def finish_inquiry(self,token):
  with self.db() as d:
   a,s=self._student(d,token);facts={x['id'] for x in self._private_clues(s)};needed={'safety'} if s['role']=='A' else {'independence','preparation'}
   if not s['role'] or not needed<=facts:raise AgentError('请通过真实提问取得本方核心线索，再完成调查。',403)
   d.execute('UPDATE n_students SET done=1 WHERE learner=?',(a['id'],))
  return self.state(token)
 def consent(self,token,value):
  with self.db() as d:a,s=self._student(d,token);d.execute('UPDATE n_students SET share_consent=? WHERE learner=?',(int(value is True),a['id']))
  return {'saved':True}
 def _new_team(self,d,room,a,b):
  for identity,role in [(a,'A'),(b,'B')]:
   s=d.execute('SELECT role,room FROM n_students WHERE learner=?',(identity,)).fetchone()
   if not s or s['role']!=role or s['room']!=room or self._team(d,identity):raise AgentError('请选择同班未配对的一名A和一名B。',409)
  c=self._room(d,room);number=c['counter']+1;d.execute('UPDATE n_rooms SET counter=? WHERE room=?',(number,room));tid=secrets.token_urlsafe(18);d.execute('INSERT INTO n_teams(id,room,code,a,b,created) VALUES(?,?,?,?,?,?)',(tid,room,f'第{number}组',a,b,time.time()));return tid
 def teacher_state(self,token,room):
  self.admin(token);room=self.pairing.clean(room).upper()
  with self.db() as d:
   c=self._room(d,room);students=[dict(r) for r in d.execute('SELECT l.id,l.label,l.passed,COALESCE(s.watched,0) watched,s.role,COALESCE(s.done,0) done,COALESCE(s.share_consent,0) share_consent FROM learners l LEFT JOIN n_students s ON s.learner=l.id WHERE l.room=? ORDER BY l.updated DESC',(room,))];teams=[]
   for row in d.execute('SELECT * FROM n_teams WHERE room=? ORDER BY created',(room,)):
    t=dict(row);t['card']=self._card(d,t['id']);t['messages']=self._voices(d,t);t['both_done']=self._ready(d,t);teams.append(t)
   homework=[dict(r) for r in d.execute('SELECT h.*,v.duration,v.transcript,l.label FROM n_homeworks h JOIN n_voices v ON v.id=h.voice JOIN learners l ON l.id=h.learner WHERE l.room=?',(room,))]
   return {'control':c,'students':students,'teams':teams,'homeworks':homework}
 def teacher_action(self,token,data):
  self.admin(token);room=self.pairing.clean(data.get('room')).upper();action=data.get('action')
  with self.db() as d:
   d.execute('BEGIN IMMEDIATE');c=self._room(d,room)
   if action=='control':
    allowed=['selection_open','discussion_open','paused','card_open','homework_open','homework_seconds','limit_a','limit_b']
    for key in allowed:
     if key not in data:continue
     value=int(data[key]);minimum,maximum=(30,600) if key=='homework_seconds' else (0,100) if key.startswith('limit_') else (0,1)
     if not minimum<=value<=maximum:raise AgentError('课堂设置数值不在范围内。')
     if key.startswith('limit_') and value<d.execute('SELECT COUNT(*) FROM n_students WHERE room=? AND role=?',(room,key[-1].upper())).fetchone()[0]:raise AgentError('名额不能少于已选择该身份的人数。',409)
     d.execute('UPDATE n_rooms SET '+key+'=? WHERE room=?',(value,room))
   elif action=='auto_pair':
    free={r:[x[0] for x in d.execute('SELECT s.learner FROM n_students s WHERE s.room=? AND s.role=? AND NOT EXISTS(SELECT 1 FROM n_teams t WHERE t.active=1 AND (t.a=s.learner OR t.b=s.learner)) ORDER BY s.learner',(room,r))] for r in ['A','B']}
    for a,b in zip(free['A'],free['B']):self._new_team(d,room,a,b)
   elif action=='pair':self._new_team(d,room,data.get('a'),data.get('b'))
   elif action in ['unpair','submit_permission','reopen_card','comment']:
    t=d.execute('SELECT * FROM n_teams WHERE id=? AND room=?',(data.get('team'),room)).fetchone()
    if not t:raise AgentError('小组不存在。',404)
    if action=='unpair':d.execute('UPDATE n_teams SET active=0 WHERE id=?',(t['id'],))
    elif action=='submit_permission':d.execute('UPDATE n_teams SET submit_allowed=? WHERE id=?',(int(data.get('allowed') is True),t['id']))
    elif action=='comment':self._card(d,t['id']);d.execute('UPDATE n_cards SET comment=? WHERE team=?',(str(data.get('comment',''))[:1000],t['id']))
    else:self._card(d,t['id']);d.execute("UPDATE n_cards SET version=version+1,a_confirm=NULL,b_confirm=NULL,status='draft',submitted=NULL WHERE team=?",(t['id'],))
   elif action=='role':
    identity=data.get('learner');role=data.get('role');s=d.execute('SELECT s.*,l.passed FROM n_students s JOIN learners l ON l.id=s.learner WHERE s.learner=? AND s.room=?',(identity,room)).fetchone()
    if not s or not s['passed'] or not s['watched'] or role not in ['A','B',None]:raise AgentError('学生须已通关并观看视频，身份只能为A、B或取消。')
    if role and role!=s['role'] and d.execute('SELECT COUNT(*) FROM n_students WHERE room=? AND role=?',(room,role)).fetchone()[0]>=c['limit_a' if role=='A' else 'limit_b']:raise AgentError('该身份名额已满，请先调整上限。',409)
    if role!=s['role']:
     t=self._team(d,identity)
     if t:d.execute('UPDATE n_teams SET active=0 WHERE id=?',(t['id'],))
     d.execute('UPDATE n_students SET role=?,done=0,agent_sid=NULL,agent_token=NULL WHERE learner=?',(role,identity))
   elif action=='homework_feedback':
    identity=data.get('learner')
    if not d.execute('SELECT 1 FROM learners WHERE id=? AND room=?',(identity,room)).fetchone():raise AgentError('学生不属于当前课堂。',403)
    d.execute('UPDATE n_homeworks SET feedback=? WHERE learner=?',(str(data.get('feedback',''))[:1000],identity))
   else:raise AgentError('未知教师操作。')
   d.execute('INSERT INTO n_audit(room,action,details,created) VALUES(?,?,?,?)',(room,action,json.dumps({k:v for k,v in data.items() if k!='password'},ensure_ascii=False),time.time()))
  return self.teacher_state(token,room)
 def _recognize(self,path):
  executable=self.root/'private_assets/runtime/speech-env/bin/python'
  if not executable.exists():return '', 'manual-required'
  if not self.agents.asr_slots.acquire(timeout=1):return '', 'manual-required'
  try:
   r=subprocess.run([str(executable),str(self.root/'scripts/transcribe-local.py'),str(path)],capture_output=True,text=True,check=True,timeout=30);return str(json.loads(r.stdout)['text']), 'local-sensevoice'
  except Exception:return '', 'manual-required'
  finally:self.agents.asr_slots.release()
 def voice(self,token,data):
  client=self.pairing.clean(data.get('clientId'),80);kind=data.get('kind','discussion')
  if kind not in ['discussion','homework']:raise AgentError('录音类型无效。')
  with self.db() as d:
   a,s=self._student(d,token);t=self._owned_team(d,a,data.get('team'))
   found=d.execute('SELECT id FROM n_voices WHERE owner=? AND client_id=?',(a['id'],client)).fetchone()
   if found:return self.voice_detail(token,found['id'])
   c=self._discussion(d,t) if kind=='discussion' else self._room(d,t['room'])
   if kind=='discussion' and t['round'] not in [1,2,3]:raise AgentError('三轮已经完成，请填写结果卡。',409)
   if kind=='homework' and (not c['homework_open'] or self._card(d,t['id'])['status']!='submitted'):raise AgentError('小组结果提交且教师发布汉语角任务后才能提交个人作业。',403)
   if d.execute('SELECT COUNT(*) FROM n_voices WHERE owner=?',(a['id'],)).fetchone()[0]>=60:raise AgentError('本次录音数量已达上限，请联系教师。',429)
  try:
   raw=base64.b64decode(data.get('wav',''),validate=True);maximum=600 if kind=='homework' else 120
   if len(raw)>maximum*32000+256:raise ValueError()
   with tempfile.TemporaryDirectory() as tmp:
    probe=Path(tmp)/'probe.wav';probe.write_bytes(raw)
    with wave.open(str(probe)) as w:
     if (w.getnchannels(),w.getsampwidth(),w.getframerate())!=(1,2,16000):raise ValueError()
     duration=w.getnframes()/16000
     if not .3<=duration<=maximum:raise ValueError()
  except Exception:raise AgentError('请提供0.3秒以上的16k单声道WAV；单条讨论最多120秒，个人作业最多600秒。')
  identity=secrets.token_urlsafe(18);file=identity+'.wav';path=self.audio/file;path.write_bytes(raw);path.chmod(0o600);transcript,source=self._recognize(path)
  try:
   with self.db() as d:
    d.execute('BEGIN IMMEDIATE');actor,_=self._student(d,token);latest=self._owned_team(d,actor,t['id']);self._discussion(d,latest) if kind=='discussion' else None
    duplicate=d.execute('SELECT id FROM n_voices WHERE owner=? AND client_id=?',(a['id'],client)).fetchone()
    if duplicate:path.unlink(missing_ok=True);return self.voice_detail(token,duplicate['id'])
    d.execute('INSERT INTO n_voices(id,team,owner,role,kind,round,file,duration,raw_transcript,created,client_id,asr_status) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',(identity,t['id'],a['id'],s['role'],kind,t['round'],file,duration,transcript,time.time(),client,source))
  except Exception:path.unlink(missing_ok=True);raise
  return self.voice_detail(token,identity)
 def voice_detail(self,token,identity):
  with self.db() as d:
   a,_=self._student(d,token);r=d.execute('SELECT * FROM n_voices WHERE id=? AND owner=?',(identity,a['id'])).fetchone()
   if not r:raise AgentError('录音不存在。',404)
   return {k:r[k] for k in ['id','team','owner','kind','round','duration','raw_transcript','transcript','confirmed','version','asr_status']}
 def confirm_voice(self,token,data):
  text=str(data.get('transcript','')).strip()
  if not 2<=len(text)<=6000:raise AgentError('请核对实际表达的文字，至少2字，最多6000字。')
  with self.db() as d:
   d.execute('BEGIN IMMEDIATE');a,s=self._student(d,token);r=d.execute('SELECT * FROM n_voices WHERE id=? AND owner=?',(data.get('id'),a['id'])).fetchone()
   if not r:raise AgentError('只能确认自己的录音。',403)
   t=self._owned_team(d,a,r['team']);c=self._discussion(d,t) if r['kind']=='discussion' else self._room(d,t['room'])
   if r['version']!=data.get('version'):raise AgentError('录音文字有新版本，请刷新后核对。',409)
   if r['kind']=='discussion' and self._card(d,t['id'])['status']=='submitted':raise AgentError('结果已提交，请教师重开后再修正课堂记录。',409)
   if r['kind']=='homework' and not c['homework_open']:raise AgentError('课后提交尚未开放。',403)
   d.execute('UPDATE n_voices SET transcript=?,confirmed=1,version=version+1 WHERE id=?',(text,r['id']))
   if r['kind']=='discussion' and r['confirmed'] and r['transcript']!=text:d.execute('UPDATE n_cards SET version=version+1,a_confirm=NULL,b_confirm=NULL WHERE team=?',(t['id'],))
   if r['kind']=='homework':d.execute('INSERT INTO n_homeworks(learner,team,voice,submitted) VALUES(?,?,?,?) ON CONFLICT(learner) DO UPDATE SET voice=excluded.voice,submitted=excluded.submitted',(a['id'],t['id'],r['id'],time.time()))
  return self.state(token)
 def ack_round(self,token,data):
  with self.db() as d:
   d.execute('BEGIN IMMEDIATE');a,_=self._student(d,token);t=self._owned_team(d,a,data.get('team'));self._discussion(d,t)
   if t['round']!=data.get('round'):raise AgentError('本轮已更新，请刷新后继续。',409)
   if t['round']>3:raise AgentError('三轮已完成。',409)
   roles={r[0] for r in d.execute('SELECT role FROM n_voices WHERE team=? AND round=? AND confirmed=1',(t['id'],t['round']))}
   if roles!={'A','B'}:raise AgentError('每轮双方都须发送至少一条已确认语音，并回应对方。',403)
   d.execute('INSERT OR IGNORE INTO n_ack VALUES(?,?,?)',(t['id'],t['round'],a['id']))
   if d.execute('SELECT COUNT(*) FROM n_ack WHERE team=? AND round=?',(t['id'],t['round'])).fetchone()[0]==2:d.execute('UPDATE n_teams SET round=round+1 WHERE id=?',(t['id'],))
  return self.state(token)
 def save_card(self,token,data):
  fields={k:str(data.get('data',{}).get(k,'')).strip() for k in ['outcome','result','reason']}
  if fields['outcome'] not in ['','agreement','partial','disagreement'] or any(len(v)>2000 for v in fields.values()):raise AgentError('结果类别或文本长度不正确。')
  request=self.pairing.clean(data.get('requestId'),80)
  with self.db() as d:
   d.execute('BEGIN IMMEDIATE');a,_=self._student(d,token);t=self._owned_team(d,a,data.get('team'));self._card_gate(d,t);card=self._card(d,t['id'])
   if d.execute('SELECT 1 FROM n_card_edits WHERE team=? AND request_id=? AND learner=?',(t['id'],request,a['id'])).fetchone():return {'card':card}
   if card['status']=='submitted':raise AgentError('已经提交，教师重开后才能修改。',409)
   if card['version']!=data.get('version'):raise CardConflict(card)
   d.execute('UPDATE n_cards SET version=version+1,data=?,a_confirm=NULL,b_confirm=NULL,updated=? WHERE team=?',(json.dumps(fields,ensure_ascii=False),time.time(),t['id']));d.execute('INSERT INTO n_card_edits VALUES(?,?,?,?)',(t['id'],request,a['id'],card['version']+1));return {'card':self._card(d,t['id'])}
 def _valid_card(self,card):
  f=card['data']
  if f['outcome'] not in ['agreement','partial','disagreement'] or len(f['result'])<8 or len(f['reason'])<8:raise AgentError('请选择结果类别，并用自己的中文写清结果或分歧及具体理由（各至少8字）。')
  if f['reason'].strip('。！! ') in ['我们都同意','我们同意','我们不同意','双方同意','没有什么原因']:raise AgentError('请解释具体理由，不要只写同意或不同意。')
 def confirm_card(self,token,data,submit=False):
  with self.db() as d:
   d.execute('BEGIN IMMEDIATE');a,_=self._student(d,token);t=self._owned_team(d,a,data.get('team'));self._card_gate(d,t);card=self._card(d,t['id'])
   if card['status']=='submitted':return {'card':card}
   if card['version']!=data.get('version'):raise CardConflict(card)
   self._valid_card(card)
   if submit:
    if card['a_confirm']!=card['version'] or card['b_confirm']!=card['version']:raise AgentError('A、B都需要分别确认最新版本。',403)
    d.execute("UPDATE n_cards SET status='submitted',submitted=? WHERE team=?",(time.time(),t['id']))
   else:d.execute('UPDATE n_cards SET '+('a_confirm' if a['id']==t['a'] else 'b_confirm')+'=? WHERE team=?',(card['version'],t['id']))
   return {'card':self._card(d,t['id'])}
 def media(self,token,identity,teacher=False):
  if teacher:self.admin(token)
  with self.db() as d:
   r=d.execute('SELECT * FROM n_voices WHERE id=?',(identity,)).fetchone()
   if not r:raise AgentError('音频不存在。',404)
   if not teacher:
    a,_=self._student(d,token)
    if a['id']!=r['owner']:
     t=self._owned_team(d,a,r['team'])
     if r['kind']!='discussion' or not r['confirmed']:raise AgentError('没有权限收听这条音频。',403)
   return self.audio/r['file']
 def project(self,token,data):
  self.admin(token)
  if data.get('confirmed') is not True:raise AgentError('请教师先确认正文适合匿名展示。',403)
  with self.db() as d:
   t=d.execute('SELECT * FROM n_teams WHERE id=?',(data.get('team'),)).fetchone()
   if not t:raise AgentError('小组不存在。',404)
   if d.execute('SELECT COUNT(*) FROM n_students WHERE learner IN (?,?) AND share_consent=1',(t['a'],t['b'])).fetchone()[0]!=2:raise AgentError('双方都同意课堂展示后才能投屏。',403)
   card=self._card(d,t['id'])
   if card['status']!='submitted':raise AgentError('请选择已提交结果卡。',403)
   return {'code':t['code'],'a_label':'A方学生','b_label':'B方学生','card':card}
