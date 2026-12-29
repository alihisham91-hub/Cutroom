"""Local durable state and Windows child-process containment."""
import os,sys,time,json,threading,tempfile,subprocess
from pathlib import Path

def save(path,value):
    path=Path(path)
    data=json.dumps(value,ensure_ascii=False,allow_nan=False).encode()
    fd,tmp=tempfile.mkstemp(dir=path.parent,prefix='.'+path.name,suffix='.tmp')
    try:
        with os.fdopen(fd,'wb') as f:
            f.write(data);f.flush();os.fsync(f.fileno())
        for delay in (.02,.05,.1,.2,.4,.8,None):
            try:os.replace(tmp,path);break
            except PermissionError:
                if delay is None:raise
                time.sleep(delay)
    finally:
        try:os.unlink(tmp)
        except OSError:pass

def event(home,kind,**fields):
    try:
        path=Path(home)/'diagnostics.ndjson'
        if path.exists() and path.stat().st_size>4_000_000:path.replace(path.with_suffix('.old'))
        with path.open('a',encoding='utf8') as f:
            f.write(json.dumps(dict(at=time.time(),pid=os.getpid(),event=kind,**fields))+'\n')
    except OSError:pass

def contain(proc):
    if os.name!='nt':return None
    import ctypes as c
    from ctypes import wintypes as w
    k=c.WinDLL('kernel32',use_last_error=True)
    H=w.HANDLE
    k.CreateJobObjectW.argtypes=[c.c_void_p,w.LPCWSTR];k.CreateJobObjectW.restype=H
    k.SetInformationJobObject.argtypes=[H,w.INT,c.c_void_p,w.DWORD]
    k.AssignProcessToJobObject.argtypes=[H,H]
    k.CloseHandle.argtypes=[H]
    class Basic(c.Structure):
        _fields_=[('process',c.c_int64),('job',c.c_int64),('flags',w.DWORD),('min',c.c_size_t),('max',c.c_size_t),('count',w.DWORD),('affinity',c.c_size_t),('priority',w.DWORD),('sched',w.DWORD)]
    class Extended(c.Structure):
        _fields_=[('basic',Basic),('io',c.c_uint64*6),('limits',c.c_size_t*4)]
    h=k.CreateJobObjectW(None,None)
    info=Extended();info.basic.flags=0x2000
    if h and k.SetInformationJobObject(h,9,c.byref(info),c.sizeof(info)) and k.AssignProcessToJobObject(h,int(proc._handle)):
        return lambda:k.CloseHandle(h)
    if h:k.CloseHandle(h)
    return None

def terminate(proc,close=None):
    if close:close()
    elif proc.poll() is None:
        try:
            if os.name=='nt':subprocess.run(['taskkill','/PID',str(proc.pid),'/T','/F'],timeout=4,capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW)
            else:
                import signal
                if os.getpgid(proc.pid)==proc.pid:os.killpg(proc.pid,signal.SIGKILL)
                else:proc.kill()
        except (OSError,subprocess.TimeoutExpired):pass
    try:proc.wait(3)
    except subprocess.TimeoutExpired:proc.kill();proc.wait(3)
