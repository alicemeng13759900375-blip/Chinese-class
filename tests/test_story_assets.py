import unittest,json,hashlib,wave,struct
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def generated():return json.loads((ROOT/'app/story-data.js').read_text().split('export const chapter=',1)[1].rstrip().removesuffix(';'))
class StoryAssets(unittest.TestCase):
 def test_voice_text_integrity(self):
  c=generated();source=json.loads((ROOT/'app/story.json').read_text())
  pairs=[(l,source['nodes'][k]['lines'][i]) for k,n in c['nodes'].items() for i,l in enumerate(n['lines'])]+[(l,source['narrations'][k]) for k,l in c['narrations'].items()]
  self.assertEqual(len(pairs),11)
  self.assertEqual(len({c['voices'][k] for k in ['mother','daughter','narrator']}),3)
  for line,original in pairs:
   self.assertEqual(line['text'],original['text'])
   digest=hashlib.sha256((c['voices'][line['speaker']]+str(c['rate'])+line['text']).encode()).hexdigest()[:10]
   self.assertIn(digest,line['audio'])
   with wave.open(str(ROOT/line['audio'].lstrip('/'))) as f:
    samples=struct.unpack('<'+'h'*(f.getnframes()*f.getnchannels()),f.readframes(f.getnframes()))
    self.assertGreater(f.getnframes()/f.getframerate(),1);self.assertGreater(max(map(abs,samples)),100)
 def test_exact_narration_and_timed_captions(self):
  c=generated()
  self.assertEqual(c['narrations']['before']['text'],'假期快到了。大学生小雨想一个人去杭州旅行两天。周五晚上，她兴冲冲地把这个想法告诉妈妈。没想到，两个人很快就吵了起来。这场争吵到底是怎么回事？让我们一起看看。')
  self.assertEqual(c['narrations']['after']['text'],'刚才的争吵让母女俩都很难过。作为调解员，你需要进一步了解她们的想法。你想先和谁聊一聊？')
  for l in c['narrations'].values():
   self.assertEqual(''.join(t['text'] for t in l['captions']),l['text']);end=0
   for t in l['captions']:self.assertGreaterEqual(t['start'],end);self.assertGreater(t['end'],t['start']);end=t['end']
   with wave.open(str(ROOT/l['audio'].lstrip('/'))) as f:self.assertGreaterEqual(f.getnframes()/f.getframerate(),end)
 def test_new_script_scope_and_privacy(self):
  c=generated();self.assertEqual(c['required'],['safety','independence']);self.assertEqual(len(c['boardSections']),3)
  self.assertIn('手机没电',c['nodes']['safety']['lines'][1]['text'])
  self.assertIn('住在哪里还没最后决定',c['nodes']['preparation']['lines'][1]['text'])
  self.assertEqual(len(c['nodes']['conversation']['lines']),3)
  self.assertTrue(all('/app/assets/vn-' in v['portrait'] for v in c['characters'].values()))
  for n in c['nodes'].values():
   for l in n['lines']:self.assertIn('用户提供',l['source'])
if __name__=='__main__':unittest.main()
