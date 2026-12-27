import http.client,shutil,subprocess,os,time
def online():
    conn=http.client.HTTPConnection('127.0.0.1',11434,timeout=2)
    try:
        conn.request('GET','/api/version')
        return conn.getresponse().status==200
    except (OSError,http.client.HTTPException):return False
    finally:conn.close()

def start_ollama():
    exe=shutil.which('ollama')
    if exe and not online():
        env=dict(os.environ,OLLAMA_HOST='127.0.0.1:11434')
        try:
            subprocess.Popen([exe,'serve'],env=env,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        except OSError:return
        for _ in range(12):
            if online():return
            time.sleep(.4)
