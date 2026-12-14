"""Shared classroom pairing. Local lesson progress is synced per authenticated learner.
This is a classroom prototype, not exam anti-cheating or verified school identity.
"""
from contextlib import contextmanager
from pathlib import Path
import hashlib,json,re,secrets,sqlite3,time
from agent_service import AgentError

class PairingService:
 def __init__(self,root):
  self.root=Path(root);private=self.root/'private_assets/classroom';private.mkdir(parents=True,exist_ok=True);private.chmod(0o700);self.path=private/'pairing.sqlite'
  # Read assessment identifiers from the existing game instead of duplicating its question content.
  source=(self.root/'app/game-content.js').read_text(encoding='utf-8')
  self.version=int(re.search(r'GAME_VERSION=(\d+)',source)[1]);self.tasks=re.findall(r"\{id:'([msd]\d+)'",source)
  if len(self.tasks)!=10:raise RuntimeError('Review assessment identifiers changed; review the sync adapter.')
  with self.db() as db:
   db.executescript('''CREATE TABLE IF NOT EXISTS learners(id TEXT PRIMARY KEY,token_hash TEXT NOT NULL,label TEXT NOT NULL,room TEXT NOT NULL,passed INTEGER NOT NULL DEFAULT 0,solved INTEGER NOT NULL DEFAULT 0,updated REAL NOT NULL);
CREATE TABLE IF NOT EXISTS teams(id TEXT PRIMARY KEY,room TEXT NOT NULL,code TEXT NOT NULL,invited TEXT UNIQUE,story TEXT NOT NULL DEFAULT '{}',audio_receipt TEXT,created REAL NOT NULL,UNIQUE(room,code));
CREATE TABLE IF NOT EXISTS members(learner TEXT PRIMARY KEY,team TEXT NOT NULL,FOREIGN KEY(learner) REFERENCES learners(id),FOREIGN KEY(team) REFERENCES teams(id));''')
   if 'legacy_group' not in [r[1] for r in db.execute('PRAGMA table_info(learners)')]:db.execute("ALTER TABLE learners ADD COLUMN legacy_group TEXT NOT NULL DEFAULT ''")
  self.path.chmod(0o600)
 @contextmanager
 def db(self):
  db=sqlite3.connect(self.path,timeout=8);db.row_factory=sqlite3.Row;db.execute('PRAGMA foreign_keys=ON')
  try:
   with db:yield db
  finally:db.close()
 @staticmethod
 def clean(value,maximum=24):
  value=str(value or '').strip()
  if not value or len(value)>maximum or any(ord(x)<32 for x in value):raise AgentError('请填写有效的代号、邀请码或组号。')
  return value
 @staticmethod
 def digest(token):return hashlib.sha256(token.encode()).hexdigest()
 def actor(self,db,token):
  row=db.execute('SELECT * FROM learners WHERE token_hash=?',(self.digest(token),)).fetchone()
  if not row:raise AgentError('学习者会话失效，请重新连接；不会借用他人的复习进度。',401)
  return row
 def register(self,data):
  identity=self.clean(data.get('id'),80);label=self.clean(data.get('label'));room=self.clean(data.get('room')).upper();token=secrets.token_urlsafe(32)
  with self.db() as db:
   if db.execute('SELECT 1 FROM learners WHERE id=?',(identity,)).fetchone():raise AgentError('此学习者已有同步身份；请保留原浏览器身份，或建立新代号。',409)
   db.execute('INSERT INTO learners(id,token_hash,label,room,updated) VALUES(?,?,?,?,?)',(identity,self.digest(token),label,room,time.time()))
  return {'id':identity,'token':token}
 def progress(self,token,data):
  review=data.get('review') or {};solved=review.get('solved') or {};badges=review.get('badges') or []
  count=sum(solved.get(k) is True for k in self.tasks) if isinstance(solved,dict) else 0
  passed=review.get('version')==self.version and count==len(self.tasks) and len(badges)==3 and all(x is True for x in badges)
  with self.db() as db:
   actor=self.actor(db,token);legacy=str(data.get('legacyGroup') or '')[:20].strip().upper();label=self.clean(data.get('label',actor['label']));room=self.clean(data.get('room',actor['room'])).upper()
   if room!=actor['room']:
    has_flow=db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='n_students'").fetchone()
    if has_flow and db.execute('SELECT 1 FROM n_students WHERE learner=? AND role IS NOT NULL',(actor['id'],)).fetchone():raise AgentError('身份已确认，切换课堂请联系教师。',409)
    if not has_flow and db.execute('SELECT 1 FROM members WHERE learner=?',(actor['id'],)).fetchone():raise AgentError('已加入小组，不能切换课堂。',409)
   # Completion is monotonic for this game version. One token can update only its own record.
   db.execute('UPDATE learners SET label=?,room=?,passed=MAX(passed,?),solved=MAX(solved,?),updated=?,legacy_group=? WHERE id=?',(label,room,int(passed),count,time.time(),legacy,actor['id']))
  return self.status(token)
 def team(self,db,identity):
  row=db.execute('SELECT t.* FROM teams t JOIN members m ON m.team=t.id WHERE m.learner=?',(identity,)).fetchone()
  if not row:return None
  members=[{'id':r['id'],'label':r['label'],'passed':bool(r['passed'])} for r in db.execute('SELECT l.id,l.label,l.passed FROM learners l JOIN members m ON m.learner=l.id WHERE m.team=? ORDER BY l.id',(row['id'],))]
  return {'id':row['id'],'room':row['room'],'code':row['code'],'members':members,'ready':len(members)==2 and all(m['passed'] for m in members),'story':json.loads(row['story']),'audioReceipt':row['audio_receipt']}
 def status(self,token):
  with self.db() as db:
   actor=self.actor(db,token);team=self.team(db,actor['id'])
   roster=[{'id':r['id'],'label':r['label'],'passed':True} for r in db.execute('SELECT l.id,l.label FROM learners l WHERE l.room=? AND l.passed=1 AND length(l.legacy_group)=0 AND l.id!=? AND NOT EXISTS(SELECT 1 FROM members m WHERE m.learner=l.id) AND NOT EXISTS(SELECT 1 FROM teams t WHERE t.invited=l.id) ORDER BY l.updated DESC LIMIT 100',(actor['room'],actor['id']))]
   invitations=[{'code':r['code'],'from':r['label']} for r in db.execute('SELECT t.code,l.label FROM teams t JOIN members m ON m.team=t.id JOIN learners l ON l.id=m.learner WHERE t.invited=? AND t.room=?',(actor['id'],actor['room']))]
   return {'self':{'id':actor['id'],'label':actor['label'],'passed':bool(actor['passed']),'solved':actor['solved'],'room':actor['room'],'legacyGroup':actor['legacy_group']},'roster':roster,'invitations':invitations,'team':team,'storage':'shared-sqlite','notice':'共享组队已启用；不是学校实名身份认证。'}
 def join(self,token,data):
  code=self.clean(data.get('code'),20).upper();target=data.get('partner') or None
  with self.db() as db:
   db.execute('BEGIN IMMEDIATE');actor=self.actor(db,token)
   if not actor['passed']:raise AgentError('你尚未通过个人复习，不能组队。',403)
   if actor['legacy_group'] and actor['legacy_group']!=code:raise AgentError('你已有旧版小组记录，请用原组号由两人分别确认恢复，不能重复组队。',409)
   existing=self.team(db,actor['id'])
   if existing:
    if existing['code']!=code:raise AgentError('你已加入另一小组，不能重复组队。',409)
    return {'team':existing}
   invitation=db.execute('SELECT * FROM teams WHERE invited=?',(actor['id'],)).fetchone()
   if invitation and invitation['code']!=code:raise AgentError('你已有待接受的组队邀请，请先处理该邀请。',409)
   group=db.execute('SELECT * FROM teams WHERE room=? AND code=?',(actor['room'],code)).fetchone()
   if group:
    if target:raise AgentError('此组号已有人使用，请接受对应邀请或直接用组号加入。',409)
    if group['invited'] and group['invited']!=actor['id']:raise AgentError('这个组号正在等待指定同伴，请使用其他组号。',409)
    if db.execute('SELECT COUNT(*) FROM members WHERE team=?',(group['id'],)).fetchone()[0]>=2:raise AgentError('此小组已有两人，请使用新的组号。',409)
    if db.execute('SELECT COUNT(*) FROM members m JOIN learners l ON m.learner=l.id WHERE m.team=? AND l.passed=1',(group['id'],)).fetchone()[0]!=1:raise AgentError('同伴的复习状态未通过核验。',409)
    team_id=group['id'];db.execute('UPDATE teams SET invited=NULL WHERE id=?',(team_id,))
   else:
    if target:
     candidate=db.execute('SELECT * FROM learners WHERE id=? AND room=? AND passed=1',(target,actor['room'])).fetchone()
     if not candidate or candidate['legacy_group'] or target==actor['id']:raise AgentError('请选择另一位已完成复习的同班学习者。',403)
     if db.execute('SELECT 1 FROM members WHERE learner=?',(target,)).fetchone() or db.execute('SELECT 1 FROM teams WHERE invited=?',(target,)).fetchone():raise AgentError('这位同伴已在组队，请刷新名单。',409)
    team_id=secrets.token_urlsafe(18);db.execute('INSERT INTO teams(id,room,code,invited,created) VALUES(?,?,?,?,?)',(team_id,actor['room'],code,target,time.time()))
   db.execute('INSERT INTO members VALUES(?,?)',(actor['id'],team_id))
   result=self.team(db,actor['id'])
  return {'team':result}
 def cancel(self,token):
  with self.db() as db:
   db.execute('BEGIN IMMEDIATE');actor=self.actor(db,token);team=self.team(db,actor['id'])
   if team:
    if team['ready']:raise AgentError('两人已正式组队，不能在任务中随意换组。',409)
    db.execute('DELETE FROM members WHERE team=?',(team['id'],));db.execute('DELETE FROM teams WHERE id=?',(team['id'],))
   else:db.execute('UPDATE teams SET invited=NULL WHERE invited=?',(actor['id'],))
  return {'cancelled':True}
 def save_story(self,token,data):
  incoming=data.get('story') or {}
  with self.db() as db:
   db.execute('BEGIN IMMEDIATE');actor=self.actor(db,token);team=self.team(db,actor['id'])
   if not team or not team['ready'] or team['id']!=data.get('team'):raise AgentError('没有权限更新这个小组的线索。',403)
   old=team['story'];allowed=['safety','independence','preparation','conversation']
   # Only known chapter fields are merged. No dialogue/recorder DOM is replaced by polling.
   old['watched']=bool(old.get('watched') or incoming.get('watched'));old['narrationAfterSeen']=bool(old.get('narrationAfterSeen') or incoming.get('narrationAfterSeen'));old['narrationBeforeSeen']=bool(old.get('narrationBeforeSeen') or incoming.get('narrationBeforeSeen'))
   for field in ['clues','visited','agentClues']:
    old[field]=[k for k in allowed if k in set(old.get(field,[])+incoming.get(field,[]))] if old['watched'] and old['narrationAfterSeen'] else []
   old['history']=list(dict.fromkeys(old.get('history',[])+[str(x)[:80] for x in incoming.get('history',[])[:50]]))[-50:]
   evidence=old.get('agentEvidence',{})
   for k,v in incoming.get('agentEvidence',{}).items():
    if k in old['clues'] and isinstance(v,dict):
     # Retain only displayed evidence, not arbitrary HTML or private bearer credentials.
     parts=v.get('parts') or [v];evidence[k]={'parts':[{'role':p.get('role'),'question':str(p.get('question',''))[:180],'reply':str(p.get('reply',''))[:240],'source':str(p.get('source',''))[:30]} for p in parts[-12:] if isinstance(p,dict) and p.get('role') in ['mother','daughter']]}
   old['agentEvidence']=evidence;old['updated']=time.time()
   db.execute('UPDATE teams SET story=? WHERE id=?',(json.dumps(old,ensure_ascii=False),team['id']))
  return {'story':old}
 def receipt(self,token,data):
  if data.get('hasAudio') is not True:raise AgentError('文字替代不能解锁课后表达。',403)
  receipt=self.clean(data.get('submission'),80)
  with self.db() as db:
   actor=self.actor(db,token);team=self.team(db,actor['id'])
   if not team or not team['ready'] or team['id']!=data.get('team'):raise AgentError('不能更新其他小组。',403)
   if not {'safety','independence'}<=set(team['story'].get('clues',[])):raise AgentError('请先完成核心剧情调查。',403)
   db.execute('UPDATE teams SET audio_receipt=? WHERE id=?',(receipt,team['id']))
  return {'audioReceipt':receipt}
