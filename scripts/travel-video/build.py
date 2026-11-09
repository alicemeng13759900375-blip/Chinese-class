"""macOS local-only video build. No external services or paid APIs."""
import json, math, os, shutil, struct, subprocess, wave
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
source=Path(__file__).resolve().parent
work=ROOT/'work/travel-video';work.mkdir(parents=True,exist_ok=True)
public=ROOT/'public/videos';public.mkdir(parents=True,exist_ok=True)
story=json.loads((source/'story.json').read_text());clips=[];now=3.0
for i,line in enumerate(story['clips']):
 aiff=work/f'{i}.aiff';wav=work/f'{i}.wav'
 subprocess.run(['say','-v',story['voices'][line['speaker']],'-r',str(story['rate']),'-o',str(aiff),line['text']],check=True)
 subprocess.run(['afconvert',str(aiff),str(wav),'-f','WAVE','-d','LEI16'],check=True)
 with wave.open(str(wav)) as f:
  rate=f.getframerate();channels=f.getnchannels();duration=f.getnframes()/rate;raw=f.readframes(f.getnframes())
  pcm=struct.unpack('<'+'h'*(len(raw)//2),raw)
 if duration<.5:raise RuntimeError('Empty voice file')
 win=int(rate*.05)*channels;env=[]
 for offset in range(0,len(pcm),win):
  part=pcm[offset:offset+win];env.append(math.sqrt(sum(x*x for x in part)/len(part))/10000)
 clips.append({**line,'file':str(wav),'start':now,'duration':duration,'envelope':env});now+=duration+.55
 timeline={}
timeline={**story,'clips':clips,'duration':max(story['duration'],now+4)}
(work/'timeline.json').write_text(json.dumps(timeline,ensure_ascii=False,indent=2))
cache=work/'swift-cache';cache.mkdir(exist_ok=True)
env={**os.environ,'CLANG_MODULE_CACHE_PATH':str(work/'clang-cache')}
subprocess.run(['swift','-module-cache-path',str(cache),str(source/'render.swift'),str(work)],env=env,check=True)
shutil.copy2(work/'travel-alone.mp4',public/'travel-alone.mp4')
shutil.copy2(work/'frame-48.png',public/'travel-alone-poster.png')
def stamp(t):
 ms=round(t*1000);return f'{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02}.{ms%1000:03}'
vtt='WEBVTT\n\n'
for i,c in enumerate(clips):vtt+=f"{i+1}\n{stamp(c['start'])} --> {stamp(c['start']+c['duration'])}\n{'女儿' if c['speaker']=='daughter' else '妈妈'}：{c['text']}\n\n"
(public/'travel-alone.zh.vtt').write_text(vtt)
print('Ready:',public/'travel-alone.mp4')
