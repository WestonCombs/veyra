"""In-process host capture: no WebSocket, PCM codec or clock probes."""
import threading,time,secrets,sys,ctypes
import numpy as np
from .audio import RATE,BLOCK,db
from .machine_identity import machine_identity
from .noise_filter import suppress_clicks

class LocalSender:
 def __init__(self,hub,notify):
  self.hub=hub;self.notify=notify;self.thread=None;self.done=threading.Event();self.id=secrets.token_hex(8);self.changed=threading.Event();self.device=None
 def start(self,address,code,name,device):
  self.hub.mixer.add(self.id,name,machine=machine_identity(code),peer="local",local=True)
  self.thread=threading.Thread(target=self.run,args=(device,),daemon=True);self.thread.start()
 def stop(self):
  self.done.set()
  self.changed.set()
 def select_device(self,device):
  self.device=device
  self.changed.set()
 def run(self,device):
  initialized=sys.platform=='win32' and ctypes.windll.ole32.CoInitializeEx(None,0) in (0,1)
  try:
   self.device=device if self.device is None else self.device
   while not self.done.is_set():
    self.changed.clear()
    device=self.device
    self.capture(device)
    with self.hub.mixer.lock:
     d=self.hub.mixer.devices[self.id]
     d.packets.clear()
     d.last_end=0
     d.last_received=0
     d.level_db=-90
  except Exception as e:self.notify('status',str(e))
  finally:
   self.hub.mixer.remove(self.id)
   if initialized:ctypes.windll.ole32.CoUninitialize()
   self.notify('ended',None)
 def capture(self,device):
   import sounddevice as sd
   rate=int(sd.query_devices(device,'input')['default_samplerate'])
   def callback(data,frames,timing,status):
    samples=data[:,0]
    if rate!=RATE:samples=np.interp(np.arange(BLOCK)*rate/RATE,np.arange(len(samples)),samples).astype(np.float32)
    else:samples=samples.copy()
    now=time.perf_counter()*1000;age=timing.currentTime-timing.inputBufferAdcTime
    stamp=now-(age*1000 if 0<=age<1 else 0)
    m=self.hub.mixer
    with m.lock:
     d=m.devices.get(self.id)
     if not d:return
     d.push(stamp,samples,now)
     if not d.muted and not m.master_muted:m.media.publish(b'L',d.id,samples)
     if m.direct_mode():
      output=samples*(10**(d.gain_db/20)) if d.gain_db else samples
      if d.muted or m.master_muted:output=np.zeros_like(samples)
      else:
       if d.suppress_noise:output=suppress_clicks(output)
       output=np.clip(output,-.98,.98)
      d.level_db=db(samples);m.output_db=db(output);m.active=None if d.muted or m.master_muted else d.id
      m.output_source=m.active if m.output_db>-90 else None
      if m.output_source is not None:m.last_routed_source=m.output_source
      self.hub.output.feed(output)
      if getattr(self.hub.output,'stream',None) is not None:m.media.publish(b'T',m.output_source,output)
   with sd.InputStream(device=device,samplerate=rate,blocksize=round(rate*.02),channels=1,dtype='float32',callback=callback):
    self.notify('status','Local microphone connected')
    while not self.done.is_set() and not self.changed.wait(.25):pass
