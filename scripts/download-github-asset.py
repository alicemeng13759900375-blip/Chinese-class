"""Download an official GitHub release asset with bounded range requests. No mirrors."""
import concurrent.futures,hashlib,json,subprocess,sys,tempfile
from pathlib import Path
meta=json.loads(Path(sys.argv[1]).read_text())
if 'assets' in meta:meta=next(a for a in meta['assets'] if a['name']==sys.argv[3])
url=meta['url']
if not url.startswith('https://api.github.com/repos/'):raise ValueError('Expected official GitHub asset API')
target=Path(sys.argv[2]);size=meta['size'];target.parent.mkdir(parents=True,exist_ok=True)
with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
 tmp=Path(tmp);headers=tmp/'headers'
 subprocess.run(['curl','--http1.1','-fsS','--connect-timeout','20','--max-time','30','-D',str(headers),'-H','Accept: application/octet-stream',url+'?download=1','-o',str(tmp/'response')],check=True)
 locations=[x.split(':',1)[1].strip() for x in headers.read_text().splitlines() if x.lower().startswith('location:')]
 if not locations:raise RuntimeError('Official download redirect unavailable')
 signed=locations[-1]
 if not signed.startswith('https://release-assets.githubusercontent.com/'):raise RuntimeError('Unexpected official asset host')
 chunk=4*1024*1024
 def part(i):
  start=i*chunk;end=min(size-1,start+chunk-1);file=tmp/f'part-{i:03}'
  subprocess.run(['curl','--http1.1','-fsSL','--connect-timeout','20','--max-time','180','--retry','1','--range',f'{start}-{end}',signed,'-o',str(file)],check=True)
  if file.stat().st_size!=end-start+1:raise RuntimeError('Invalid range length')
  return i
 count=(size+chunk-1)//chunk
 with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
  for n,_ in enumerate(pool.map(part,range(count)),1):
   if n%8==0 or n==count:print(f'{n}/{count} verified ranges',flush=True)
 staged=target.with_suffix('.staged')
 with staged.open('wb') as dest:
  for i in range(count):dest.write((tmp/f'part-{i:03}').read_bytes())
 if meta.get('digest','').startswith('sha256:') and hashlib.sha256(staged.read_bytes()).hexdigest()!=meta['digest'].split(':')[1]:raise RuntimeError('SHA256 mismatch')
 staged.replace(target)
print('Complete:',target.name,size,flush=True)
