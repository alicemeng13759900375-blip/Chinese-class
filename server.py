"""Local-only teaching demo. Serves application files, never docs or source recordings."""
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, unquote
import argparse
import ipaddress
import os
import re
import json
import threading
import time
import traceback
from agent_service import AgentService, AgentError
from pairing_service import PairingService
from negotiation_service import NegotiationService,CardConflict
from speech_review_service import SpeechReviewService
_AGENT_LOCK=threading.RLock()

ROOT = Path(__file__).resolve().parent

def log_backend_error(context):
    try:
        logdir = ROOT / 'private_assets'
        logdir.mkdir(parents=True, exist_ok=True)
        with open(logdir / 'backend-error.log', 'a', encoding='utf-8') as f:
            f.write('\n==== %s [%s] ====\n' % (time.strftime('%Y-%m-%d %H:%M:%S'), context))
            f.write(traceback.format_exc())
    except Exception:
        pass

# 隧道/反代场景：用环境变量 TEACH_ALLOWED_HOSTS 追加允许的主机，逗号分隔。
# 以 "." 开头表示后缀匹配（如 .trycloudflare.com、.ngrok-free.app），否则按完整域名精确匹配。
EXTRA_HOSTS = [h.strip().lower() for h in os.environ.get('TEACH_ALLOWED_HOSTS', '').split(',') if h.strip()]

def _host_allowed(host_header, base_hosts):
    name = (host_header or '').split(':', 1)[0].strip().lower()
    if not name:
        return False
    base_names = {b.split(':', 1)[0].lower() for b in base_hosts}
    if name in base_names:
        return True
    for extra in EXTRA_HOSTS:
        if extra.startswith('.'):
            if name == extra[1:] or name.endswith(extra):
                return True
        elif name == extra:
            return True
    return False

