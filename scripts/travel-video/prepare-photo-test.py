"""Stage 1–3 references per role locally. No network, upload or generation calls."""
import argparse,hashlib,json,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
p=argparse.ArgumentParser()
p.add_argument('--daughter',nargs='+',required=True,type=Path)
p.add_argument('--mother',nargs='+',required=True,type=Path)
p.add_argument('--move-originals',action='store_true',help='Relocate the supplied originals after hash verification')
a=p.parse_args();private=ROOT/'private_assets/casting';private.mkdir(parents=True,exist_ok=True);private.chmod(0o700)
refs={}
for role,files in [('daughter',a.daughter),('mother',a.mother)]:
 if not 1<=len(files)<=3:raise SystemExit(f'{role}: provide 1–3 photos')
 if len(set(f.resolve() for f in files))!=len(files):raise SystemExit('Duplicate reference path')
 dest=private/role;dest.mkdir(exist_ok=True);dest.chmod(0o700);refs[role]=[]
 for i,path in enumerate(files,1):
  src=path.resolve()
  if src.suffix.lower() not in ['.jpg','.jpeg','.png','.webp'] or not src.is_file():raise SystemExit(f'Unsupported photo: {src.name}')
  digest=hashlib.sha256(src.read_bytes()).hexdigest();target=dest/f'{role}-{i:02}{src.suffix.lower()}'
  if target.exists() and hashlib.sha256(target.read_bytes()).hexdigest()!=digest:raise SystemExit(f'Existing reference differs: {target}; choose a new casting folder before replacement')
  if target.resolve()!=src:
   if a.move_originals:src.rename(target)
   else:shutil.copy2(src,target)
  target.chmod(0o600)
  if hashlib.sha256(target.read_bytes()).hexdigest()!=digest:raise SystemExit('Photo integrity verification failed')
  refs[role].append({'path':str(target.relative_to(ROOT)),'sha256':digest,'referenceOnly':True})
manifest={'roles':refs,'fictionalRoleAges':{'daughter':21,'mother':48},'appearance':'Preserve facial features, hairstyle, skin tone and glasses from references. Story ages must not imply an instruction to change facial age.','maxReferencesPerRole':3,'uploaded':False,'thirdPartyUploadAuthorized':False,'videoGenerationStarted':False,'testApproval':'pending','publicReleaseApproved':False}
(private/'casting.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n');(private/'casting.json').chmod(0o600)
print('Local private references verified; no uploads performed.')
