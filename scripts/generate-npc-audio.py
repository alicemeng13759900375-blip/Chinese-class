"""macOS local generation, no network. Edit app/npc-lines.json then run this script."""
import json, subprocess, tempfile, hashlib, wave, math, struct
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
config=json.loads((ROOT/'app/npc-lines.json').read_text())
out=ROOT/'app/audio';out.mkdir(exist_ok=True)
def render(pair):
 key,line=pair
 digest=hashlib.sha256((config['voice']+str(config['rate'])+line['text']).encode()).hexdigest()[:10]
 target=out/f'{key}-{digest}.wav'
 if not target.exists():
  with tempfile.TemporaryDirectory() as tmp:
   src=Path(tmp)/'voice.aiff'
   subprocess.run(['say','-v',config['voice'],'-r',str(config['rate']),'-o',str(src),line['text']],check=True)
   subprocess.run(['afconvert',str(src),str(target),'-f','WAVE','-d','LEI16'],check=True)
 with wave.open(str(target)) as f:
  if f.getnframes()<f.getframerate()//2:raise RuntimeError(f'{key}: empty or truncated speech')
 return key,{**line,'src':'/app/audio/'+target.name}
with ThreadPoolExecutor(max_workers=3) as pool:result=dict(pool.map(render,config['lines'].items()))
(ROOT/'app/npc-lines.js').write_text('// Generated from npc-lines.json; run scripts/generate-npc-audio.py after editing.\nexport const npcLines='+json.dumps(result,ensure_ascii=False,indent=2)+';\n')
# Short original synthesized cues, never mixed with speech.
for name,tones in {'success':[(660,.10),(880,.14)],'retry':[(392,.16),(330,.12)],'win':[(523,.14),(659,.14),(784,.14),(1047,.32)]}.items():
 samples=[];rate=22050
 for hz,seconds in tones:
  for i in range(int(rate*seconds)):
   envelope=min(1,i/(rate*.012))*max(0,1-i/(rate*seconds))
   samples.append(int(4600*envelope*math.sin(2*math.pi*hz*i/rate)))
  samples.extend([0]*int(rate*.025))
 with wave.open(str(out/f'{name}.wav'),'wb') as f:
  f.setnchannels(1);f.setsampwidth(2);f.setframerate(rate);f.writeframes(struct.pack('<'+'h'*len(samples),*samples))
print(f'Generated and validated {len(result)} speech clips and 3 cues.')
