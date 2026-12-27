import json,os,re,zipfile
from pathlib import Path
FILES=['Premiere/manifest.json', 'Premiere/index.html', 'Premiere/panel.js', 'Premiere/Launch.cmd', 'app.py', 'background.py', 'bootstrap.py', 'directors.py', 'ears.py', 'engines.py', 'hardware.py', 'maintenance.py', 'pacing.py', 'performance.py', 'pipeline.py', 'reel.py', 'sound.py', 'team.py', 'timeline.py', 'graphics.jsx']
src=Path("cutroom")
v=json.loads((src/"Premiere/manifest.json").read_bytes())["version"]
if not re.fullmatch(r"[0-9]+[.][0-9]+[.][0-9]+",v) or "v"+v!=os.environ["GITHUB_REF_NAME"]:raise SystemExit("Tag and manifest version must agree")
if ("Cutroom "+v) not in (src/"Premiere/panel.js").read_text(encoding="utf8"):raise SystemExit("Update panel version label")
with zipfile.ZipFile("Cutroom-"+v+".zip","w",zipfile.ZIP_DEFLATED) as z:
    for f in FILES:
        data=(src/f).read_bytes()
        if f.endswith(".py"):compile(data,f,"exec")
        z.writestr(f,data)
