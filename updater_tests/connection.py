import http.client,subprocess,time,sys,shutil,json,tempfile,secrets
from pathlib import Path
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)
    for p in Path('.').glob('*.py'):shutil.copy2(p,root/p.name)
    (root/'Premiere').mkdir()
    shutil.copy2('Premiere/manifest.json',root/'Premiere/manifest.json')
    (root/'port.txt').write_text('47832')
    key=secrets.token_urlsafe(32)
    (root/'pairing.key').write_text(key)
    proc=subprocess.Popen([sys.executable,'app.py'],cwd=tmp,stdout=subprocess.PIPE)
    try:
        assert b'engine ready' in proc.stdout.readline()
        def req(addr,verb,path,host,secret):
            c=http.client.HTTPConnection(addr,47832,timeout=3)
            c.request(verb,'/'+path,'{}',{'Host':host+':47832','X-Cut':secret})
            resp=c.getresponse();resp.read();c.close();return resp.status
        for addr in ['localhost','127.0.0.1','::1']:
            host='localhost' if addr=='::1' else addr
            assert req(addr,'GET','cutroom-identity',host,'')==200
            assert req(addr,'POST','panel',host,key)==200
            assert req(addr,'POST','panel',host,'bad')==403
            assert req(addr,'POST','panel','other.invalid',key)==403
        assert req('localhost','POST','shutdown','localhost',key)==200
        assert proc.wait(timeout=8)==0
        print('IPv4, IPv6, localhost, pairing, host restrictions, clean shutdown passed')
    finally:
        if proc.poll() is None:proc.terminate();proc.wait()
