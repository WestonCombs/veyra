import json,socket,queue
from urllib.parse import quote
from pathlib import Path
from unittest.mock import patch
import pytest
from michub.invites import parse_invite,LaunchBridge,invite_page
from michub.discovery import discover

def test_parse_browser_handoff():
 raw='http://192.168.1.20:8787/setup#code=123456&tls=8788'
 assert parse_invite('veyra://join?invite='+quote(raw,safe=''))==(raw,'https://192.168.1.20:8788','123456')
 for bad in ['file:///test','veyra://quit','https://user:pass@host/#code=123456','http://host/#code=oops']:
  with pytest.raises(ValueError):parse_invite(bad)

def test_running_app_invite_handoff(tmp_path):
 received=queue.Queue();bridge=LaunchBridge(received.put,tmp_path);bridge.start()
 try:
  assert bridge.forward('http://localhost:8787/setup#code=123456')
  assert received.get(timeout=1).endswith('123456')
  info=json.loads(bridge.path.read_text())
  with socket.create_connection(('127.0.0.1',info['port']),timeout=1) as s:
   s.sendall(b'{"token":"incorrect","invite":""}\n');assert s.recv(16)!=b'OK'
  assert received.empty()
 finally:bridge.stop();bridge.thread.join(2)

def test_browser_landing():
 page=invite_page(8788);assert 'veyra://join?invite=' in page and 'Open Veyra' in page and 'TLS_PORT' not in page

def test_udp_reset_is_not_fatal():
 class Sock:
  def __enter__(self):return self
  def __exit__(self,*a):pass
  def setsockopt(self,*a):pass
  def settimeout(self,*a):pass
  def ioctl(self,*a):pass
  def sendto(self,*a):pass
  def recvfrom(self,*a):
   if not getattr(self,'first',False):self.first=True;raise ConnectionResetError(10054,'ICMP unreachable')
   return json.dumps(dict(app='veyra',code='123456',tls=8788)).encode(),('192.168.1.20',48789)
 with patch('michub.discovery.socket.socket',return_value=Sock()):
  assert discover('123456',timeout=.01)=='https://192.168.1.20:8788'
