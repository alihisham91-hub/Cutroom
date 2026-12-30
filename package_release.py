"""Build a public release with no client configuration or local authentication files."""
import os,re,json,zipfile
from pathlib import Path
names=['Premiere/'+k for k in ('manifest.json','index.html','panel.js','Launch.cmd')]+[k+'.py' for k in 'app background bootstrap companion directors ears engines hardware maintenance media_intelligence semantic_video story_graph pacing performance pipeline references reel sound team timeline'.split()]+['graphics.jsx']+[f'Browser-Companion/{k}' for k in ('manifest.json','background.js','content.js','popup.html','popup.js','README.md')]
root=Path('cutroom')
for k in names:
    path=root/k
    if not path.resolve().is_relative_to(root.resolve()) or path.is_symlink() or not path.is_file():raise ValueError(k)
files={k:(root/k).read_bytes() for k in names}
if sum(map(len,files.values()))>8*1024*1024:raise ValueError('Package too large')
manifest=json.loads(files['Premiere/manifest.json'])
v=manifest['version']
if manifest['id']!='com.cutroom.studio.windows' or not re.fullmatch(r'(0|[1-9][0-9]{0,4})\.(0|[1-9][0-9]{0,4})\.(0|[1-9][0-9]{0,4})',v):raise ValueError('Check release version')
if os.getenv('GITHUB_REF_TYPE')=='tag' and os.getenv('GITHUB_REF_NAME')!='v'+v:raise ValueError('Tag does not match manifest')
if ('info.version!=="'+v+'"').encode() not in files['Premiere/panel.js']:raise ValueError('Update the version in panel.js')
if os.getenv('GITHUB_ACTIONS')=='true':
    import subprocess,sys
    for test in ('queue','upgrade','social','companion','reference_dossier','temporal','learning','semantic','story_graph_tests','explainer'):
        subprocess.run([sys.executable,'../updater_tests/'+test+'.py'],cwd=root,env=dict(os.environ,PYTHONPATH='.'),check=True)
    subprocess.run(['node','../updater_tests/panel.cjs'],cwd=root,check=True)
with zipfile.ZipFile('Cutroom-'+v+'.zip','w',zipfile.ZIP_DEFLATED) as z:
    for k,b in files.items():
        if k.endswith('.py'):compile(b,k,'exec')
        z.writestr(k,b)
Path('release-version.txt').write_text(v)
print('Prepared Cutroom '+v)
