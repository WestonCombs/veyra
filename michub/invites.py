"""Clickable invites and authenticated loopback forwarding to the running app."""
import json,os,secrets,socket,threading,sys
from pathlib import Path
from urllib.parse import urlsplit,parse_qs

def parse_invite(value):
 if len(value)>4096:raise ValueError('Invite is too long.')
 u=urlsplit(value)
 if u.scheme=='veyra':
  if u.netloc!='join':raise ValueError('Invalid Veyra invite.')
  value=parse_qs(u.query).get('invite',[''])[0];u=urlsplit(value)
 q=parse_qs(u.fragment);code=q.get('code',[''])[0]
 if u.scheme not in ('http','https') or not u.hostname or u.username or u.password or len(code)!=6 or not code.isdigit():raise ValueError('Use a complete Veyra invite link with a six-digit room code.')
 port=int(q.get('tls',[str(u.port or 8788) if u.scheme=='https' else '8788'])[0])
 if not 1<=port<=65535:raise ValueError('Invalid host port.')
 host='['+u.hostname+']' if ':' in u.hostname else u.hostname
 return value,f'https://{host}:{port}',code

def register_protocol():
 import winreg
 with winreg.CreateKey(winreg.HKEY_CURRENT_USER,r'Software\Classes\veyra') as k:
  winreg.SetValueEx(k,'',0,winreg.REG_SZ,'URL:Veyra room invite');winreg.SetValueEx(k,'URL Protocol',0,winreg.REG_SZ,'')
 with winreg.CreateKey(winreg.HKEY_CURRENT_USER,r'Software\Classes\veyra\shell\open\command') as k:
  command=f'"{sys.executable}" "%1"' if getattr(sys,'frozen',False) else f'"{sys.executable}" "{Path(__file__).resolve().parent.parent / "desktop_app.py"}" "%1"'
  winreg.SetValueEx(k,'',0,winreg.REG_SZ,command)

class LaunchBridge:
 def __init__(self,notify,folder=None):
  self.notify=notify;self.folder=Path(folder) if folder else Path(os.environ.get('LOCALAPPDATA','.'))/'CancelGroupMics';self.path=self.folder/'launch.json';self.done=threading.Event();self.sock=None
 def forward(self,invite=''):
  try:
   info=json.loads(self.path.read_text())
   with socket.create_connection(('127.0.0.1',info['port']),timeout=1) as s:
    s.sendall((json.dumps({'token':info['token'],'invite':invite})+'\n').encode());return s.recv(16)==b'OK'
  except (OSError,ValueError,KeyError):return False
 def start(self):
  self.token=secrets.token_urlsafe(32);self.sock=socket.socket();self.sock.bind(('127.0.0.1',0));self.sock.listen();self.sock.settimeout(.25)
  self.folder.mkdir(parents=True,exist_ok=True);self.path.write_text(json.dumps({'token':self.token,'port':self.sock.getsockname()[1]}))
  self.thread=threading.Thread(target=self.run,daemon=True);self.thread.start()
 def run(self):
  while not self.done.is_set():
   try:c,_=self.sock.accept()
   except socket.timeout:continue
   except OSError:return
   with c:
    try:
     c.settimeout(1);data=b''
     while b'\n' not in data and len(data)<8192:
      chunk=c.recv(4096)
      if not chunk:break
      data+=chunk
     msg=json.loads(data)
     if not secrets.compare_digest(str(msg.get('token','')),self.token):continue
     invite=msg.get('invite','')
     if invite:invite=parse_invite(invite)[0]
     self.notify(invite);c.sendall(b'OK')
    except (OSError,ValueError,TypeError):pass
 def stop(self):
  self.done.set()
  if self.sock:self.sock.close()
  try:
   if json.loads(self.path.read_text()).get('token')==self.token:self.path.unlink()
  except (OSError,ValueError):pass

def invite_page(tls_port):
 return '''<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1"><title>Join Veyra</title><style>body{background:#050b08;color:#e1f8e8;font:18px system-ui;max-width:600px;margin:12vh auto;padding:24px}h1{color:#68ff8c}a{display:inline-block;padding:16px 28px;background:#194a2b;color:#a9ffbe;border-radius:8px;text-decoration:none}p{line-height:1.6}code{overflow-wrap:anywhere}</style></head><body><h1>Join your Veyra room.</h1><p id="status">Join in the Veyra Windows app. No account is needed.</p><a id="open" href="#">Open Veyra</a><p>Allow your browser to open Veyra if prompted. If it doesn’t open, copy this page’s full address and paste it into the Windows app.</p><p>Get the host’s exported public .crt separately through a channel you trust and select it in Settings → Advanced audio &amp; connection. Then choose your microphone and enter the room. You’ll join muted.</p><script>
const q=new URLSearchParams(location.hash.slice(1));const code=q.get('code');
if(!/^\\d{6}$/.test(code||'')){document.getElementById('status').textContent='This invite is missing its room code. Ask your host to copy a new invite.';document.getElementById('open').remove();}
else{q.set('tls',q.get('tls')||'TLS_PORT');const invite=location.origin+'/setup#'+q.toString();document.getElementById('open').href='veyra://join?invite='+encodeURIComponent(invite);}
</script></body></html>'''.replace('TLS_PORT',str(tls_port))
