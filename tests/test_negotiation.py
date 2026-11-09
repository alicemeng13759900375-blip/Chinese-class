import base64,concurrent.futures,io,json,shutil,tempfile,unittest,wave
from pathlib import Path
from agent_service import AgentService,AgentError
from pairing_service import PairingService
from negotiation_service import NegotiationService,CardConflict
ROOT=Path(__file__).resolve().parents[1]
def wav():
 b=io.BytesIO()
 with wave.open(b,'wb') as w:w.setnchannels(1);w.setsampwidth(2);w.setframerate(16000);w.writeframes(b'\0\0'*16000)
 return base64.b64encode(b.getvalue()).decode()
class Negotiation(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();r=Path(self.tmp.name)
  for name in ['app/game-content.js','config/agents.json']:(r/name).parent.mkdir(parents=True,exist_ok=True);shutil.copy2(ROOT/name,r/name)
  self.p=PairingService(r);self.a=AgentService(r);self.n=NegotiationService(r,self.p,self.a);self.n._recognize=lambda path:('这是单元测试转写。','explicit-test-stub');self.teacher=self.a.admin_login(self.a.password)['token'];self.serial=0
 def tearDown(self):self.tmp.cleanup()
 def student(self,role=None,passed=True):
  self.serial+=1;c=self.p.register({'id':'student-'+str(self.serial),'label':'合成测试'+str(self.serial),'room':'UNIT'})
  if passed:self.p.progress(c['token'],{'review':{'version:':4,'version':4,'solved':{k:True for k in self.p.tasks},'badges':[True]*3}})
  self.n.state(c['token'])
  if passed:self.n.video(c['token'],{'completed':True})
  if role:self.n.choose_role(c['token'],{'role':role})
  return c
 def test_room_switch_before_role_and_reject_after_role(self):
  c=self.student();self.p.progress(c['token'],{'room':'OTHER'})
  self.assertEqual(self.n.state(c['token'])['student']['room'],'OTHER')
  self.n.choose_role(c['token'],{'role':'A'})
  with self.assertRaises(AgentError):self.p.progress(c['token'],{'room':'UNIT'})
 def control(self,**kwargs):return self.n.teacher_action(self.teacher,{'room':'UNIT','action':'control',**kwargs})
 def inquire(self,c):
  session=self.n.bind_agent(c['token']);role=self.n.state(c['token'])['student']['role'];assigned='mother' if role=='A' else 'daughter'
  def infer(role,q,h,allowed,*args):
   replies={'safety':'小雨去年和同学参加活动，手机没电，晚上联系不上，我很着急。','independence':'以前出去玩由家人安排，我想自己做决定，独立处理问题。','preparation':'我查了高铁时间和景点，住宿还没有确定。'}
   return {'reply':replies[allowed[0]],'fact_ids':allowed},{}
  self.a.infer=infer
  for q in (['以前发生过什么事？'] if role=='A' else ['以前为什么想自己做决定？','准备了什么，住宿定了吗？']):self.n.guard_agent(session['token'],assigned);self.a.chat(session['token'],assigned,q)
  return session
 def pair(self):
  a=self.student('A');b=self.student('B');self.inquire(a);self.inquire(b);self.n.finish_inquiry(a['token']);self.n.finish_inquiry(b['token']);self.n.teacher_action(self.teacher,{'room':'UNIT','action':'pair','a':a['id'],'b':b['id']});self.control(discussion_open=1,card_open=1);return a,b,self.n.state(a['token'])['team']['id']
 def voice(self,c,tid,index):
  v=self.n.voice(c['token'],{'team':tid,'clientId':f'message-{index}','wav':wav()});self.n.confirm_voice(c['token'],{'id':v['id'],'version':v['version'],'transcript':'这是已经人工核对的真实表达测试文本。'});return v
 def rounds(self,a,b,tid):
  for phase in [1,2,3]:
   self.voice(a,tid,phase);self.voice(b,tid,phase);self.n.ack_round(a['token'],{'team':tid,'round':phase});self.n.ack_round(b['token'],{'team':tid,'round':phase})
 def card(self,a,tid,version=0,outcome='partial',request='edit-1'):
  return self.n.save_card(a['token'],{'team':tid,'version':version,'requestId':request,'data':{'outcome':outcome,'result':'我们在部分安排上有共识，但仍保留合理的不同意见。','reason':'双方重视的需要不同，因此有些问题还需要继续讨论。'}})['card']
 def confirm(self,a,tid,c,submit=False):return self.n.confirm_card(a['token'],{'team':tid,'version':c['version']},submit)['card']
 def test_individual_gates_and_atomic_role_capacity(self):
  unpassed=self.student(passed=False)
  with self.assertRaises(AgentError):self.n.choose_role(unpassed['token'],{'role':'A'})
  self.control(limit_a=2);people=[self.student() for _ in range(6)]
  def choose(c):
   try:self.n.choose_role(c['token'],{'role':'A'});return True
   except AgentError:return False
  with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:results=list(pool.map(choose,people))
  self.assertEqual(sum(results),2)
  with self.assertRaises(AgentError):self.control(limit_a=1)
 def test_private_role_scope_and_pairing_during_inquiry(self):
  a=self.student('A');b=self.student('B');sa=self.inquire(a)
  with self.assertRaises(AgentError):self.n.guard_agent(sa['token'],'daughter')
  self.n.teacher_action(self.teacher,{'room':'UNIT','action':'auto_pair'});self.assertEqual(self.n.bind_agent(a['token'])['id'],sa['id'])
  self.assertEqual(self.n.state(b['token'])['clues'],[])
  with self.assertRaises(AgentError):self.n.finish_inquiry(b['token'])
  self.assertFalse(self.n.state(a['token'])['team']['both_done'])
 def test_voice_is_private_until_confirmed_and_preserves_raw(self):
  a,b,tid=self.pair();outsider=self.student('A');v=self.n.voice(a['token'],{'team':tid,'clientId':'clip','wav':wav()})
  with self.assertRaises(AgentError):self.n.media(b['token'],v['id'])
  self.n.confirm_voice(a['token'],{'id':v['id'],'version':0,'transcript':'这是修正后的转写文字。'})
  self.assertTrue(self.n.media(b['token'],v['id']).is_file())
  with self.assertRaises(AgentError):self.n.media(outsider['token'],v['id'])
  own=self.n.voice_detail(a['token'],v['id']);self.assertEqual(own['raw_transcript'],'这是单元测试转写。');self.assertEqual(own['transcript'],'这是修正后的转写文字。')
  duplicate=self.n.voice(a['token'],{'team':tid,'clientId':'clip','wav':wav()});self.assertEqual(duplicate['id'],v['id'])
 def test_each_round_requires_both_voices_and_both_ack(self):
  a,b,tid=self.pair();self.voice(a,tid,1)
  with self.assertRaises(AgentError):self.n.ack_round(a['token'],{'team':tid,'round':1})
  self.voice(b,tid,1);self.n.ack_round(a['token'],{'team':tid,'round':1});self.assertEqual(self.n.state(b['token'])['team']['round'],1)
  self.n.ack_round(b['token'],{'team':tid,'round':1});self.assertEqual(self.n.state(a['token'])['team']['round'],2)
  self.control(paused=1)
  with self.assertRaises(AgentError):self.voice(a,tid,2)
 def test_card_versions_two_confirmations_and_idempotent_submit(self):
  a,b,tid=self.pair();self.rounds(a,b,tid);c=self.card(a,tid);self.assertEqual(c['version'],1)
  self.assertEqual(self.card(a,tid,request='edit-1')['version'],1)
  self.confirm(a,tid,c)
  with self.assertRaises(AgentError):self.confirm(a,tid,c,True)
  changed=self.card(b,tid,version=1,request='edit-2');self.assertIsNone(changed['a_confirm']);self.assertIsNone(changed['b_confirm'])
  with self.assertRaises(CardConflict):self.confirm(a,tid,c)
  self.confirm(a,tid,changed);self.confirm(b,tid,changed);submitted=self.confirm(a,tid,changed,True);again=self.confirm(b,tid,changed,True)
  self.assertEqual(submitted['status'],'submitted');self.assertEqual(submitted['submitted'],again['submitted'])
 def test_simultaneous_edits_conflict_instead_of_overwrite(self):
  a,b,tid=self.pair();self.rounds(a,b,tid)
  def edit(pair):
   c,i=pair
   try:return self.card(c,tid,request='parallel-'+str(i))['version']
   except CardConflict:return 'conflict'
  with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:r=list(pool.map(edit,[(a,1),(b,2)]))
  self.assertEqual(r.count('conflict'),1);self.assertIn(1,r)
 def test_all_three_outcomes_are_valid_and_teacher_permissions_apply(self):
  a,b,tid=self.pair();self.rounds(a,b,tid);v=0
  for i,outcome in enumerate(['agreement','partial','disagreement']):c=self.card(a,tid,v,outcome,'category-'+str(i));v=c['version'];self.n._valid_card(c)
  self.n.teacher_action(self.teacher,{'room':'UNIT','action':'submit_permission','team':tid,'allowed':False})
  with self.assertRaises(AgentError):self.confirm(a,tid,c)
  with self.assertRaises(AgentError):self.n.teacher_state(a['token'],'UNIT')
 def test_homework_after_discussion_ends_and_projection_requires_consent(self):
  a,b,tid=self.pair();self.rounds(a,b,tid);c=self.card(a,tid);self.confirm(a,tid,c);self.confirm(b,tid,c);self.confirm(a,tid,c,True)
  with self.assertRaises(AgentError):self.n.project(self.teacher,{'team':tid,'confirmed':True})
  self.n.consent(a['token'],True);self.n.consent(b['token'],True);projection=self.n.project(self.teacher,{'team':tid,'confirmed':True});self.assertEqual(projection['a_label'],'A方学生')
  self.control(discussion_open=0,homework_open=1)
  v=self.n.voice(a['token'],{'team':tid,'clientId':'homework','kind':'homework','wav':wav()});self.n.confirm_voice(a['token'],{'id':v['id'],'version':0,'transcript':'这是个人跨文化反思的测试表达。'});self.assertIsNotNone(self.n.state(a['token'])['homework']);self.assertIsNone(self.n.state(b['token'])['homework'])
 def test_teacher_role_change_invalidates_old_agent_and_archives_pair(self):
  a=self.student('A');b=self.student('B');session=self.inquire(a);self.n.teacher_action(self.teacher,{'room':'UNIT','action':'auto_pair'})
  self.n.teacher_action(self.teacher,{'room':'UNIT','action':'role','learner':a['id'],'role':'B'})
  self.assertIsNone(self.n.state(b['token'])['team'])
  with self.assertRaises(AgentError):self.n.guard_agent(session['token'],'mother')
if __name__=='__main__':unittest.main()
