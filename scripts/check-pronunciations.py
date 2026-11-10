"""Run default and teacher-confirmed phrase/context regression checks; no audio generation."""
import json,sys
from pathlib import Path
root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root))
from pronunciation import plan
p=root/'private_assets/speech-review/pronunciation-overrides.json'
rules=json.loads(p.read_text() if p.exists() else (root/'config/pronunciation.json').read_text())['rules']
fixtures=root/'private_assets/speech-review/pronunciation-regressions.json';cases=json.loads(fixtures.read_text()) if fixtures.exists() else {}
defaults=json.loads((root/'config/pronunciation-regressions.json').read_text());teacher_count=len(cases);cases={**defaults,**cases}
fail=[]
for key,case in cases.items():
 actual={r['phrase']:r['pinyin'] for r in plan(case['text'],rules)['matches']}
 for phrase,expected in case['expected'].items():
  if actual.get(phrase)!=expected:fail.append({'case':key,'phrase':phrase,'expected':expected,'actual':actual.get(phrase)})
print(json.dumps({'default_cases':len(defaults),'teacher_cases':teacher_count,'failures':fail,'notice':'配置回归不能替代声学试听，也不证明发音自然。'},ensure_ascii=False,indent=2));sys.exit(bool(fail))
