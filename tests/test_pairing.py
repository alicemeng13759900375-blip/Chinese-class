import json,shutil,tempfile,unittest,concurrent.futures,threading,http.client,importlib.util
from pathlib import Path
from pairing_service import PairingService
from agent_service import AgentError
ROOT=Path(__file__).resolve().parents[1]
class SharedPairing(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();r=Path(self.tmp.name);(r/'app').mkdir();shutil.copy2(ROOT/'app/game-content.js',r/'app/game-content.js');self.service=PairingService(r)
 def tearDown(self):self.tmp.cleanup()
 def learner(self,identity,passed=False,room='FAMILY12'):
  c=self.service.register({'id':identity,'label':identity,'room':room})
  if passed:self.pass_review(c)
  return c
 def pass_review(self,c):return self.service.progress(c['token'],{'review':{'version':self.service.version,'solved':{t:True for t in self.service.tasks},'badges':[True]*3}})
 def test_both_individual_progress_and_no_empty_roster_masquerade(self):
  a=self.learner('a',True);b=self.learner('b');self.assertEqual(self.service.status(a['token'])['roster'],[])
  self.service.join(a['token'],{'code':'G1'})
  with self.assertRaises(AgentError):self.service.join(b['token'],{'code':'G1'})
  partial=self.service.progress(b['token'],{'review':{'version':4,'solved':{t:True for t in self.service.tasks[:-1]},'badges':[True]*3}});self.assertFalse(partial['self']['passed'])
  self.pass_review(b);team=self.service.join(b['token'],{'code':'G1'})['team'];self.assertTrue(team['ready']);self.assertEqual(len(team['members']),2)
  with self.assertRaises(AgentError):self.service.join(a['token'],{'code':'OTHER'})
 def test_roster_invitation_requires_peer_accept_and_excludes_busy(self):
  a=self.learner('a',True);b=self.learner('b',True);c=self.learner('c',True)
  self.assertIn('b',[p['id'] for p in self.service.status(a['token'])['roster']])
  team=self.service.join(a['token'],{'code':'邀请组','partner':'b'})['team'];self.assertFalse(team['ready'])
  self.assertNotIn('b',[p['id'] for p in self.service.status(c['token'])['roster']]);self.assertEqual(self.service.status(b['token'])['invitations'][0]['code'],'邀请组')
  with self.assertRaises(AgentError):self.service.join(c['token'],{'code':'邀请组'})
  self.assertTrue(self.service.join(b['token'],{'code':'邀请组'})['team']['ready'])
  with self.assertRaises(AgentError):self.service.join(c['token'],{'code':'邀请组'})
 def test_old_local_groups_are_not_advertised_as_free(self):
  a=self.learner('a',True);b=self.learner('b',True)
  self.service.progress(b['token'],{'legacyGroup':'旧组','review':{}})
  self.assertNotIn('b',[p['id'] for p in self.service.status(a['token'])['roster']])
  with self.assertRaises(AgentError):self.service.join(b['token'],{'code':'新组'})
  self.assertFalse(self.service.join(b['token'],{'code':'旧组'})['team']['ready'])
 def test_same_code_concurrent_is_atomic(self):
  a=self.learner('a',True);b=self.learner('b',True);c=self.learner('c',True)
  def join(x):
   try:return self.service.join(x['token'],{'code':'RACE'})['team']
   except AgentError:return None
  with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:results=list(pool.map(join,[a,b,c]))
  self.assertEqual(sum(r is not None for r in results),2)
  teams=[self.service.status(x['token'])['team'] for x in [a,b,c]];self.assertEqual(sum(t is not None for t in teams),2);self.assertEqual(len({t['id'] for t in teams if t}),1)
 def test_scope_and_evidence_merge_and_receipt(self):
  a=self.learner('a',True);b=self.learner('b',True);c=self.learner('c',True);d=self.learner('d',True)
  for x,code in [(a,'G1'),(b,'G1'),(c,'G2'),(d,'G2')]:self.service.join(x['token'],{'code':code})
  team=self.service.status(a['token'])['team'];other=self.service.status(c['token'])['team']
  with self.assertRaises(AgentError):self.service.save_story(c['token'],{'team':team['id'],'story':{'clues':['safety']}})
  self.service.save_story(a['token'],{'team':team['id'],'story':{'watched':True,'narrationAfterSeen':True,'clues':['safety'],'agentEvidence':{'safety':{'parts':[{'role':'mother','question':'以前呢？','reply':'手机没电联系不上。'}]}}}})
  self.service.save_story(b['token'],{'team':team['id'],'story':{'clues':['independence']}})
  self.assertEqual(self.service.status(a['token'])['team']['story']['clues'],['safety','independence']);self.assertEqual(other['story'],{})
  with self.assertRaises(AgentError):self.service.receipt(a['token'],{'team':team['id'],'submission':'text','hasAudio':False})
  self.service.receipt(a['token'],{'team':team['id'],'submission':'audio-id','hasAudio':True});self.assertEqual(self.service.status(b['token'])['team']['audioReceipt'],'audio-id')
 def test_room_isolation_cancel_and_token_ownership(self):
  a=self.learner('a',True);b=self.learner('b',True,room='OTHER')
  self.assertEqual(self.service.status(a['token'])['roster'],[])
  self.service.join(a['token'],{'code':'G'});self.service.join(b['token'],{'code':'G'});self.assertNotEqual(self.service.status(a['token'])['team']['id'],self.service.status(b['token'])['team']['id'])
  self.service.cancel(a['token']);self.assertIsNone(self.service.status(a['token'])['team'])
  with self.assertRaises(AgentError):self.service.progress('forged',{'id':'b','review':{'badges':[True]*3}})
  with self.assertRaises(AgentError):self.service.register({'id':'a','label':'takeover','room':'FAMILY12'})
  self.assertEqual(self.service.status(b['token'])['self']['label'],'b')
class PairingHTTP(unittest.TestCase):
 def test_http_auth_and_same_origin(self):
  spec=importlib.util.spec_from_file_location('pair_test_server',ROOT/'server.py');server=importlib.util.module_from_spec(spec);spec.loader.exec_module(server)
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);(root/'app').mkdir();shutil.copy2(ROOT/'app/game-content.js',root/'app/game-content.js');service=PairingService(root)
   httpd=server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler);httpd.pairing_service=service;thread=threading.Thread(target=httpd.serve_forever,daemon=True);thread.start()
   try:
    def request(path,body=None,origin=None,token=None):
     c=http.client.HTTPConnection('127.0.0.1',httpd.server_port);headers={'Content-Type':'application/json'}
     if origin:headers['Origin']=origin
     if token:headers['Authorization']='Bearer '+token
     c.request('POST' if body is not None else 'GET','/api/classroom/'+path,json.dumps(body) if body is not None else None,headers);r=c.getresponse();raw=r.read();c.close();return r.status,json.loads(raw)
    self.assertEqual(request('status')[0],401)
    self.assertEqual(request('register',{'id':'http-a','label':'HTTP A','room':'FAMILY12'},origin='https://other.example')[0],403)
    code,a=request('register',{'id':'http-a','label':'HTTP A','room':'FAMILY12'});self.assertEqual(code,200)
    self.assertEqual(request('join',{'code':'G'},token=a['token'])[0],403)
    self.assertEqual(request('status',token=a['token'])[1]['self']['id'],'http-a')
   finally:httpd.shutdown();httpd.server_close();thread.join()
if __name__=='__main__':unittest.main()
