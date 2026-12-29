"""Independent update process. The editor HTTP server is never a client dependency."""
import os,sys,json,secrets,threading,time,subprocess
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from pathlib import Path
import updates7 as u

ORIGIN='http://127.0.0.1:47844'
PORT=47845
def credential(key):return u.digest(('Cutroom updates/'+key).encode())

def launcher():
    dest=u.ROOT/'Update Cutroom.cmd'
    if not dest.exists():
        u.write(dest,b'@echo off\r\ncd /d "%~dp0"\r\n"runtime\\python.exe" -E -B -X utf8 updater7.py\r\nif errorlevel 1 pause\r\n')

class Independent(u.Channel):
    def view(self):
        state=super().view()
        if u.read('pending.json'):
            state.update(phase='staged',message='Verified. Waiting for an idle restart.')
        return state
    def staged(self):
        with self.mutex:self.phase='staged'
    def request(self,d):
        op=d.get('action')
        if op=='status' or u.read('pending.json'):return self.view()
        if op not in ('check','install'):raise ValueError('Unknown update action')
        return self.launch(op,d.get('revision'),self.staged)

class Endpoint(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_POST(self):
        if (self.path!='/updates7' or self.headers.get('Origin')!=ORIGIN or
            self.headers.get('Host')!='127.0.0.1:'+str(self.server.server_port)):
            return self.send_error(403)
        status=200
        try:
            self.connection.settimeout(4)
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<=2048:raise ValueError('Invalid request size')
            d=json.loads(self.rfile.read(n))
            if not secrets.compare_digest(d.pop('key',''),self.server.secret):
                status=403;result={'error':'Wrong session'}
            else:result=self.server.channel.request(d)
        except Exception as exc:result={'error':str(exc)[:180]};status=400
        raw=json.dumps(result).encode()
        self.send_response(status)
        self.send_header('Access-Control-Allow-Origin',ORIGIN)
        self.send_header('Content-Type','application/json')
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Length',str(len(raw)))
        self.end_headers();self.wfile.write(raw)

def serve(port=PORT):
    secret=sys.stdin.readline().strip()
    if len(secret)!=64:raise ValueError('Missing update session')
    with ThreadingHTTPServer(('127.0.0.1',port),Endpoint) as server:
        server.secret=secret;server.channel=Independent()
        def watch():
            sys.stdin.read()
            server.shutdown()
        threading.Thread(target=watch,daemon=True).start()
        server.serve_forever(.2)

def follow(key,stop):
    while not stop.is_set():
        try:
            with subprocess.Popen([sys.executable,'-E','-B','-X','utf8',str(u.ROOT/'updater7.py'),'--serve'],stdin=subprocess.PIPE,cwd=u.ROOT) as child:
                try:
                    child.stdin.write((credential(key)+'\n').encode());child.stdin.flush()
                    while child.poll() is None and not stop.wait(.4):pass
                finally:
                    child.stdin.close()
                    try:child.wait(3)
                    except subprocess.TimeoutExpired:child.kill()
        except OSError:pass
        stop.wait(2)

def standalone():
    home=u.ROOT.parent/'Projects' if (u.ROOT/'portable').exists() else Path(os.environ.get('LOCALAPPDATA',Path.home()))/'Cutroom4'
    home.mkdir(exist_ok=True,parents=True)
    if os.name=='nt':
        import msvcrt
        gate=(home/'supervisor7.lock').open('a+b')
        try:msvcrt.locking(gate.fileno(),msvcrt.LK_NBLCK,1)
        except OSError:raise ValueError('Cutroom is running. Use Updates in the app, or quit after your jobs finish.')
    u.restore()
    if not u.read('pending.json'):
        print('Cutroom',u.installed(),'   Checking GitHub...')
        sha,m=u.latest()
        if u.version(m['version'])<=u.version(u.installed()):
            input('Already up to date. Press Enter to close. ');return 0
        print('Available:',m['version'],m.get('notes',''))
        if input('Install and launch Cutroom? [y/N] ').strip().lower()!='y':return 0
        print('Downloading and verifying...')
        u.stage(u.unpack(u.get(f'https://codeload.github.com/{u.REPO}/zip/{sha}',u.LIMIT),m),m)
    print('Installing and starting Cutroom. Keep this window open.')
    os.environ['PATH']=str(u.ROOT/'tools')+os.pathsep+os.environ['PATH']+os.pathsep+r'C:\ffmpeg\bin;C:\ffmpeg;C:\Program Files\Tesseract-OCR;'+str(u.ROOT/'remotion/node_modules/@remotion/compositor-win32-x64-msvc')
    trial=u.apply()
    try:
        import keeper
        return keeper.supervise(u.ROOT/'main.py',trial=trial)
    except Exception:
        if trial:u.restore()
        raise

if __name__=='__main__':
    if sys.argv[1:]==['--serve']:serve()
    else:
        try:sys.exit(standalone())
        except Exception as exc:print('Update failed:',exc);sys.exit(1)
