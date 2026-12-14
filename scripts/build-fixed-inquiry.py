"""Publish reusable fixed speech from local worker results; does not synthesize or activate other voices."""
import argparse,hashlib,json,shutil,sys
from pathlib import Path
root=Path(__file__).resolve().parents[1]
def publish(result_path):
 cfg=json.loads((root/'app/fixed-inquiry.json').read_text());rows=json.loads(Path(result_path).read_text())['results'];by={r.get('sample',{}).get('id'):r for r in rows if 'error' not in r};folder=root/'app/audio/fixed-inquiry';folder.mkdir(parents=True,exist_ok=True);manifest=[]
 entries=[(q,'answer') for c in cfg['characters'].values() for q in c['questions']]+[(n,'text') for n in cfg['narrations'].values()]
 for q,textkey in entries:
  r=by[q['id']]
  if r['sample']['text']!=q[textkey]:raise ValueError('台词已变更，不能复用不一致的音频：'+q['id'])
  source=root/'private_assets/speech-review/audio'/(r['id']+'.wav');filename=q['id']+'-'+r['id'][:10]+'.wav';shutil.copy2(source,folder/filename);q['audio']='/app/audio/fixed-inquiry/'+filename;q['duration']=r['duration'];manifest.append({'id':q['id'],'text':q[textkey],'audio':q['audio'],'voice':r['voice'],'engine':r['engine'],'duration':r['duration'],'sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'source':r['source'],'asr_text':r.get('asr_text'),'human_review':'pending'})
 (root/'app/fixed-inquiry.json').write_text(json.dumps(cfg,ensure_ascii=False,indent=2)+'\n');(root/'app/fixed-inquiry-data.js').write_text('// Generated from fixed-inquiry.json; no real-time model calls.\nexport const fixedInquiry='+json.dumps(cfg,ensure_ascii=False,indent=2)+';\n');(folder/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
if __name__=='__main__':publish(sys.argv[1])
