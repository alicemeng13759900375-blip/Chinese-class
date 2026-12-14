import test_negotiation
from agent_service import AgentError
class FixedInquiry(test_negotiation.Negotiation):
 def test_requires_both_people_not_just_four_questions_or_old_facts(self):
  c=self.student();self.inquire(c,['mother-1','mother-2','mother-3','mother-4']);self.assertFalse(self.n.state(c['token'])['inquiry']['ready'])
  with self.assertRaises(AgentError):self.n.finish_inquiry(c['token'])
  self.inquire(c,['daughter-1']);self.assertFalse(self.n.state(c['token'])['inquiry']['ready']);self.inquire(c,['daughter-2']);self.n.finish_inquiry(c['token']);self.assertTrue(self.n.state(c['token'])['student']['done'])
 def test_answer_completion_is_owned_timed_deduplicated_and_persistent(self):
  a=self.student();b=self.student();question='mother-2';attempt=self.n.inquiry_start(a['token'],{'question':question})
  self.assertEqual(self.n.state(a['token'])['clues'],[])
  with self.assertRaises(AgentError):self.n.inquiry_complete(a['token'],{'question':question,'attempt':attempt['attempt']})
  with self.assertRaises(AgentError):self.n.inquiry_complete(b['token'],{'question':question,'attempt':attempt['attempt']})
  with self.p.db() as d:d.execute('UPDATE n_fixed_attempts SET started=started-3 WHERE learner=?',(a['id'],))
  for _ in range(2):self.n.inquiry_complete(a['token'],{'question':question,'attempt':attempt['attempt']})
  self.assertEqual(len(self.n.state(a['token'])['clues']),1);self.assertEqual(self.n.state(b['token'])['clues'],[])
  from negotiation_service import NegotiationService
  reloaded=NegotiationService(self.n.root,self.p,self.a);self.assertEqual(reloaded.state(a['token'])['inquiry']['completed'],[question]);self.assertTrue(reloaded.state(a['token'])['student']['watched'])
 def test_live_models_are_never_needed_for_fixed_inquiry(self):
  c=self.student();self.a.infer=lambda *a:(_ for _ in ()).throw(AssertionError('model must not run'));self.inquire(c);self.n.finish_inquiry(c['token']);self.assertTrue(self.n.state(c['token'])['student']['done'])
  with self.assertRaises(AgentError):self.n.bind_agent(c['token'])
