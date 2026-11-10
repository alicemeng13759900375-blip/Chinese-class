"""HTTP/session authorization tests with an explicitly stubbed model; live tests are separate."""
import http.client,importlib.util,json,shutil,tempfile,threading,unittest
from pathlib import Path
from agent_service import AgentService
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('agent_test_server',ROOT/'server.py');server=importlib.util.module_from_spec(spec);spec.loader.exec_module(server)
class AgentHTTP(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.temp=tempfile.TemporaryDirectory();r=Path(cls.temp.name);(r/'config').mkdir();shutil.copy2(ROOT/'config/agents.json',r/'config/agents.json');cls.service=AgentService(r)
  cls.service.infer=lambda *a:({'reply':'去年小雨和同学去外地，手机没电了，晚上联系不上，我很着急。','fact_ids':['safety']},{})
  cls.http=server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler);cls.http.agent_service=cls.service;cls.thread=threading.Thread(target=cls.http.serve_forever,daemon=True);cls.thread.start()
 @classmethod
 def tearDownClass(cls):cls.http.shutdown();cls.http.server_close();cls.thread.join();cls.temp.cleanup()
 def request(self,method,path,data=None,token=None,headers=None):
  c=http.client.HTTPConnection('127.0.0.1',self.http.server_address[1]);h={'Content-Type':'application/json',**(headers or {})}
  if token:h['Authorization']='Bearer '+token
  c.request(method,path,json.dumps(data).encode() if data is not None else None,h);r=c.getresponse();raw=r.read();c.close()
  try:value=json.loads(raw)
  except ValueError:value={}
  return r.status,value
 def new(self):
  admin=self.service.admin_login(self.service.password)['token']
  return self.request('POST','/api/agent/session',{'scope':{'group':'HTTP-unit-test','members':['test'],'learner':'test','preview':True}},token=admin)[1]
 def test_session_tokens_and_evidence(self):
  a=self.new();b=self.new();code,_=self.request('GET','/api/agent/session');self.assertEqual(code,401)
  code,r=self.request('POST','/api/agent/chat',{'role':'mother','question':'您以前遇到过什么事？'},a['token']);self.assertEqual(code,200);self.assertEqual(r['clues'],['safety'])
  code,r=self.request('GET','/api/agent/session',token=b['token']);self.assertEqual(r['turns'],[])
 def test_cross_origin_and_oversized_requests(self):
  code,_=self.request('POST','/api/agent/session',{},headers={'Origin':'https://example.com'});self.assertEqual(code,403)
  code,_=self.request('POST','/api/agent/session',{},headers={'Content-Length':'2200001'});self.assertEqual(code,413)
 def test_admin_protection_and_private_config(self):
  code,_=self.request('GET','/api/agent/admin');self.assertEqual(code,401)
  code,r=self.request('POST','/api/agent/admin/login',{'password':self.service.password});self.assertEqual(code,200)
  code,r=self.request('GET','/api/agent/admin',token=r['token']);self.assertEqual(code,200);self.assertIn('roles',r['config'])
  for path in ['/config/agents.json','/agent_service.py','/private_assets/agents/sessions.sqlite','/private_assets/agents/teacher-password.txt']:
   code,_=self.request('GET',path);self.assertEqual(code,404)
 def test_public_font_head_and_private_assets_isolation(self):
  c=http.client.HTTPConnection('127.0.0.1',self.http.server_address[1]);c.request('HEAD','/app/fonts/LXGWWenKaiLite-Regular.ttf');r=c.getresponse();r.read();self.assertEqual(r.status,200);self.assertIn('font',r.getheader('Content-Type'));self.assertIn('max-age=604800',r.getheader('Cache-Control'));c.close()
  for path in ['/app/anything.ttf','/private_assets/agents/teacher-password.txt']:
   self.assertEqual(self.request('GET',path)[0],404)
 def test_speech_review_is_teacher_only(self):
  for path in ['/api/speech-review/state','/api/speech-review/audio?id='+'a'*64]:self.assertEqual(self.request('GET',path)[0],401)
  self.assertEqual(self.request('POST','/api/speech-review/analyze',{'text':'调查'} )[0],401)
  token=self.service.admin_login(self.service.password)['token'];code,r=self.request('GET','/api/speech-review/state',token=token);self.assertEqual(code,200);self.assertEqual(r['mode'],'audition-only')
  code,r=self.request('POST','/api/speech-review/analyze',{'text':'我已经长大了，想独立处理问题。'},token);self.assertEqual(code,200);self.assertTrue(r['matches'])
 def test_tts_cannot_read_arbitrary_text(self):
  a=self.new();code,_=self.request('POST','/api/agent/tts',{'role':'mother','text':'arbitrary private data'},a['token']);self.assertEqual(code,403)
if __name__=='__main__':unittest.main()
