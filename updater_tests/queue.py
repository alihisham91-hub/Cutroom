import json,threading,tempfile,shutil,zipfile,io
from pathlib import Path
from unittest.mock import patch,Mock
import maintenance as m
def denied(f):
    try:f()
    except (ValueError,RuntimeError):return
    raise AssertionError('expected rejection')
with tempfile.TemporaryDirectory() as td:
    d=Path(td);r=d/'engine';p=d/'registered';h=d/'Apply.py'
    (r/'Premiere').mkdir(parents=True);(r/'Browser-Companion').mkdir();p.mkdir();h.write_text("test")
    old={k:Path(k).read_bytes() for k in m.FILES}
    for k,b in old.items():(r/k).write_bytes(b)
    for k in m.PANEL:(p/k).write_bytes(old['Premiere/'+k])
    (r/'port.txt').write_text('47832');(r/'pairing.key').write_text('A'*43)
    (p/'port.txt').write_text('47832');(p/'session.txt').write_text('A'*43)
    (r/'installed-hashes.json').write_text(json.dumps(m.baseline(old)))
    def baseline():
        (d/'panel.json').write_text(json.dumps({k:m.digest((p/k).read_bytes()) for k in m.PANEL}))
    baseline()
    current=m.version(r)
    new={k:(b.replace(current.encode(),b'99.0.0') if k.startswith('Premiere/') else b) for k,b in old.items()}
    panel=old['Premiere/panel.js']
    marker=b'info.version!=='
    pos=panel.find(marker)
    if pos<0:raise AssertionError('fixture panel version guard missing')
    end=panel.find(b')',pos)
    new['Premiere/panel.js']=panel[:pos+len(marker)]+b'"99.0.0"'+panel[end:]
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w',8) as z:
        for k,b in new.items():z.writestr(k,b)
    body=buf.getvalue()
    asset=dict(name='Cutroom-99.0.0.zip',state='uploaded',size=len(body),id=1,digest='sha256:'+m.digest(body))
    def fetch(path,binary=False):
        return body if binary else json.dumps(dict(tag_name='v99.0.0',assets=[asset]))
    u=m.Updates(r);server=Mock();lock=threading.Lock()
    def cmd(op,busy=False):return u.run(op,dict(version='99.0.0'),server,dict(busy=busy),lock)
    with patch.object(m,'registered',return_value=(p,h)),patch.object(m,'fetch',fetch),patch.object(m,'premiere',return_value=False),patch.object(m.threading,'Thread'),patch.object(m.time,'sleep'),patch.object(m,'approve_panel') as approve:
        assert cmd('check')['version']=='99.0.0'
        denied(lambda:m.unpack(body+b'bad',u.ready))
        denied(lambda:cmd('queue',True))
        (r/'hardware.py').write_bytes(b'changed')
        denied(lambda:cmd('queue'))
        (r/'hardware.py').write_bytes(old['hardware.py'])
        cmd('queue');assert (r/'queued-update.zip').exists()
        cmd('cancel');assert not (r/'queued-update.zip').exists()
        cmd('check');cmd('queue')
        approve.side_effect=RuntimeError('UAC denied')
        u.wait(u.ready,new,server,lock)
        assert 'denied' in cmd('info')['last'] and m.version(r)==m.version(Path('.'))
        assert all((r/k).read_bytes()==b for k,b in old.items())
        def ok(helper,digest,setup=False):
            assert helper==h and digest==m.digest(body)
            for k in m.PANEL:(p/k).write_bytes(new['Premiere/'+k])
            baseline()
        approve.side_effect=ok;cmd('check');cmd('queue')
        u.wait(u.ready,new,server,lock)
        assert m.version(r)=='99.0.0' and not cmd('info')['queued']
        assert cmd('check')['version'] is None
        m.verify_local(r)
        assert (r/'pairing.key').read_text()=='A'*43
        print('Mock release discovery, tamper, busy, local edits, cancel, rollback, upgrade and no-op passed')
