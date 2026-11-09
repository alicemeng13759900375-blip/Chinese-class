"""Local video range/metadata serving regression; no external network."""
import http.client, importlib.util, threading, unittest
from pathlib import Path
from urllib.parse import quote
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('teaching_server',ROOT/'server.py')
server=importlib.util.module_from_spec(spec);spec.loader.exec_module(server)
class VideoHTTP(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.http=server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler)
  cls.thread=threading.Thread(target=cls.http.serve_forever,daemon=True);cls.thread.start()
 @classmethod
 def tearDownClass(cls):cls.http.shutdown();cls.http.server_close();cls.thread.join()
 def request(self,method,path,headers=None):
  c=http.client.HTTPConnection('127.0.0.1',self.http.server_address[1]);c.request(method,path,headers=headers or {});r=c.getresponse();data=r.read();result=(r.status,dict(r.getheaders()),data);c.close();return result
 def test_head(self):
  code,h,data=self.request('HEAD','/videos/travel-alone.mp4');self.assertEqual(code,200);self.assertEqual(h['Content-Type'],'video/mp4');self.assertEqual(data,b'');self.assertGreater(int(h['Content-Length']),1000000)
 def test_range_and_suffix(self):
  file=ROOT/'public/videos/travel-alone.mp4';source=file.read_bytes()
  code,h,data=self.request('GET','/videos/travel-alone.mp4',{'Range':'bytes=0-15'});self.assertEqual(code,206);self.assertEqual(data,source[:16]);self.assertEqual(h['Content-Range'],f'bytes 0-15/{len(source)}')
  code,_,data=self.request('GET','/videos/travel-alone.mp4',{'Range':'bytes=-16'});self.assertEqual(code,206);self.assertEqual(data,source[-16:])
 def test_invalid_and_traversal(self):
  code,_,_=self.request('GET','/videos/travel-alone.mp4',{'Range':'bytes=999999999-'});self.assertEqual(code,416)
  for path in ['/videos/../../server.py','/videos/%2e%2e/%2e%2e/server.py',quote('/docs/Codex项目交接说明.md')]:
   code,_,_=self.request('GET',path);self.assertEqual(code,404)
 def test_story_portraits_are_exactly_allowlisted(self):
  for role in ['mother','daughter']:
   code,h,data=self.request('GET',f'/story-portraits/{role}.png');self.assertEqual(code,200);self.assertEqual(h['Content-Type'],'image/png');self.assertEqual(data,(ROOT/f'app/assets/vn-{role}.png').read_bytes())
  for path in ['/mother.jpg','/daughter.jpg','/private_assets/photo-composite/mother-head.png','/story-portraits/../mother.jpg','/story-portraits/casting.json']:
   code,_,_=self.request('GET',path);self.assertEqual(code,404)
 def test_subtitles(self):
  code,h,data=self.request('GET','/videos/travel-alone.zh.vtt');self.assertEqual(code,200);self.assertTrue(data.startswith(b'WEBVTT'));self.assertIn('现在我还不能放心答应',data.decode())
if __name__=='__main__':unittest.main()
