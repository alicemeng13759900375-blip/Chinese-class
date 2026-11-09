import json,shutil,tempfile,unittest
from pathlib import Path
from agent_service import AgentService,AgentError
ROOT=Path(__file__).resolve().parents[1]
class AgentSafety(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();r=Path(self.tmp.name);(r/'config').mkdir();shutil.copy2(ROOT/'config/agents.json',r/'config/agents.json');self.s=AgentService(r)
 def tearDown(self):self.tmp.cleanup()
 def create(self,group='test-A'):return self.s.create({'group':group,'members':['a','b'],'learner':'a'})
 def test_capability_isolation_and_delete(self):
  a=self.create();b=self.create('test-B');self.assertNotEqual(a['token'],b['token'])
  with self.assertRaises(AgentError):self.s.session('not-a-token')
  self.s.delete(a['token'])
  with self.assertRaises(AgentError):self.s.session(a['token'])
  self.assertEqual(self.s.summary(b['id'])['turns'],[])
 def test_fact_gates_and_roles(self):
  self.assertEqual(self.s.allowed('mother','您为什么不同意？',[]),[])
  self.assertIn('safety',self.s.allowed('mother','您以前遇到过什么事情？',[]))
  self.assertNotIn('preparation',self.s.allowed('mother','你知道她准备了什么？',[]))
  self.assertIn('preparation',self.s.allowed('daughter','住宿决定了吗？',[]))
 def test_model_id_is_never_sufficient_evidence(self):
  reply,facts,source=self.s.validate('mother',{'reply':'我很担心她。','fact_ids':['safety']},['safety'])
  self.assertEqual(facts,[]);self.assertEqual(source,'local-model')
  _,facts,_=self.s.validate('mother',{'reply':'去年她手机没电了，我晚上联系不上她，非常着急。','fact_ids':[]},['safety']);self.assertEqual(facts,['safety'])
 def test_invented_places_wrong_identity_and_unearned_leak(self):
  for role,text in [('mother','我是小雨，我要去北京。'),('daughter','我的女儿已经买了票。'),('mother','去年她手机没电，我联系不上她。'),('mother','上次参加活动时她还很紧张。'),('mother','去年和同学参加活动，手机没电联系不上。')]:
   _,facts,source=self.s.validate(role,{'reply':text,'fact_ids':['safety']},[]);self.assertEqual(facts,[]);self.assertEqual(source,'guarded-fallback')
 def test_private_teacher_view_requires_password(self):
  with self.assertRaises(AgentError):self.s.admin('bad')
  token=self.s.admin_login(self.s.password)['token'];self.assertIn('config',self.s.admin(token))
 def test_real_chat_path_with_explicit_fake_model_for_unit_test(self):
  a=self.create();b=self.create('test-B')
  self.s.infer=lambda *args:({'reply':'去年她手机没电，我晚上联系不上她，非常着急。','fact_ids':['safety']},{})
  out=self.s.chat(a['token'],'mother','以前发生过什么事？');self.assertEqual(out['clues'],['safety']);self.assertIn('question',out['evidence']['safety']);self.assertEqual(self.s.summary(b['id'])['clues'],[])
  with self.assertRaises(AgentError):self.s.enter_task(a['token'])
if __name__=='__main__':unittest.main()
