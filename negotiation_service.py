"""Teacher-led A/B inquiry, authenticated voice messages and versioned joint outcomes.
Reuses classroom identities, private SQLite, the existing local Agents and offline ASR.
"""
from pathlib import Path
import base64,json,re,secrets,sqlite3,subprocess,sys,tempfile,time,wave
from agent_service import AgentError
from fixed_inquiry_service import FixedInquiryStore
import scoring

class CardConflict(AgentError):
 def __init__(self,card):super().__init__('已有新版本；你的草稿仍保留，请比对合并后再保存。',409);self.card=card

class NegotiationService:
 def __init__(self,root,pairing,agents):
  self.root=Path(root);self.pairing=pairing;self.agents=agents;self.audio=self.root/'private_assets/negotiation/audio';self.audio.mkdir(parents=True,exist_ok=True);self.audio.chmod(0o700)
  with self.db() as d:d.executescript('''
CREATE TABLE IF NOT EXISTS n_rooms(room TEXT PRIMARY KEY,selection_open INTEGER DEFAULT 1,limit_a INTEGER DEFAULT 10,limit_b INTEGER DEFAULT 10,discussion_open INTEGER DEFAULT 0,paused INTEGER DEFAULT 0,card_open INTEGER DEFAULT 0,homework_open INTEGER DEFAULT 0,homework_seconds INTEGER DEFAULT 180,counter INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS n_students(learner TEXT PRIMARY KEY,room TEXT NOT NULL,watched INTEGER DEFAULT 0,role TEXT,done INTEGER DEFAULT 0,agent_sid TEXT,agent_token TEXT,share_consent INTEGER DEFAULT 0,joined REAL);
CREATE TABLE IF NOT EXISTS n_teams(id TEXT PRIMARY KEY,room TEXT NOT NULL,code TEXT NOT NULL,a TEXT NOT NULL,b TEXT NOT NULL,active INTEGER DEFAULT 1,round INTEGER DEFAULT 1,submit_allowed INTEGER DEFAULT 1,created REAL NOT NULL);
CREATE UNIQUE INDEX IF NOT EXISTS n_one_a ON n_teams(a) WHERE active=1;
CREATE UNIQUE INDEX IF NOT EXISTS n_one_b ON n_teams(b) WHERE active=1;
CREATE TABLE IF NOT EXISTS n_ack(team TEXT,round INTEGER,learner TEXT,PRIMARY KEY(team,round,learner));
CREATE TABLE IF NOT EXISTS n_voices(id TEXT PRIMARY KEY,team TEXT,owner TEXT NOT NULL,role TEXT,kind TEXT NOT NULL,round INTEGER,file TEXT NOT NULL,duration REAL NOT NULL,raw_transcript TEXT NOT NULL,transcript TEXT DEFAULT '',confirmed INTEGER DEFAULT 0,version INTEGER DEFAULT 0,created REAL NOT NULL,client_id TEXT NOT NULL,asr_status TEXT,score TEXT,UNIQUE(owner,client_id));
CREATE TABLE IF NOT EXISTS n_cards(team TEXT PRIMARY KEY,version INTEGER DEFAULT 0,data TEXT NOT NULL DEFAULT '{"outcome":"","result":"","reason":""}',a_confirm INTEGER,b_confirm INTEGER,status TEXT DEFAULT 'draft',submitted REAL,comment TEXT DEFAULT '',updated REAL);
CREATE TABLE IF NOT EXISTS n_card_edits(team TEXT,request_id TEXT,learner TEXT,version INTEGER,PRIMARY KEY(team,request_id));
CREATE TABLE IF NOT EXISTS n_homeworks(learner TEXT PRIMARY KEY,team TEXT,voice TEXT,submitted REAL,feedback TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS n_audit(id INTEGER PRIMARY KEY,room TEXT,action TEXT,details TEXT,created REAL);
''')
  for col,ddl in [('quick_mode','INTEGER DEFAULT 0'),('bypass_certificate','INTEGER DEFAULT 0'),('prep_seconds','INTEGER DEFAULT 90'),('speak_seconds','INTEGER DEFAULT 30'),('preset_students','INTEGER DEFAULT 0'),('auto_role','INTEGER DEFAULT 0')]:
   try:
    with self.db() as _m:_m.execute('ALTER TABLE n_rooms ADD COLUMN '+col+' '+ddl)
   except sqlite3.OperationalError:pass
  try:
   with self.db() as _m:_m.execute('ALTER TABLE n_teams ADD COLUMN prep_started REAL DEFAULT 0')
  except sqlite3.OperationalError:pass
  try:
   with self.db() as _m:_m.execute('ALTER TABLE n_students ADD COLUMN joined REAL')
  except sqlite3.OperationalError:pass
  with self.db() as _m:_m.executescript('CREATE TABLE IF NOT EXISTS n_prep(team TEXT,learner TEXT,PRIMARY KEY(team,learner));')
  try:
   with self.db() as _m:_m.execute('ALTER TABLE n_voices ADD COLUMN score TEXT')
  except sqlite3.OperationalError:pass
  self.fixed=FixedInquiryStore(self.root,self.db)
 def db(self):return self.pairing.db()
 def admin(self,token):self.agents.require_admin(token)
 def _student(self,d,token):
  a=self.pairing.actor(d,token);room=self._room(d,a['room']);row=d.execute('SELECT * FROM n_students WHERE learner=?',(a['id'],)).fetchone()
  if not row:d.execute('INSERT INTO n_students(learner,room,joined) VALUES(?,?,?)',(a['id'],a['room'],time.time()));row=d.execute('SELECT * FROM n_students WHERE learner=?',(a['id'],)).fetchone()
  s=dict(row)
  if s['room']!=a['room']:
   if s['role']:raise AgentError('已确认身份，请由教师调整课堂归属。',409)
   d.execute('UPDATE n_students SET room=? WHERE learner=?',(a['room'],a['id']));s['room']=a['room']
  if room['quick_mode'] and not s['watched']:
   d.execute('UPDATE n_students SET watched=1,video_revision=? WHERE learner=?',(self.fixed.revision,a['id']));s['watched']=1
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

 @staticmethod
 def _normalize(data):
  """Accept any PCM16 WAV (mono/stereo, any rate); mix down and resample to 16k mono."""
  import io,wave
  with wave.open(io.BytesIO(data)) as w:
   ch,sw,rate,length=w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getnframes()
   if sw!=2 or ch<1 or ch>2 or rate<8000:raise ValueError('unsupported wav')
   frames=w.readframes(length)
  try:
   import numpy as np
   a=np.frombuffer(frames,dtype='<i2').astype(np.float32)
   if ch==2:a=(a[0::2]+a[1::2])/2
   if rate!=16000:
    n=max(1,int(round(len(a)*16000/rate)));a=np.interp(np.linspace(0,len(a)-1,n),np.arange(len(a)),a)
   samples=np.clip(np.round(a),-32768,32767).astype('<i2')
   pcm=samples.tobytes();total=int(samples.size)
  except ImportError:
   import array
   v=array.array('h');v.frombytes(frames)
   if ch==2:mono=array.array('h',[(v[i]+v[i+1])//2 for i in range(0,len(v)-1,2)])
   else:mono=v
   total=max(1,int(round(len(mono)*16000/rate))) if rate!=16000 else len(mono)
   step=len(mono)/total if rate!=16000 else 1
   out=array.array('h',[max(-32768,min(32767,int(mono[min(len(mono)-1,int(i*step))]))) for i in range(total)])
   pcm=out.tobytes()
  out=io.BytesIO()
  with wave.open(out,'wb') as ww:
   ww.setnchannels(1);ww.setsampwidth(2);ww.setframerate(16000);ww.writeframes(pcm)
  return out.getvalue(),total/16000

 @staticmethod
 def _thresholds(c):return {'minPerCharacter':1,'minTotal':2} if c['quick_mode'] else {'minPerCharacter':2,'minTotal':3}
 @staticmethod
 def _seat_number(label):
  m=re.match(r'\s*(\d+)',str(label or ''))
  return int(m.group(1)) if m else None
 @staticmethod
 def _auto_role(label):
  n=NegotiationService._seat_number(label)
  return ('A' if n%2 else 'B') if n else ''
 def _private_clues(self,s,minimum=None):return self.fixed.clues(s['learner'],minimum)
 @staticmethod
 def _score(raw):
  try:return json.loads(raw) if raw else None
  except Exception:return None
 def _voices(self,d,t,owner=None):
  rows=d.execute('SELECT * FROM n_voices WHERE team=? AND kind=\'discussion\' AND (confirmed=1 OR owner=?) ORDER BY created,id',(t['id'],owner or '')).fetchall()
  return [{**{k:r[k] for k in ['id','owner','role','round','duration','raw_transcript','transcript','confirmed','version','created','asr_status']},'score':self._score(r['score'])} for r in rows]
 def state(self,token):
  with self.db() as d:
   a,s=self._student(d,token);c=self._room(d,s['room']);counts={r: d.execute('SELECT COUNT(*) FROM n_students WHERE room=? AND role=?',(s['room'],r)).fetchone()[0] for r in ['A','B']};t=self._team(d,a['id'])
   if s['done'] and s['role'] and not t:
    self._pair_student(d,s['room'],a['id']);c=self._room(d,s['room']);t=self._team(d,a['id'])
   out={'learner':{'id':a['id'],'label':a['label'],'passed':bool(a['passed'])},'student':{**{k:s[k] for k in ['room','role','watched','done','share_consent']},'auto_role_assigned':bool(c['auto_role'] and s['role']),'auto_role_source':('odd' if self._auto_role(a['label'])=='A' else 'even') if self._auto_role(a['label']) else ''},'control':c,'counts':counts,'clues':self._private_clues(s),'inquiry':{**self.fixed.progress(a['id'],self._thresholds(c)['minTotal']),'thresholds':self._thresholds(c)},'team':None,'messages':[],'card':None,'homework':None,'now':time.time()}
   if t:
    if c['discussion_open'] and not t['prep_started']:
     started=time.time();d.execute('UPDATE n_teams SET prep_started=? WHERE id=?',(started,t['id']));t['prep_started']=started
    t['a_label']=d.execute('SELECT label FROM learners WHERE id=?',(t['a'],)).fetchone()[0];t['b_label']=d.execute('SELECT label FROM learners WHERE id=?',(t['b'],)).fetchone()[0];t['both_done']=self._ready(d,t);t['acks']=[r[0] for r in d.execute('SELECT learner FROM n_ack WHERE team=? AND round=?',(t['id'],t['round']))];t['quick']=bool(c['quick_mode']);t['prep']=[r[0] for r in d.execute('SELECT learner FROM n_prep WHERE team=?',(t['id'],))];t['prep_started']=t['prep_started'] or 0;t['peer_clues']=self._private_clues(dict(d.execute('SELECT * FROM n_students WHERE learner=?',(t['b'] if a['id']==t['a'] else t['a'],)).fetchone()),self._thresholds(c)['minTotal']) if c['quick_mode'] else [];t['peer_ready']=bool(c['quick_mode'] and t['prep']);out['team']=t
    out['messages']=self._voices(d,t,a['id']);out['card']=self._card(d,t['id']) if t['round']==4 else None
   h=d.execute('SELECT h.*,v.duration,v.raw_transcript,v.transcript,v.asr_status,v.score AS vscore FROM n_homeworks h JOIN n_voices v ON v.id=h.voice WHERE h.learner=?',(a['id'],)).fetchone()
   if h:hw=dict(h);hw['score']=self._score(hw.pop('vscore',None));out['homework']=hw
   else:out['homework']=None
   return out
 def video(self,token,data):
  with self.db() as d:
   a,s=self._student(d,token);c=self._room(d,s['room'])
   if not (a['passed'] or c['bypass_certificate']):raise AgentError('请先独立完成三关并领取家庭调解员资格证。',403)
   if data.get('completed') is not True:raise AgentError('请先观看视频或完整阅读对白。')
   d.execute('UPDATE n_students SET watched=1,video_revision=? WHERE learner=?',(self.fixed.revision,a['id']))
  return self.state(token)
 def choose_role(self,token,data):
  role=data.get('role')
  with self.db() as d:
   d.execute('BEGIN IMMEDIATE');a,s=self._student(d,token);c=self._room(d,s['room'])
   if c['auto_role'] and not s['role']:
    role=self._auto_role(a['label']) or role
   if role not in ['A','B']:raise AgentError('请选择A或B。')
   if not (a['passed'] or c['bypass_certificate'] or c['quick_mode']) or not s['watched']:raise AgentError('请先获得资格证并观看情境视频。',403)
   if s['role'] and s['role']!=role:raise AgentError('身份已确认，需要更改请联系教师。',409)
   if not s['role']:
    if not c['selection_open']:raise AgentError('教师尚未开放身份选择。',403)
    used=d.execute('SELECT COUNT(*) FROM n_students WHERE room=? AND role=?',(s['room'],role)).fetchone()[0]
    if used>=c['limit_a' if role=='A' else 'limit_b']:raise AgentError('这个身份已满额，请选择另一方或联系教师。',409)
    d.execute('UPDATE n_students SET role=? WHERE learner=?',(role,a['id']))
  return self.state(token)
 def bind_agent(self,token):raise AgentError('本章已改为固定人物问答，不再使用实时Agent。',410)
 def guard_agent(self,token,role=None):
  session=self.agents.session(token);scope=json.loads(session['scope'])
  if scope.get('workflow'):raise AgentError('本章实时Agent已停用，请使用固定人物问答。',410)
  if not scope.get('trusted_teacher_preview'):raise AgentError('旧版调查已归档。',403)
 def inquiry_start(self,token,data):
  with self.db() as d:
   a,s=self._student(d,token);c=self._room(d,s['room'])
   if not (a['passed'] or c['bypass_certificate'] or c['quick_mode']) or not s['watched']:raise AgentError('请先领取资格证并观看新情境视频。',403)
  return self.fixed.begin(a['id'],data)
 def inquiry_complete(self,token,data):
  with self.db() as d:
   a,s=self._student(d,token);c=self._room(d,s['room'])
   if not (a['passed'] or c['bypass_certificate'] or c['quick_mode']) or not s['watched']:raise AgentError('请先观看情境视频。',403)
  self.fixed.complete(a['id'],data);return self.state(token)
 def finish_inquiry(self,token):
  with self.db() as d:
   a,s=self._student(d,token);c=self._room(d,s['room'])
   th=self._thresholds(c)
   if not (a['passed'] or c['bypass_certificate'] or c['quick_mode']) or not s['watched'] or not self.fixed.progress(a['id'],th['minTotal'])['ready']:raise AgentError(('请先采访满两条线索（妈妈、小雨各至少一条）。' if th['minTotal']==2 else '请先采访满三条线索，再完成调查。'),403)
   d.execute('UPDATE n_students SET done=1,inquiry_revision=? WHERE learner=?',(self.fixed.revision,a['id']))
   self._pair_student(d,s['room'],a['id'])
  return self.state(token)
 def consent(self,token,value):
  with self.db() as d:a,s=self._student(d,token);d.execute('UPDATE n_students SET share_consent=? WHERE learner=?',(int(value is True),a['id']))
  return {'saved':True}
 def _new_team(self,d,room,a,b):
  for identity,role in [(a,'A'),(b,'B')]:
   s=d.execute('SELECT role,room FROM n_students WHERE learner=?',(identity,)).fetchone()
   if not s or s['role']!=role or s['room']!=room or self._team(d,identity):raise AgentError('请选择同班未配对的一名A和一名B。',409)
  c=self._room(d,room);number=c['counter']+1;d.execute('UPDATE n_rooms SET counter=? WHERE room=?',(number,room));tid=secrets.token_urlsafe(18);d.execute('INSERT INTO n_teams(id,room,code,a,b,created) VALUES(?,?,?,?,?,?)',(tid,room,f'第{number}组',a,b,time.time()));return tid
 def _ensure_role(self,d,room,identity,role):
  row=d.execute('SELECT role FROM n_students WHERE learner=?',(identity,)).fetchone()
  if not row:d.execute('INSERT INTO n_students(learner,room,role,joined) VALUES(?,?,?,?)',(identity,room,role,time.time()))
  elif not row['role']:d.execute('UPDATE n_students SET role=? WHERE learner=?',(role,identity))
 def _pair_student(self,d,room,identity):
  me=d.execute('SELECT s.role,s.done,l.label FROM n_students s JOIN learners l ON l.id=s.learner WHERE s.learner=? AND l.room=?',(identity,room)).fetchone()
  if not me or not me['done'] or self._team(d,identity):return False
  myrole=me['role'] or self._auto_role(me['label'])
  if myrole not in ('A','B'):return False
  mynum=self._seat_number(me['label'])
  if not mynum:return False
  # 固定邻号配对：奇数配 n+1，偶数配 n-1；邻号不在或不可用就等待，绝不跳号。
  wantnum=mynum+1 if mynum%2 else mynum-1
  want='B' if mynum%2 else 'A'
  self._ensure_role(d,room,identity,myrole)
  d.execute('UPDATE n_students SET role=role WHERE learner=?',(identity,))
  if self._team(d,identity):return False
  rows=d.execute('SELECT l.id,l.label,s.role FROM learners l LEFT JOIN n_students s ON s.learner=l.id WHERE l.room=? AND l.id!=? AND NOT EXISTS(SELECT 1 FROM n_teams t WHERE t.active=1 AND (t.a=l.id OR t.b=l.id))',(room,identity)).fetchall()
  pick=None
  for r in rows:
   if self._seat_number(r['label'])!=wantnum:continue
   role=r['role'] or self._auto_role(r['label'])
   if role!=want:continue
   pick=r['id'];break
  if not pick:return False
  self._ensure_role(d,room,pick,want)
  try:self._new_team(d,room,identity,pick) if myrole=='A' else self._new_team(d,room,pick,identity)
  except AgentError:return False
  return True
 def _auto_pair(self,d,room):
  rows=d.execute('SELECT l.id,l.label,s.role,s.done FROM learners l LEFT JOIN n_students s ON s.learner=l.id WHERE l.room=? AND NOT EXISTS(SELECT 1 FROM n_teams t WHERE t.active=1 AND (t.a=l.id OR t.b=l.id))',(room,)).fetchall()
  bynum={}
  for r in rows:
   n=self._seat_number(r['label'])
   if not n:continue
   role=r['role'] or self._auto_role(r['label'])
   if role not in ('A','B'):continue
   bynum.setdefault(n,[]).append((r['id'],role))
  # 只配固定组：1-2、3-4 …… 29-30。缺号或已被占用的一律跳过，不跨号凑对。
  for n in sorted(bynum):
   if n%2==0:continue
   a=next((i for i,role in bynum.get(n,[]) if role=='A' and not self._team(d,i)),None)
   b=next((i for i,role in bynum.get(n+1,[]) if role=='B' and not self._team(d,i)),None)
   if not a or not b:continue
   self._ensure_role(d,room,a,'A');self._ensure_role(d,room,b,'B')
   try:self._new_team(d,room,a,b)
   except AgentError:continue
 def teacher_state(self,token,room):
  self.admin(token);room=self.pairing.clean(room).upper()
  with self.db() as d:
   c=self._room(d,room);students=[dict(r) for r in d.execute('SELECT l.id,l.label,l.passed,COALESCE(s.watched,0) watched,s.role,COALESCE(s.done,0) done,COALESCE(s.share_consent,0) share_consent FROM learners l LEFT JOIN n_students s ON s.learner=l.id WHERE l.room=? ORDER BY CASE WHEN CAST(l.label AS INTEGER)>0 THEN CAST(l.label AS INTEGER) ELSE 99999 END, COALESCE(s.joined,l.updated)',(room,))];teams=[]
   for row in d.execute('SELECT * FROM n_teams WHERE room=? ORDER BY created',(room,)):
    t=dict(row);t['card']=self._card(d,t['id']);t['messages']=self._voices(d,t);t['both_done']=self._ready(d,t);t['acks']=[r[0] for r in d.execute('SELECT learner FROM n_ack WHERE team=? AND round=?',(t['id'],t['round']))];teams.append(t)
   homework=[dict(r) for r in d.execute('SELECT h.*,v.duration,v.transcript,l.label FROM n_homeworks h JOIN n_voices v ON v.id=h.voice JOIN learners l ON l.id=h.learner WHERE l.room=?',(room,))]
   for student in students:student['inquiry']=self.fixed.progress(student['id']);student['clues']=self.fixed.clues(student['id'])
   return {'control':c,'students':students,'teams':teams,'homeworks':homework}
 def teacher_action(self,token,data):
  self.admin(token);room=self.pairing.clean(data.get('room')).upper();action=data.get('action')
  with self.db() as d:
   d.execute('BEGIN IMMEDIATE');c=self._room(d,room)
   if action=='control':
    allowed=['selection_open','discussion_open','paused','card_open','homework_open','homework_seconds','limit_a','limit_b','quick_mode','bypass_certificate','preset_students','auto_role','prep_seconds','speak_seconds']
    for key in allowed:
     if key not in data:continue
     value=int(data[key]);minimum,maximum=(30,600) if key=='homework_seconds' else (10,600) if key in ('prep_seconds','speak_seconds') else (0,100) if key.startswith('limit_') else (0,1)
     if not minimum<=value<=maximum:raise AgentError('课堂设置数值不在范围内。')
     if key.startswith('limit_') and value<d.execute('SELECT COUNT(*) FROM n_students WHERE room=? AND role=?',(room,key[-1].upper())).fetchone()[0]:raise AgentError('名额不能少于已选择该身份的人数。',409)
     d.execute('UPDATE n_rooms SET '+key+'=? WHERE room=?',(value,room))
     if key=='discussion_open' and value==1:d.execute('UPDATE n_teams SET prep_started=CASE WHEN prep_started IS NULL OR prep_started=0 THEN ? ELSE prep_started END WHERE room=?',(time.time(),room))
   elif action=='auto_pair':self._auto_pair(d,room)
   elif action=='pair':self._new_team(d,room,data.get('a'),data.get('b'))
   elif action in ['unpair','submit_permission','reopen_card','comment']:
    t=d.execute('SELECT * FROM n_teams WHERE id=? AND room=?',(data.get('team'),room)).fetchone()
    if not t:raise AgentError('小组不存在。',404)
    if action=='unpair':d.execute('UPDATE n_teams SET active=0 WHERE id=?',(t['id'],))
    elif action=='submit_permission':d.execute('UPDATE n_teams SET submit_allowed=? WHERE id=?',(int(data.get('allowed') is True),t['id']))
    elif action=='comment':self._card(d,t['id']);d.execute('UPDATE n_cards SET comment=? WHERE team=?',(str(data.get('comment',''))[:1000],t['id']))
    else:self._card(d,t['id']);d.execute("UPDATE n_cards SET version=version+1,a_confirm=NULL,b_confirm=NULL,status='draft',submitted=NULL WHERE team=?",(t['id'],))
   elif action=='new_class':
    # 新建一堂课：生成新邀请码，可带快速模式等默认开关；新班不带任何旧学生数据。
    alphabet='ABCDEFGHJKLMNPQRSTUVWXYZ23456789'
    existing={r[0] for r in d.execute('SELECT room FROM n_rooms')}
    while True:
     code=''.join(secrets.choice(alphabet) for _ in range(6))
     if code not in existing:break
    # 快速模式只控制节奏（跳过视频/资格证、面对面讨论）；预置名单与奇偶分立场均默认关闭，由教师在工作台单独开启。
    d.execute('INSERT INTO n_rooms(room,quick_mode,preset_students,auto_role,bypass_certificate,limit_a,limit_b,counter) VALUES(?,?,?,?,?,?,?,0)',(code,1 if int(data.get('quick_mode',0)) else 0,int(data.get('preset_students',0)),int(data.get('auto_role',0)),int(data.get('bypass_certificate',0)),10,10))
    room=code
    d.execute('INSERT INTO n_audit(room,action,details,created) VALUES(?,?,?,?)',(room,action,json.dumps({k:v for k,v in data.items() if k!='password'},ensure_ascii=False),time.time()))
    return {'room':code,'control':self._room(d,code)}
   elif action=='reset_class':
    # 清空本班全部进度：学生、配对、线索、录音、作业一并移除；审计日志保留。
    learner_ids=[r[0] for r in d.execute('SELECT id FROM learners WHERE room=?',(room,))]
    if learner_ids:
     q=','.join('?'*len(learner_ids))
     for v in d.execute(f'SELECT file FROM n_voices WHERE owner IN ({q})',learner_ids).fetchall():
      try:(self.audio/v['file']).unlink(missing_ok=True)
      except Exception:pass
     d.execute(f'DELETE FROM n_voices WHERE owner IN ({q})',learner_ids)
     d.execute(f'DELETE FROM n_homeworks WHERE learner IN ({q})',learner_ids)
     d.execute(f'DELETE FROM n_fixed_attempts WHERE learner IN ({q})',learner_ids)
     d.execute(f'DELETE FROM n_fixed_answers WHERE learner IN ({q})',learner_ids)
    team_ids=[r[0] for r in d.execute('SELECT id FROM n_teams WHERE room=?',(room,))]
    if team_ids:
     tq=','.join('?'*len(team_ids))
     for tbl in ('n_card_edits','n_cards','n_ack','n_prep'):
      d.execute(f'DELETE FROM {tbl} WHERE team IN ({tq})',team_ids)
    d.execute('DELETE FROM n_teams WHERE room=?',(room,))
    d.execute('DELETE FROM n_students WHERE room=?',(room,))
    d.execute('DELETE FROM learners WHERE room=?',(room,))
    d.execute('UPDATE n_rooms SET counter=0 WHERE room=?',(room,))
   elif action=='reset_student':
    identity=data.get('learner')
    if not d.execute('SELECT 1 FROM learners WHERE id=? AND room=?',(identity,room)).fetchone():raise AgentError('学生不属于当前课堂。',403)
    for t in d.execute('SELECT id FROM n_teams WHERE room=? AND active=1 AND (a=? OR b=?)',(room,identity,identity)).fetchall():d.execute('UPDATE n_teams SET active=0 WHERE id=?',(t['id'],))
    for v in d.execute('SELECT file FROM n_voices WHERE owner=?',(identity,)).fetchall():
     try:(self.audio/v['file']).unlink(missing_ok=True)
     except Exception:pass
    d.execute('DELETE FROM n_voices WHERE owner=?',(identity,))
    d.execute('DELETE FROM n_homeworks WHERE learner=?',(identity,))
    d.execute('DELETE FROM n_ack WHERE learner=?',(identity,))
    d.execute('DELETE FROM n_prep WHERE learner=?',(identity,))
    d.execute('DELETE FROM n_fixed_attempts WHERE learner=?',(identity,))
    d.execute('DELETE FROM n_fixed_answers WHERE learner=?',(identity,))
    d.execute('UPDATE learners SET passed=0,solved=0,updated=? WHERE id=?',(time.time(),identity))
    d.execute('DELETE FROM n_students WHERE learner=?',(identity,))
   elif action=='role':
    identity=data.get('learner');role=data.get('role');s=d.execute('SELECT s.*,l.passed FROM n_students s JOIN learners l ON l.id=s.learner WHERE s.learner=? AND s.room=?',(identity,room)).fetchone()
    if not s or not (s['passed'] or c['quick_mode']) or not s['watched'] or role not in ['A','B',None]:raise AgentError('学生须已通关并观看视频，身份只能为A、B或取消。')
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
  candidates=[sys.executable,
   str(self.root/'private_assets/runtime/speech-env/Scripts/python.exe'),
   str(self.root/'private_assets/runtime/speech-env/bin/python')]
  executable=next((p for p in candidates if p and Path(p).exists()),'')
  if not executable:return '', 'manual-required'
  if not self.agents.asr_slots.acquire(timeout=1):return '', 'manual-required'
  try:
   r=subprocess.run([executable,str(self.root/'scripts/transcribe-local.py'),str(path)],capture_output=True,text=True,check=True,timeout=30);return str(json.loads(r.stdout)['text']), 'local-sensevoice'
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
   raw0=base64.b64decode(data.get('wav',''),validate=True);maximum=600 if kind=='homework' else 120
   if len(raw0)>20000000:raise ValueError()
   raw,duration=self._normalize(raw0)
   if not .3<=duration<=maximum:raise ValueError()
  except Exception:raise AgentError('录音读不出来或长度不合适：请用正常麦克风重新录一段（3秒以上）；讨论单条最多120秒，个人作业最多600秒。')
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
   return {**{k:r[k] for k in ['id','team','owner','kind','round','duration','raw_transcript','transcript','confirmed','version','asr_status']},'score':self._score(r['score'])}
 def message(self,token,data):
  text=str(data.get('text','')).strip()
  if not 2<=len(text)<=2000:raise AgentError('请写至少2个字，最多2000字。',400)
  with self.db() as d:
   d.execute('BEGIN IMMEDIATE');a,s=self._student(d,token);t=self._owned_team(d,a,data.get('team'));c=self._discussion(d,t)
   if t['round'] not in [1,2,3]:raise AgentError('三轮已经完成，请填写结果卡。',409)
   if d.execute('SELECT COUNT(*) FROM n_voices WHERE owner=?',(a['id'],)).fetchone()[0]>=60:raise AgentError('本次发言数量已达上限，请联系教师。',429)
   identity=secrets.token_urlsafe(18)
   d.execute('INSERT INTO n_voices(id,team,owner,role,kind,round,file,duration,raw_transcript,transcript,confirmed,version,created,client_id,asr_status) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',(identity,t['id'],a['id'],s['role'],'discussion',t['round'],'',0,'',text,1,1,time.time(),secrets.token_urlsafe(18),'text'))
  return self.state(token)
 def observer_score(self,data):
  text=str(data.get('transcript','')).strip()
  try:duration=float(data.get('duration') or 0)
  except (TypeError,ValueError):duration=0
  if not 2<=len(text)<=6000:raise AgentError('请先核对或填写你的中文表达，至少2字。',400)
  if not .3<=duration<=600:raise AgentError('录音时长无效，请重新录制。',400)
  return {'score':scoring.score_voice('observer',0,text,duration)}
 def asr(self,token,data):
  with self.db() as d:
   self._student(d,token)
  try:
   raw0=base64.b64decode(data.get('wav',''),validate=True)
   if len(raw0)>20000000:raise ValueError()
   raw,duration=self._normalize(raw0)
   if not .3<=duration<=600:raise ValueError()
   with tempfile.TemporaryDirectory() as tmp:
    probe=Path(tmp)/'probe.wav';probe.write_bytes(raw)
    transcript,source=self._recognize(probe)
   return {'text':transcript,'asr_status':source,'duration':duration}
  except AgentError:raise
  except Exception:raise AgentError('录音读不出来或长度不合适：请重新录一段（3秒以上，最多10分钟）。',400)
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
   score=scoring.score_voice(r['kind'],r['round'],text,r['duration'])
   d.execute('UPDATE n_voices SET transcript=?,confirmed=1,version=version+1,score=? WHERE id=?',(text,json.dumps(score,ensure_ascii=False),r['id']))
   if r['kind']=='discussion' and r['confirmed'] and r['transcript']!=text:d.execute('UPDATE n_cards SET version=version+1,a_confirm=NULL,b_confirm=NULL WHERE team=?',(t['id'],))
   if r['kind']=='homework':d.execute('INSERT INTO n_homeworks(learner,team,voice,submitted) VALUES(?,?,?,?) ON CONFLICT(learner) DO UPDATE SET voice=excluded.voice,submitted=excluded.submitted',(a['id'],t['id'],r['id'],time.time()))
  return self.state(token)
 def ack_round(self,token,data):
  with self.db() as d:
   d.execute('BEGIN IMMEDIATE');a,_=self._student(d,token);t=self._owned_team(d,a,data.get('team'));c=self._discussion(d,t)
   if t['round']!=data.get('round'):raise AgentError('本轮已更新，请刷新后继续。',409)
   if t['round']>3:raise AgentError('三轮已完成。',409)
   roles={r[0] for r in d.execute('SELECT role FROM n_voices WHERE team=? AND round=? AND confirmed=1',(t['id'],t['round']))}
   if roles!={'A','B'} and not c['quick_mode']:raise AgentError('每轮双方都须发送至少一条已确认发言，并回应对方。',403)
   d.execute('INSERT OR IGNORE INTO n_ack VALUES(?,?,?)',(t['id'],t['round'],a['id']))
   if d.execute('SELECT COUNT(*) FROM n_ack WHERE team=? AND round=?',(t['id'],t['round'])).fetchone()[0]==2:
    c=self._room(d,t['room'])
    d.execute('UPDATE n_teams SET round=? WHERE id=?',(4 if c['quick_mode'] else t['round']+1,t['id']))
  return self.state(token)
 def prep_ready(self,token,data):
  with self.db() as d:
   d.execute('BEGIN IMMEDIATE');a,_=self._student(d,token);t=self._owned_team(d,a,data.get('team'));self._discussion(d,t)
   d.execute('INSERT OR IGNORE INTO n_prep VALUES(?,?)',(t['id'],a['id']))
  return self.state(token)
 def preset_roster(self,room):
  with self.db() as d:
   c=self._room(d,self.pairing.clean(room).upper())
  return {'enabled':bool(c['preset_students']),'quick_mode':bool(c['quick_mode']),'bypass_certificate':bool(c['bypass_certificate']),'auto_role':bool(c['auto_role']),'items':[{'id':f'preset-{n}','name':str(n),'studentNumber':str(n),'label':f'{n} {n}'} for n in range(1,31)]}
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
