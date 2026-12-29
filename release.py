"""Build release.json after editing app/ and bumping app/version.txt."""
from pathlib import Path
from hashlib import sha256
import json,re,sys
root=Path(__file__).resolve().parent
def build(notes):
    files={}
    for item in sorted((root/'app').rglob('*')):
        if not item.is_file():continue
        key=item.relative_to(root/'app').as_posix()
        if not re.fullmatch(r'(?:(?:programs|bridge|validation|remotion)/)?[A-Za-z][A-Za-z0-9_-]{0,70}\.(?:py|js|jsx|cjs|css|html)|version\.txt|bridge/manifest\.json',key):raise ValueError(key)
        data=item.read_bytes().replace(b'\r\n',b'\n')
        if key.endswith('.py'):compile(data,key,'exec')
        files[key]=sha256(data).hexdigest()
    version=(root/'app/version.txt').read_text().strip()
    assert re.fullmatch(r'[78]\.\d+\.\d+',version)
    obj=dict(version=version,base='studio7-win64-v1',notes=notes,files=files)
    (root/'release.json').write_text(json.dumps(obj,indent=2)+'\n',encoding='utf8')
if __name__=='__main__':build(sys.argv[1])
