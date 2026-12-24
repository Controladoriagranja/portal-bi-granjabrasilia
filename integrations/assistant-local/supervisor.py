import ctypes,json,os,subprocess,time
from pathlib import Path
ROOT=Path(__file__).resolve().parent
STOP=ROOT/'stop.request'
class Memory(ctypes.Structure):
    _fields_=[('length',ctypes.c_ulong),('load',ctypes.c_ulong),('total',ctypes.c_ulonglong),('available',ctypes.c_ulonglong),('page_total',ctypes.c_ulonglong),('page_available',ctypes.c_ulonglong),('virtual_total',ctypes.c_ulonglong),('virtual_available',ctypes.c_ulonglong),('extended',ctypes.c_ulonglong)]
def free_mb():
    m=Memory();m.length=ctypes.sizeof(m);ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m));return m.available//1024//1024
def state(status,**extra):
    (ROOT/'processes.json').write_text(json.dumps({'supervisor':os.getpid(),'status':status,'free_mb':free_mb(),'required_mb':1600,**extra}),encoding='utf-8')
flags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS
out=(ROOT/'logs/model.stdout.log').open('ab');err=(ROOT/'logs/model.stderr.log').open('ab')
args=[str(ROOT/'bin/llama-server.exe'),'--model',str(ROOT/'models/Qwen3-0.6B-Q4_K_M.gguf'),'--alias','portal-bi-local','--host','127.0.0.1','--port','11435','--threads','2','--threads-batch','2','--ctx-size','6144','--parallel','1','--batch-size','128','--ubatch-size','128','--cache-type-k','q8_0','--cache-type-v','q8_0','--flash-attn','on','--sleep-idle-seconds','90','--reasoning','off','--reasoning-budget','0','--no-webui']
model=None
try:
    while not STOP.exists():
        stable=0
        while stable<2 and not STOP.exists():
            available=free_mb();stable=stable+1 if available>=1600 else 0
            state('waiting-memory');time.sleep(5)
        if STOP.exists():break
        model=subprocess.Popen(args,stdout=out,stderr=err,creationflags=flags)
        state('running',model=model.pid,threads=2,context=6144)
        print('Local model started; two CPU threads; idle unload after 90 seconds.',flush=True)
        low=0
        while model.poll()is None and not STOP.exists():
            low=low+1 if free_mb()<700 else 0
            if low>=2:
                print('Stopping only AI to protect server RAM; will wait for free memory.',flush=True);model.terminate();break
            time.sleep(5)
        if model.poll()is None:model.terminate()
        model.wait(timeout=15)
        if not STOP.exists():
            state('waiting-memory');time.sleep(15)
finally:
    if model and model.poll()is None:model.terminate()
    state('stopped')
