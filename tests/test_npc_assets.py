"""Validate generated speech matches captions, non-silent PCM and short cue lengths."""
import hashlib, json, struct, unittest, wave
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class NpcAssets(unittest.TestCase):
 def test_all_captions_match_generated_files(self):
  cfg=json.loads((ROOT/'app/npc-lines.json').read_text())
  js=(ROOT/'app/npc-lines.js').read_text()
  generated=json.loads(js.split('export const npcLines=',1)[1].strip().removesuffix(';'))
  self.assertEqual(set(cfg['lines']),set(generated))
  for key,line in cfg['lines'].items():
   with self.subTest(key=key):
    actual=generated[key]
    self.assertEqual(line['text'],actual['text']);self.assertEqual(line['npc'],actual['npc'])
    digest=hashlib.sha256((cfg['voice']+str(cfg['rate'])+line['text']).encode()).hexdigest()[:10]
    self.assertEqual(Path(actual['src']).name,f'{key}-{digest}.wav')
    with wave.open(str(ROOT/actual['src'].lstrip('/'))) as f:
     self.assertEqual(f.getsampwidth(),2)
     frames=f.readframes(f.getnframes());samples=struct.unpack('<'+'h'*(len(frames)//2),frames)
     self.assertGreater(max(map(abs,samples)),100)
     self.assertGreater(f.getnframes()/f.getframerate(),.5)
 def test_feedback_coverage(self):
  cfg=json.loads((ROOT/'app/npc-lines.json').read_text())['lines']
  for id in [*[f'm{i}' for i in range(4)],*[f's{i}' for i in range(3)],*[f'd{i}' for i in range(4)]]:
   for kind in ['prompt','correct','wrong']:self.assertIn(f'{id}-{kind}',cfg)
  for id in [*[f's{i}-{k}' for i in range(3) for k in ['prompt','correct','wrong']]]:self.assertEqual(cfg[id]['npc'],'tian')
 def test_short_distinct_cues(self):
  content=[]
  for key in ['success','retry','win']:
   file=ROOT/'app/audio'/f'{key}.wav';content.append(file.read_bytes())
   with wave.open(str(file)) as f:self.assertLess(f.getnframes()/f.getframerate(),3)
  self.assertEqual(len(set(content)),3)
if __name__=='__main__':unittest.main()
