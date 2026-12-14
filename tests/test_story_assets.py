import unittest,json,hashlib,wave
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def generated():return json.loads((ROOT/'app/story-data.js').read_text().split('export const chapter=',1)[1].rstrip().removesuffix(';'))
class StoryAssets(unittest.TestCase):
 def test_fixed_voice_text_integrity_and_model_voices(self):
  cfg=json.loads((ROOT/'app/fixed-inquiry.json').read_text());manifest=json.loads((ROOT/'app/audio/fixed-inquiry/manifest.json').read_text());self.assertEqual(len(manifest),10)
  expected={q['id']:q['answer'] for c in cfg['characters'].values() for q in c['questions']};expected.update({n['id']:n['text'] for n in cfg['narrations'].values()})
  for m in manifest:
   self.assertEqual(m['text'],expected[m['id']]);f=ROOT/m['audio'].lstrip('/');self.assertEqual(hashlib.sha256(f.read_bytes()).hexdigest(),m['sha256'])
   with wave.open(str(f)) as w:self.assertEqual(w.getframerate(),24000);self.assertGreater(w.getnframes(),24000)
  self.assertEqual(len({m['voice'] for m in manifest}),3)
 def test_current_narration_and_video_source(self):
  c=generated();self.assertEqual(c['video'],'/videos/travel-alone.mp4');self.assertAlmostEqual(c['videoDuration'],15.072,places=2)
  self.assertEqual(c['narrations']['after']['text'],'母女俩不欢而散。你已经知道她们为什么争吵，但事情似乎没有这么简单。作为家庭调解员，你想先和谁聊一聊？')
  self.assertNotIn('杭州',c['narrations']['before']['text']);self.assertNotIn('手机没电',json.dumps(c,ensure_ascii=False));self.assertTrue((ROOT/'public/videos/travel-alone-cartoon.mp4').exists())
  for n in c['narrations'].values():self.assertEqual(''.join(t['text'] for t in n['captions']),n['text'])
 def test_eight_authored_questions_are_not_video_facts(self):
  c=generated();self.assertEqual(len(c['nodes']),8);self.assertEqual(len(c['knownFacts']),4)
  for role in ['mother','daughter']:self.assertEqual(sum(n['role']==role for n in c['nodes'].values()),4)
  for node in c['nodes'].values():self.assertIn('不是原视频事实或教材原文',node['lines'][1]['source'])
