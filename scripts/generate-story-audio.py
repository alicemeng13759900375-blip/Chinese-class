"""Fixed local Mandarin voices. Edit app/story.json, then run on macOS. No network."""
import json,hashlib,subprocess,tempfile,wave,struct
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
chapter=json.loads((ROOT/'app/story.json').read_text());out=ROOT/'app/audio/story';out.mkdir(parents=True,exist_ok=True)
def usable(path):
 try:
  with wave.open(str(path)) as f:
   data=f.readframes(f.getnframes());samples=struct.unpack('<'+'h'*(len(data)//2),data)
   return f.getnframes()/f.getframerate()>1 and max(map(abs,samples),default=0)>100
 except (OSError,EOFError,wave.Error):return False
lines=[l for n in chapter['nodes'].values() for l in n['lines']]+list(chapter.get('narrations',{}).values())
for line in lines:
 voice=chapter['voices'][line['speaker']];digest=hashlib.sha256((voice+str(chapter['rate'])+line['text']).encode()).hexdigest()[:10]
 target=out/f"{line['id']}-{digest}.wav"
 if line.get('segments'):
  captions=[];pcm=b'';params=None;now=0
  with tempfile.TemporaryDirectory() as tmp:
   for i,text in enumerate(line['segments']):
    aiff=Path(tmp)/f'{i}.aiff';wav=Path(tmp)/f'{i}.wav'
    subprocess.run(['say','-v',voice,'-r',str(chapter['rate']),'-o',str(aiff),text],check=True)
    subprocess.run(['afconvert',str(aiff),str(wav),'-f','WAVE','-d','LEI16'],check=True)
    with wave.open(str(wav)) as f:
     if params is None:params=f.getparams()
     assert (f.getnchannels(),f.getsampwidth(),f.getframerate())==(params.nchannels,params.sampwidth,params.framerate)
     duration=f.getnframes()/f.getframerate();piece=f.readframes(f.getnframes())
    captions.append({'start':now,'end':now+duration,'text':text});pcm+=piece;now+=duration
    gap=int(params.framerate*.08);pcm+=b'\0'*(gap*params.nchannels*params.sampwidth);now+=gap/params.framerate
   with wave.open(str(target),'wb') as f:f.setparams(params);f.writeframes(pcm)
  line['captions']=captions
 elif not usable(target):
  with tempfile.TemporaryDirectory() as tmp:
   aiff=Path(tmp)/'speech.aiff'
   subprocess.run(['say','-v',voice,'-r',str(chapter['rate']),'-o',str(aiff),line['text']],check=True)
   subprocess.run(['afconvert',str(aiff),str(target),'-f','WAVE','-d','LEI16'],check=True)
 if not usable(target):raise RuntimeError('Empty speech: '+line['id'])
 line['audio']='/app/audio/story/'+target.name
(ROOT/'app/story-data.js').write_text('// Generated from story.json; run scripts/generate-story-audio.py after editing.\nexport const chapter='+json.dumps(chapter,ensure_ascii=False,indent=2)+';\n')
print(f'Validated {len(lines)} clips, including 2 narrations with timed Chinese captions.')
