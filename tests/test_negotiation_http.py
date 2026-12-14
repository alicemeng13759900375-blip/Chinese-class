"""HTTP authorization tests; model and ASR are not exercised here."""
import http.client,importlib.util,json,shutil,tempfile,threading,unittest
from pathlib import Path
from agent_service import AgentService
from pairing_service import PairingService
from negotiation_service import NegotiationService
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('neg_http_server',ROOT/'server.py');server=importlib.util.module_from_spec(spec);spec.loader.exec_module(server)
class NegotiationHTTP(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();r=Path(self.temp.name)
  for name in ['config/agents.json','app/game-content.js','app/fixed-inquiry.json']:(r/name).parent.mkdir(parents=True,exist_ok=True);shutil.copy2(ROOT/name,r/name)
  self.a=AgentService(r);self.p=PairingService(r);self.n=NegotiationService(r,self.p,self.a)
  self.http=server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler);self.http.agent_service=self.a;self.http.pairing_service=self.p;self.http.negotiation_service=self.n
  self.thread=threading.Thread(target=self.http.serve_forever,daemon=True);self.thread.start()
 def tearDown(self):self.http.shutdown();self.http.server_close();self.thread.join();self.temp.cleanup()
 def request(self,path,data=None,token=None):
  c=http.client.HTTPConnection('127.0.0.1',self.http.server_address[1]);h={'Content-Type':'application/json'}
  if token:h['Authorization']='Bearer '+token
  c.request('POST' if data is not None else 'GET',path,json.dumps(data).encode() if data is not None else None,h);r=c.getresponse();v=json.loads(r.read());c.close();return r.status,v
 def test_legacy_agent_capability_cannot_bypass_assigned_role(self):
  old=self.a.create({'group':'old','members':['old'],'learner':'old','preview':True})
  self.assertEqual(self.request('/api/agent/chat',{'role':'daughter','question':'为什么独立旅行？'},old['token'])[0],410)
 def test_student_cannot_create_unrestricted_agent_or_control_teacher(self):
  c=self.p.register({'id':'http-A','label':'合成HTTP验收','room':'HTTP'})
  self.p.progress(c['token'],{'review':{'version':4,'solved':{k:True for k in self.p.tasks},'badges':[True]*3}})
  self.n.video(c['token'],{'completed':True});self.n.choose_role(c['token'],{'role':'A'})
  self.assertEqual(self.request('/api/agent/session',{'scope':{}},c['token'])[0],401)
  code,s=self.request('/api/agent/session',{'scope':{'workflow':True}},c['token']);self.assertEqual(code,410)
  self.assertEqual(self.request('/api/agent/chat',{'role':'daughter','question':'为什么独立旅行？'},c['token'])[0],410)
  self.assertEqual(self.request('/api/negotiation/teacher-action',{'room':'HTTP','action':'control','discussion_open':1},c['token'])[0],401)
  self.assertEqual(self.request('/api/negotiation/state')[0],401)
  self.assertEqual(self.request('/api/classroom/join',{'code':'BYPASS'},c['token'])[0],409)
if __name__=='__main__':unittest.main()
