import copy,json,tempfile,shutil,unittest
from pathlib import Path
from pronunciation import plan,validate_rules
from speech_review_service import SpeechReviewService
from agent_service import AgentError
ROOT=Path(__file__).resolve().parents[1]
class Pronunciation(unittest.TestCase):
 def setUp(self):self.rules=json.loads((ROOT/'config/pronunciation.json').read_text())['rules']
 def readings(self,text):return {r['phrase']:r['pinyin'] for r in plan(text,self.rules)['matches']}
 def test_context_distinguishes_multiple_readings(self):
  text='调解和调查，长大与长时间，重新而且重视，处理之后到处看看，行程经过银行。做得好，得到支持，我得去看看。'
  r=self.readings(text)
  for word,pins in {'调解':['tiao2','jie3'],'调查':['diao4','cha2'],'长大':['zhang3','da4'],'长时间':['chang2','shi2','jian1'],'重新':['chong2','xin1'],'重视':['zhong4','shi4'],'处理':['chu3','li3'],'到处':['dao4','chu4'],'行程':['xing2','cheng2'],'银行':['yin2','hang2'],'做得好':['zuo4','de5','hao3'],'得到':['de2','dao4'],'我得去':['wo3','dei3','qu4']}.items():self.assertEqual(r[word],pins)
 def test_neutral_erhua_and_teaching_context_are_explicit(self):
  p=plan('我觉得，妈妈教会了我干活儿，这是家里的规矩。',self.rules);r={m['phrase']:m for m in p['matches']}
  self.assertEqual(r['觉得']['pinyin'],['jue2','de5']);self.assertEqual(r['规矩']['pinyin'],['gui1','ju5']);self.assertTrue(r['干活儿']['erhua']);self.assertTrue(any('儿化' in w for w in p['warnings']));self.assertEqual(r['教会了我']['pinyin'][0],'jiao1')
 def test_church_not_overwritten_as_teaching(self):
  p=plan('这座教会很古老。',self.rules);self.assertFalse(any(m['phrase'].startswith('教会') for m in p['matches']));self.assertTrue(p['uncovered'])
 def test_source_subtitles_unchanged_and_longest_context_wins(self):
  text='我得再想想，她一个人出去，我还是不放心。';p=plan(text,self.rules);self.assertEqual(text,p['original']);self.assertEqual(text,p['normalized']);self.assertEqual(self.readings(text)['我得再'],['wo3','dei3','zai4'])
 def test_invalid_single_character_or_syllable_count_rejected(self):
  for r in [{'id':'bad','phrase':'得','pinyin':['de5']},{'id':'bad','phrase':'重新','pinyin':['chong2']},{'id':'bad','phrase':'重新','pinyin':['chong2','<script>']}]:
   with self.assertRaises(ValueError):validate_rules([r])
 def test_manual_change_changes_cache_and_regression_identity(self):
  text='我已经长大了。';a=plan(text,self.rules);rules=copy.deepcopy(self.rules);next(r for r in rules if r['phrase']=='长大')['pinyin']=['chang2','da4'];b=plan(text,rules);self.assertNotEqual(a['rules_hash'],b['rules_hash']);self.assertEqual(a['original'],b['original'])
 def test_marks_unknown_context_instead_of_single_character_guess(self):self.assertTrue(plan('这个行为不妥。',self.rules)['uncovered'])
class TeacherReview(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);(self.root/'config').mkdir()
  for n in ['pronunciation.json','speech-audition.json']:shutil.copy2(ROOT/'config'/n,self.root/'config'/n)
  class Auth:
   def require_admin(_,token):
    if token!='teacher':raise AgentError('not authorized',401)
  self.s=SpeechReviewService(self.root,Auth());self.id='a'*64;folder=self.s.private/'audio';folder.mkdir();(folder/(self.id+'.wav')).write_bytes(b'unit-test-audio-only');self.text='我已经长大了。';self.meta={'id':self.id,'sample':{'text':self.text},'prepared':plan(self.text,self.s.rules()['rules']),'voice':'explicit-test-voice','engine':'explicit-test'};(folder/(self.id+'.json')).write_text(json.dumps(self.meta))
 def tearDown(self):self.s.pool.shutdown(wait=True);self.tmp.cleanup()
 def test_student_cannot_read_or_modify(self):
  for call in [lambda:self.s.state('student'),lambda:self.s.audio('student',self.id),lambda:self.s.save_rules('student',{})]:
   with self.assertRaises(AgentError) as e:call()
   self.assertEqual(e.exception.status,401)
 def test_no_approval_without_four_independent_checks(self):
  with self.assertRaises(AgentError):self.s.approve('teacher',{'id':self.id,'checks':{'pronunciation':True}})
  self.assertFalse(self.s.approvals())
 def test_confirmed_audio_is_saved_but_never_activated_and_creates_regression(self):
  r=self.s.approve('teacher',{'id':self.id,'checks':dict.fromkeys(['pronunciation','naturalness','caption_match','no_distortion'],True)});self.assertEqual(r['approval']['activation'],'not-activated');self.assertTrue((self.s.private/'approved'/(self.id+'.wav')).exists());self.assertTrue((self.s.private/'pronunciation-regressions.json').exists())
 def test_concurrent_dictionary_edit_and_stale_audio_confirmation(self):
  rules=copy.deepcopy(self.s.rules()['rules']);next(r for r in rules if r['phrase']=='长大')['pinyin']=['chang2','da4'];self.s.save_rules('teacher',{'revision':0,'rules':rules})
  with self.assertRaises(AgentError) as e:self.s.save_rules('teacher',{'revision':0,'rules':rules})
  self.assertEqual(e.exception.status,409)
  with self.assertRaises(AgentError) as e:self.s.approve('teacher',{'id':self.id,'checks':dict.fromkeys(['pronunciation','naturalness','caption_match','no_distortion'],True)})
  self.assertEqual(e.exception.status,409)
 def test_audio_path_traversal_rejected(self):
  with self.assertRaises(AgentError):self.s.audio('teacher','../../teacher-password')
if __name__=='__main__':unittest.main()