class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)
    def agent(self):
        with _AGENT_LOCK:
            if not hasattr(self.server,'agent_service'):self.server.agent_service=AgentService(ROOT)
        return self.server.agent_service
    def api_json(self, value, status=200):
        data=json.dumps(value,ensure_ascii=False).encode()
        self.send_response(status);self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
    def api_request(self):
        port=self.server.server_address[1]
        host=self.server.server_address[0]
        hosts={f'{host}:{port}'}
        if ipaddress.ip_address(host).is_loopback:hosts|={f'127.0.0.1:{port}',f'localhost:{port}'}
        if not _host_allowed(self.headers.get('Host',''), hosts):
            raise AgentError('访问地址不在当前服务器许可范围。',403)
        origin=self.headers.get('Origin')
        if origin:
            origin_host=urlsplit(origin).hostname or ''
            if not _host_allowed(origin_host, hosts):
                raise AgentError('不接受其他网站的请求。',403)
        size=int(self.headers.get('Content-Length','0'))
        _p=urlsplit(self.path).path
        limit=28000000 if _p in ('/api/negotiation/voice','/api/negotiation/asr') else 2200000
        if size<0 or size>limit:raise AgentError('请求太大。',413)
        try:return json.loads(self.rfile.read(size)) if size else {}
        except (ValueError,UnicodeError):raise AgentError('请求格式不正确。')
    def api_dispatch(self):
        try:
            data=self.api_request();path=urlsplit(self.path).path;service=self.agent()
            token=self.headers.get('Authorization','').removeprefix('Bearer ')
            if path in ['/api/agent/chat','/api/agent/tts','/api/agent/asr','/api/agent/task'] or (path=='/api/agent/session' and self.command=='POST' and (data.get('scope') or {}).get('workflow')):raise AgentError('本章实时Agent已停用，请使用固定人物问答。',410)
            if path not in ('/api/agent/health','/api/agent/session','/api/agent/admin/login','/api/agent/admin'):
                self.workflow().guard_agent(token,data.get('role'))
            elif path=='/api/agent/session' and self.command!='POST':self.workflow().guard_agent(token)
            if self.command=='GET' and path=='/api/agent/health':result=service.health()
            elif self.command=='POST' and path=='/api/agent/session':
                if (data.get('scope') or {}).get('workflow'):result=self.workflow().bind_agent(token)
                else:result=service.create_teacher_preview(token,data.get('scope'))
            elif self.command=='GET' and path=='/api/agent/session':result=service.summary(service.session(token)['id'])
            elif self.command=='DELETE' and path=='/api/agent/session':result=service.delete(token)
            elif self.command=='POST' and path=='/api/agent/chat':
                result=service.chat(token,data.get('role'),data.get('question',''));self.workflow().guard_agent(token,data.get('role'))
            elif self.command=='POST' and path=='/api/agent/task':result=service.enter_task(token)
            elif self.command=='POST' and path=='/api/agent/consent':result=service.consent(token,data.get('consent'))
            elif self.command=='POST' and path=='/api/agent/asr':result=service.transcribe(token,data.get('wav',''))
            elif self.command=='POST' and path=='/api/agent/tts':
                raw=service.tts(token,data.get('role'),data.get('text',''));self.send_response(200);self.send_header('Content-Type','audio/wav');self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw);return
            elif self.command=='POST' and path=='/api/agent/admin/login':result=service.admin_login(data.get('password',''))
            elif self.command=='GET' and path=='/api/agent/admin':result=service.admin(token)
            else:raise AgentError('接口不存在。',404)
            self.api_json(result)
        except AgentError as e:self.api_json({'error':e.message},e.status)
        except Exception:log_backend_error('agent');self.api_json({'error':'本地服务发生错误，请切换固定剧情或重试。'},500)
    def classroom_dispatch(self):
        try:
            data=self.api_request();path=urlsplit(self.path).path
            with _AGENT_LOCK:
                if not hasattr(self.server,'pairing_service'):self.server.pairing_service=PairingService(ROOT)
            service=self.server.pairing_service;token=self.headers.get('Authorization','').removeprefix('Bearer ')
            if self.command=='GET' and path=='/api/classroom/preset-roster':
                from urllib.parse import parse_qs
                result=self.workflow().preset_roster(parse_qs(urlsplit(self.path).query).get('room',['FAMILY12'])[0])
            elif self.command=='POST' and path=='/api/classroom/register':result=service.register(data)
            elif self.command=='POST' and path=='/api/classroom/progress':result=service.progress(token,data)
            elif self.command=='GET' and path=='/api/classroom/status':result=service.status(token)
            elif self.command=='POST' and path=='/api/classroom/join':
                if not service.status(token)['self']['passed']:raise AgentError('请先完成个人复习。',403)
                raise AgentError('新版由教师配对A/B身份，请进入家庭调解室选择身份。',409)
            elif self.command=='POST' and path=='/api/classroom/cancel':result=service.cancel(token)
            elif self.command=='POST' and path=='/api/classroom/story':raise AgentError('新版调查线索只保存在各人名下，不再按旧小组合并。',409)
            elif self.command=='POST' and path=='/api/classroom/receipt':raise AgentError('新版须完成三轮协商与双方确认的结果卡。',409)
            else:raise AgentError('共享组队接口不存在。',404)
            self.api_json(result)
        except AgentError as e:self.api_json({'error':e.message},e.status)
        except Exception:log_backend_error('classroom');self.api_json({'error':'共享组队操作失败，请刷新名单重试。'},500)
    def workflow(self):
        # RLock permits lazy services to be initialized together without recursive deadlocks.
        with _AGENT_LOCK:
            if not hasattr(self.server,'pairing_service'):self.server.pairing_service=PairingService(ROOT)
            if not hasattr(self.server,'negotiation_service'):self.server.negotiation_service=NegotiationService(ROOT,self.server.pairing_service,self.agent())
        return self.server.negotiation_service
    def negotiation_dispatch(self):
        try:
            data=self.api_request();path=urlsplit(self.path).path.removeprefix('/api/negotiation/');service=self.workflow();token=self.headers.get('Authorization','').removeprefix('Bearer ')
            if self.command=='GET' and path in ('media','teacher-media'):
                from urllib.parse import parse_qs
                identity=parse_qs(urlsplit(self.path).query).get('id',[''])[0];file=service.media(token,identity,path=='teacher-media');raw=file.read_bytes();self.send_response(200);self.send_header('Content-Type','audio/wav');self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw);return
            if self.command=='GET' and path=='state':result=service.state(token)
            elif self.command=='POST' and path=='video':result=service.video(token,data)
            elif self.command=='POST' and path=='role':result=service.choose_role(token,data)
            elif self.command=='POST' and path=='inquiry-start':result=service.inquiry_start(token,data)
            elif self.command=='POST' and path=='inquiry-complete':result=service.inquiry_complete(token,data)
            elif self.command=='POST' and path=='inquiry-done':result=service.finish_inquiry(token)
            elif self.command=='POST' and path=='consent':result=service.consent(token,data.get('value'))
            elif self.command=='POST' and path=='voice':result=service.voice(token,data)
            elif self.command=='POST' and path=='message':result=service.message(token,data)
            elif self.command=='POST' and path=='asr':result=service.asr(token,data)
            elif self.command=='POST' and path=='observer-score':result=service.observer_score(data)
            elif self.command=='POST' and path=='voice-confirm':result=service.confirm_voice(token,data)
            elif self.command=='POST' and path=='round-done':result=service.ack_round(token,data)
            elif self.command=='POST' and path=='prep-ready':result=service.prep_ready(token,data)
            elif self.command=='POST' and path=='card':result=service.save_card(token,data)
            elif self.command=='POST' and path=='card-confirm':result=service.confirm_card(token,data)
            elif self.command=='POST' and path=='card-submit':result=service.confirm_card(token,data,True)
            elif self.command=='POST' and path=='teacher-state':result=service.teacher_state(token,data.get('room','FAMILY12'))
            elif self.command=='POST' and path=='teacher-action':result=service.teacher_action(token,data)
            elif self.command=='POST' and path=='project':result=service.project(token,data)
            else:raise AgentError('课堂接口不存在。',404)
            self.api_json(result)
        except CardConflict as e:self.api_json({'error':e.message,'card':e.card},409)
        except AgentError as e:
            if 'path' in locals() and path in ('voice','asr'):log_backend_error(f'{path}-reject[{e.status}] {e.message}')
            self.api_json({'error':e.message},e.status)
        except Exception:log_backend_error('negotiation');self.api_json({'error':'课堂操作失败，请保留草稿并重试。'},500)
    def do_POST(self):
        if urlsplit(self.path).path.startswith('/api/speech-review/'):
            self.speech_review_dispatch(); return
        if urlsplit(self.path).path.startswith('/api/negotiation/'):self.negotiation_dispatch()
        elif urlsplit(self.path).path.startswith('/api/classroom/'):self.classroom_dispatch()
        elif urlsplit(self.path).path.startswith('/api/agent/'):self.api_dispatch()
        else:self.send_error(404)
    def do_DELETE(self):
        if urlsplit(self.path).path.startswith('/api/negotiation/'):self.negotiation_dispatch()
        elif urlsplit(self.path).path.startswith('/api/classroom/'):self.classroom_dispatch()
        elif urlsplit(self.path).path.startswith('/api/agent/'):self.api_dispatch()
        else:self.send_error(404)
    def serve_video(self, head=False):
        path = unquote(urlsplit(self.path).path)
        base = (ROOT / 'public' / 'videos').resolve()
        file = (base / path.removeprefix('/videos/')).resolve()
        if not file.is_relative_to(base) or file.suffix not in ('.mp4', '.png', '.vtt') or not file.is_file():
            self.send_error(404); return
        size = file.stat().st_size
        start, end, code = 0, size - 1, 200
        requested = self.headers.get('Range')
        if requested:
            m = re.fullmatch(r'bytes=(\d*)-(\d*)', requested.strip())
            if not m or not any(m.groups()):
                self.send_error(416); return
            a, b = m.groups()
            if a:
                start = int(a); end = min(int(b) if b else size - 1, size - 1)
            else:
                start = max(0, size - int(b))
            if start >= size or end < start:
                self.send_response(416); self.send_header('Content-Range', f'bytes */{size}'); self.end_headers(); return
            code = 206
        self.send_response(code)
        self.send_header('Content-Type', {'.mp4':'video/mp4', '.png':'image/png', '.vtt':'text/vtt; charset=utf-8'}[file.suffix])
        self.send_header('Accept-Ranges', 'bytes')
        self.send_header('Content-Length', str(end - start + 1))
        if code == 206: self.send_header('Content-Range', f'bytes {start}-{end}/{size}')
        self.end_headers()
        if head: return
        try:
            with file.open('rb') as source:
                source.seek(start); remaining = end - start + 1
                while remaining:
                    chunk = source.read(min(65536, remaining))
                    if not chunk: break
                    self.wfile.write(chunk); remaining -= len(chunk)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def serve_story_portrait(self, head=False):
        name = urlsplit(self.path).path.removeprefix('/story-portraits/')
        if name not in ('mother.png', 'daughter.png'):
            self.send_error(404); return
        # Legacy portrait URLs now resolve to the fictional cast, never private photos.
        file = ROOT / 'app' / 'assets' / ('vn-' + name)
        if not file.is_file():
            self.send_error(404); return
        self.send_response(200)
        self.send_header('Content-Type', 'image/png')
        self.send_header('Content-Length', str(file.stat().st_size))
        self.end_headers()
        if not head: self.wfile.write(file.read_bytes())

    def speech_review_dispatch(self):
        try:
            data=self.api_request();token=self.headers.get('Authorization','').removeprefix('Bearer ')
            self.agent().require_admin(token)
            with _AGENT_LOCK:
                if not hasattr(self.server,'speech_review_service'):self.server.speech_review_service=SpeechReviewService(ROOT,self.agent())
            service=self.server.speech_review_service;path=urlsplit(self.path).path.removeprefix('/api/speech-review/')
            if self.command=='GET' and path=='state':result=service.state(token)
            elif self.command=='GET' and path=='audio':
                from urllib.parse import parse_qs
                raw=service.audio(token,parse_qs(urlsplit(self.path).query).get('id',[''])[0]);self.send_response(200);self.send_header('Content-Type','audio/wav');self.send_header('Content-Length',str(len(raw)));self.send_header('Cache-Control','private, no-store');self.end_headers();self.wfile.write(raw);return
            elif self.command=='POST' and path=='analyze':result=service.analyze(token,data)
            elif self.command=='POST' and path=='rules':result=service.save_rules(token,data)
            elif self.command=='POST' and path=='generate':result=service.generate(token,data)
            elif self.command=='POST' and path=='approve':result=service.approve(token,data)
            else:raise AgentError('语音审核接口不存在。',404)
            self.api_json(result)
        except AgentError as e:self.api_json({'error':str(e)},e.status)
        except ValueError as e:self.api_json({'error':str(e)},400)
        except Exception:log_backend_error('speech-review');self.api_json({'error':'语音审核暂不可用，正式教学语音不受影响。'},500)

    def do_GET(self):
        if urlsplit(self.path).path.startswith('/api/speech-review/'):
            self.speech_review_dispatch(); return
        if urlsplit(self.path).path.startswith('/api/negotiation/'):
            self.negotiation_dispatch(); return
        if urlsplit(self.path).path.startswith('/api/classroom/'):
            self.classroom_dispatch(); return
        if urlsplit(self.path).path.startswith('/api/agent/'):
            self.api_dispatch(); return
        if urlsplit(self.path).path.startswith('/story-portraits/'):
            self.serve_story_portrait(); return
        if unquote(urlsplit(self.path).path).startswith('/videos/'):
            self.serve_video(); return
        path = unquote(urlsplit(self.path).path)
        if path not in ('/', '/index.html') and not (path.startswith('/app/') and '..' not in path and (path.endswith(('.js', '.css', '.png', '.webp', '.wav', '.mp3', '.mp4', '.webm', '.vtt', '.woff2', '.woff')) or path in ('/app/fonts/LXGWWenKaiLite-Regular.woff2','/app/fonts/OFL.txt'))):
            self.send_error(404)
            return
        super().do_GET()
    def do_HEAD(self):
        if urlsplit(self.path).path.startswith('/story-portraits/'):
            self.serve_story_portrait(head=True); return
        if unquote(urlsplit(self.path).path).startswith('/videos/'):
            self.serve_video(head=True); return
        path = unquote(urlsplit(self.path).path)
        if path not in ('/', '/index.html') and not (path.startswith('/app/') and '..' not in path and (path.endswith(('.js', '.css', '.png', '.webp', '.wav', '.mp3', '.mp4', '.webm', '.vtt', '.woff2', '.woff')) or path in ('/app/fonts/LXGWWenKaiLite-Regular.woff2','/app/fonts/OFL.txt'))):
            self.send_error(404); return
        super().do_HEAD()
    def end_headers(self):
        _p = urlsplit(self.path).path
        _static_long = _p.endswith(('.png', '.webp', '.jpg', '.jpeg', '.gif', '.svg', '.mp4', '.webm', '.woff2', '.woff'))
        _audio = _p.endswith(('.mp3', '.wav'))
        self.send_header('Cache-Control', 'public, max-age=604800' if _static_long else ('public, max-age=300' if _audio else 'no-store'))
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('Content-Security-Policy', "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; media-src 'self' blob:; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'")
        super().end_headers()
if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--port', type=int, default=int(os.environ.get('PORT', '8765')))
    parser.add_argument('--host', default=os.environ.get('HOST', '127.0.0.1'),help='默认仅本机；局域网演示可显式指定本机私网IPv4；云平台用 0.0.0.0。')
    args = parser.parse_args()
    try:
        host=ipaddress.ip_address(args.host)
        if host.version!=4 or not (host.is_loopback or host.is_private or host.is_unspecified):raise ValueError()
    except ValueError:raise SystemExit('只允许本机/私网IPv4或 0.0.0.0，不接受主机名。')
    try:
        server = ThreadingHTTPServer((args.host, args.port), Handler)
    except OSError as error:
        raise SystemExit(f'无法启动，端口可能被占用：{error}。可使用 --port 8766。')
    print(f'教学网页已启动：http://{args.host}:{args.port}/\n共享组队已启用；默认仅本机，显式私网监听才支持同一局域网。按 Ctrl+C 结束。', flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()
