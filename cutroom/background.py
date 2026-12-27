"""On-demand engine entry point. No scheduled task or login service."""
import os, sys, runpy, time, traceback, subprocess, shutil, json
from pathlib import Path
root=Path(__file__).resolve().parent
os.chdir(root)
if __name__=='__main__':
    log=open(root/'engine.log','a',encoding='utf8',buffering=1)
    sys.stderr=sys.stdout=log
    try:
        print(time.ctime(),'Engine starting')
        paths=json.loads((root/'tools.json').read_text(encoding='utf8'))
        os.environ['PATH']=os.pathsep.join([str(root/'bin'),*paths,os.environ['PATH']])
        if os.name=='nt':
            class BackgroundProcess(subprocess.Popen):
                def __init__(self,*args,**kwargs):
                    kwargs['creationflags']=kwargs.get('creationflags',0)|subprocess.CREATE_NO_WINDOW
                    super().__init__(*args,**kwargs)
            subprocess.Popen=BackgroundProcess
        from bootstrap import start_ollama
        start_ollama()
        runpy.run_path(str(root/'app.py'),run_name='__main__')
    except BaseException:
        traceback.print_exc()
        sys.exit(1)
