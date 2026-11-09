"""Local photo-head composite, reusing the original timeline and encoded audio.
Usage: python3 scripts/travel-video/build-photo.py [--stills] [--refresh-heads]
No network requests, speech regeneration or paid APIs. Photos remain private.
"""
import argparse, json, os, shutil, subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
SOURCE=Path(__file__).resolve().parent
PRIVATE=ROOT/'private_assets/photo-composite'
p=argparse.ArgumentParser();p.add_argument('--stills',action='store_true');p.add_argument('--refresh-heads',action='store_true');a=p.parse_args()
for name in ['timeline.json','original-vector.mp4']:
 if not (PRIVATE/name).is_file():raise SystemExit(f'Missing private build input: {name}; do not regenerate the original script or audio.')
work=ROOT/'work/photo-composite';work.mkdir(parents=True,exist_ok=True)
shutil.copy2(PRIVATE/'timeline.json',work/'timeline.json')
env={**os.environ,'CLANG_MODULE_CACHE_PATH':str(work/'clang-cache'),'TRAVEL_PHOTO_HEADS':str(PRIVATE),'TRAVEL_SOURCE_VIDEO':str(PRIVATE/'original-vector.mp4')}
swift=['swift','-module-cache-path',str(work/'swift-cache')]
if a.refresh_heads:
 subprocess.run([*swift,str(SOURCE/'cutouts.swift'),str(ROOT),str(PRIVATE)],env=env,check=True)
for role in ['mother','daughter']:
 if not (PRIVATE/f'{role}-head.png').is_file():raise SystemExit('Missing private cutout: '+role)
if a.stills:env['TRAVEL_STILLS_ONLY']='1'
subprocess.run([*swift,str(SOURCE/'render.swift'),str(work)],env=env,check=True)
if not a.stills:
 public=ROOT/'public/videos'
 # Replace only the video and its matching poster; keep existing VTT unchanged.
 shutil.copy2(work/'travel-alone.mp4',public/'travel-alone.mp4')
 shutil.copy2(work/'frame-48.png',public/'travel-alone-poster.png')
print('Ready:',work if a.stills else public/'travel-alone.mp4')
