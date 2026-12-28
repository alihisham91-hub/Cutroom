"""Run from cutroom with PYTHONPATH=. No live application or privileged writes."""
import tempfile,zipfile,json,io,sys
from pathlib import Path
from unittest.mock import patch
import maintenance as m

def fixture(v):
    current=m.version(Path('.'))
    return {k:(Path(k).read_bytes().replace(current.encode(),v.encode()) if k.startswith('Premiere/') else Path(k).read_bytes()) for k in m.FILES}

def upgrade(v,setup=False,fail=False):
    files=fixture(v)
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w') as z:
        for k,b in files.items():z.writestr(k,b)
    archive=buf.getvalue()
    item=dict(version=v,digest='sha256:'+m.digest(archive),size=len(archive))
    (r/'queued-update.zip').write_bytes(archive)
    try:m.unpack(archive+b'x',item)
    except ValueError:pass
    else:raise AssertionError('tamper check failed')
    old=m.version(r)
    def approve(path,sha,install):
        assert sha==m.digest(archive) and install==setup and path==helper
        with patch.object(m,'__file__',m.__file__ if setup else str(helper)):
            m.panel_install(panel,helper,files,v,setup)
    def write(path,data):
        if path==r/'background.py':seen.append(path)
        if fail and path==panel/'panel.js' and data==files['Premiere/panel.js']:raise OSError('locked')
        atomic(path,data)
    seen=[]
    with patch.object(m,'registered',return_value=(panel,helper)),patch.object(m,'premiere',return_value=False),patch.object(m,'approve_panel',approve),patch.object(m,'write_atomic',write):
        try:m.apply_release(r,m.unpack(archive,item),item,setup)
        except OSError as exc:
            assert fail and str(exc)=='locked'
        else:assert not fail
        assert seen==[r/'background.py']*(2 if fail else 1)
        m.verify_local(r,setup=setup and fail)
        assert m.version(r)==(old if fail else v)
        assert (panel/'session.txt').read_bytes()==(r/'pairing.key').read_bytes()
        assert json.loads((up/'panel.json').read_bytes())=={n:m.digest((panel/n).read_bytes()) for n in m.PANEL}
        assert helper.exists()==(not setup or not fail)

atomic=m.write_atomic
for start in ['2.7.0','2.7.1','2.7.2','3.0.20']:
    with tempfile.TemporaryDirectory() as td:
        d=Path(td);r=d/'engine';panel=d/'registered';up=d/'updates';helper=up/'Apply.py'
        (r/'Premiere').mkdir(parents=True);(r/'Browser-Companion').mkdir();panel.mkdir();up.mkdir()
        source=Path('../Cutroom-'+start+'.zip')
        if source.exists():
            with zipfile.ZipFile(source) as z:old={k:z.read(k) for k in m.FILES}
        else:old=fixture(start)
        for k,b in old.items():(r/k).write_bytes(b)
        for k in m.PANEL:(panel/k).write_bytes(old['Premiere/'+k])
        for path in [panel/'port.txt',r/'port.txt']:path.write_text('47832')
        for path in [panel/'session.txt',r/'pairing.key']:path.write_text('A'*43)
        (r/'installed-hashes.json').write_text(json.dumps(m.baseline(old)))
        (up/'panel.json').write_text(json.dumps({k:m.digest((panel/k).read_bytes()) for k in m.PANEL}))
        here=m.version(Path('.'))
        upgrade(here,True,True);upgrade(here,True)
        upgrade('99.0.0',False,True);upgrade('99.0.0')
        print('Migration, failed writes, rollback, normal upgrade and pairing passed',start)
