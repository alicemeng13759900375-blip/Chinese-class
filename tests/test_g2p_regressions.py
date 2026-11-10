"""Run with tts-env Python. These check actual frontend outputs, not audio correctness."""
import json,unittest
from pathlib import Path
from pronunciation import plan,kokoro_phonemes
try:
 import misaki.zh,pypinyin
 AVAILABLE=True
except ImportError:AVAILABLE=False
@unittest.skipUnless(AVAILABLE,'requires separate tts-env; run explicitly there')
class Frontend(unittest.TestCase):
 def setUp(self):self.rules=json.loads((Path(__file__).resolve().parents[1]/'config/pronunciation.json').read_text())['rules']
 def words(self,text):return kokoro_phonemes(plan(text,self.rules))[1]
 def test_must_dei_is_not_neutralized(self):
  words=self.words('我得再想想。');d=next(w for w in words if w['word']=='得');self.assertEqual(d['base'],['dei3']);self.assertEqual(d['surface'],['dei3'])
 def test_de_and_dei_and_de2_are_context_specific(self):
  words=self.words('做得好就能得到支持，我得去看看。');flat=[p for w in words for p in w['surface']];self.assertIn('de5',flat);self.assertIn('de2',flat);self.assertIn('dei3',flat)
 def test_third_tone_within_word(self):
  words=self.words('独立处理问题。');w=next(w for w in words if w['word']=='处理');self.assertEqual(w['base'],['chu3','li3']);self.assertEqual(w['surface'],['chu2','li3'])
 def test_bu_and_yi_follow_misaki_and_base_pinyin_is_preserved(self):
  words=self.words('她不放心，一个人去。');bu=next(w for w in words if '不' in w['word']);self.assertIn('bu2',bu['surface']);self.assertIn('bu4',bu['base']);yi=next(w for w in words if '一' in w['word']);self.assertIn('yi2',yi['surface'])
if __name__=='__main__':unittest.main()
