"""Teacher-authored fixed inquiry. No language model or real-time TTS is used."""
import json,secrets,time
from pathlib import Path
from agent_service import AgentError
class FixedInquiryStore:
 def __init__(self,root,db):
  self.db=db;self.config=json.loads((Path(root)/'app/fixed-inquiry.json').read_text(encoding='utf-8'));self.revision=self.config['revision'];self.questions={q['id']:{**q,'role':role,'name':c['name']} for role,c in self.config['characters'].items() for q in c['questions']}
  with db() as d:
   for col in ['video_revision','inquiry_revision']:
    if col not in [r[1] for r in d.execute('PRAGMA table_info(n_students)')]:d.execute('ALTER TABLE n_students ADD COLUMN '+col+" TEXT NOT NULL DEFAULT ''")
   d.executescript('''CREATE TABLE IF NOT EXISTS n_fixed_attempts(learner TEXT,question TEXT,revision TEXT,token TEXT,started REAL,PRIMARY KEY(learner,question,revision));
CREATE TABLE IF NOT EXISTS n_fixed_answers(learner TEXT,question TEXT,revision TEXT,completed REAL,PRIMARY KEY(learner,question,revision));''')
   # In-progress discussion recordings and submitted cards remain accessible after the chapter change.
   archive="NOT EXISTS(SELECT 1 FROM n_teams t WHERE t.active=1 AND (t.a=n_students.learner OR t.b=n_students.learner) AND (t.round>1 OR EXISTS(SELECT 1 FROM n_voices v WHERE v.team=t.id) OR EXISTS(SELECT 1 FROM n_cards c WHERE c.team=t.id AND c.status='submitted')))"
   d.execute('UPDATE n_students SET watched=0 WHERE video_revision<>? AND '+archive,(self.revision,));d.execute('UPDATE n_students SET done=0 WHERE inquiry_revision<>? AND '+archive,(self.revision,))
 def progress(self,learner,minimum=None):
  with self.db() as d:ids=[r[0] for r in d.execute('SELECT question FROM n_fixed_answers WHERE learner=? AND revision=? ORDER BY completed,question',(learner,self.revision))]
  counts={role:sum(self.questions.get(i,{}).get('role')==role for i in ids) for role in ['mother','daughter']}
  minimum=minimum or self.config.get('minTotal',3)
  minimum=min(max(1,int(minimum)),len(self.questions))
  thresholds={'minTotal':minimum,'minPerCharacter':max(1,min(self.config.get('minPerCharacter',2),minimum))}
  return {'revision':self.revision,'completed':ids,'counts':counts,'required':minimum,'ready':len(ids)>=minimum,'thresholds':thresholds}
 def begin(self,learner,data):
  question=data.get('question');q=self.questions.get(question)
  if not q:raise AgentError('请选择本章的人物问题。')
  attempt=secrets.token_urlsafe(24)
  with self.db() as d:d.execute('INSERT INTO n_fixed_attempts VALUES(?,?,?,?,?) ON CONFLICT(learner,question,revision) DO UPDATE SET token=excluded.token,started=excluded.started',(learner,question,self.revision,attempt,time.time()))
  return {'attempt':attempt,'question':question,'answer':q['answer'],'audio':q.get('audio'),'minimumReadSeconds':self.config['minReadSeconds']}
 def complete(self,learner,data):
  question=data.get('question')
  with self.db() as d:
   if question not in self.questions:raise AgentError('问题不存在。')
   if d.execute('SELECT 1 FROM n_fixed_answers WHERE learner=? AND question=? AND revision=?',(learner,question,self.revision)).fetchone():return
   row=d.execute('SELECT * FROM n_fixed_attempts WHERE learner=? AND question=? AND revision=? AND token=?',(learner,question,self.revision,data.get('attempt'))).fetchone()
   if not row:raise AgentError('请先打开这段回答，再收集线索。',403)
   d.execute('INSERT OR IGNORE INTO n_fixed_answers VALUES(?,?,?,?)',(learner,question,self.revision,time.time()))
 def clues(self,learner,minimum=None):
  return [{'id':id,'role':self.questions[id]['role'],'title':self.questions[id]['clue'],'text':self.questions[id]['answer'],'source':self.config['sourceNote'],'evidence':[{'question':self.questions[id]['question'],'reply':self.questions[id]['answer']}]} for id in self.progress(learner,minimum)['completed'] if id in self.questions]
