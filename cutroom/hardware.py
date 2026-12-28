"""Local inventory. No serials, host names or network calls outside Ollama loopback."""
import csv, json, os, platform, subprocess
from pathlib import Path
G=1024**3
def read(*args):
    try:
        return subprocess.check_output(args,stderr=subprocess.DEVNULL,timeout=10).decode('utf-8-sig',errors='replace').strip()
    except (OSError,subprocess.SubprocessError):return ''

def nvidia():
    raw=read('nvidia-smi','--query-gpu=name,memory.total,memory.free','--format=csv,noheader,nounits')
    cards=[]
    for line in csv.reader(raw.splitlines()):
        try:
            name,total,free=line
            cards.append(dict(name=name.strip(),total=round(float(total)/1024,2),free=round(float(free)/1024,2)))
        except (TypeError,ValueError):pass
    return cards

WIN=r"""
[Console]::OutputEncoding=[Text.Encoding]::UTF8
$ErrorActionPreference='SilentlyContinue'
$os=Get-CimInstance Win32_OperatingSystem
$cpu=(Get-CimInstance Win32_Processor | Select-Object -First 1).Name
$cards=@(Get-ChildItem 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}' | Where-Object {$_.PSChildName -match '^[0-9]{4}$'} | Get-ItemProperty)
$gpu=@(foreach ($v in (Get-CimInstance Win32_VideoController)) {
 $r=$cards | Where-Object {$_.DriverDesc -eq $v.Name} | Select-Object -First 1
 $bytes=$r.'HardwareInformation.qwMemorySize'
 if($bytes -is [byte[]]){$bytes=[BitConverter]::ToUInt64($bytes,0)}
 [PSCustomObject]@{name=$v.Name;total=[Math]::Round(([double]$bytes/1GB),2);free=$null}
})
[PSCustomObject]@{cpu=$cpu;ram=[Math]::Round(($os.TotalVisibleMemorySize/1MB),1);available=[Math]::Round(($os.FreePhysicalMemory/1MB),1);cards=$gpu} | ConvertTo-Json -Depth 4 -Compress
"""
def detect():
    info=dict(cpu=platform.processor() or platform.machine(),threads=os.cpu_count(),system=platform.system(),ram=0,available=0,cards=[])
    try:
        if os.name=='nt':
            info.update(json.loads(read('powershell.exe','-NoProfile','-NonInteractive','-Command',WIN)))
        elif platform.system()=='Darwin':
            info['ram']=round(int(read('sysctl','-n','hw.memsize'))/G,1)
            info['cpu']=read('sysctl','-n','machdep.cpu.brand_string')
            if platform.machine()=='arm64':
                info['cards']=[dict(name='Apple unified memory',total=info['ram']*.55,free=None)]
        else:
            fields=dict(x.split(':',1) for x in Path('/proc/meminfo').read_text().splitlines() if ':' in x)
            for key,field in [('ram','MemTotal'),('available','MemAvailable')]:
                info[key]=round(int(fields[field].split()[0])/1024**2,1)
            info['cpu']=next((s.split(':',1)[1].strip() for s in Path('/proc/cpuinfo').read_text().splitlines() if s.startswith('model name')),info['cpu'])
            for f in Path('/sys/class/drm').glob('card[0-9]*/device/mem_info_vram_total'):
                total=int(f.read_text());used=int(f.with_name('mem_info_vram_used').read_text())
                info['cards'].append(dict(name=f.parent.parent.name+' dedicated',total=round(total/G,2),free=round((total-used)/G,2)))
    except (ValueError,KeyError,OSError,TypeError,IndexError):pass
    cards=nvidia()
    if cards:info['cards']=cards+[g for g in info['cards'] if 'nvidia' not in g['name'].lower()]
    return info

# Working estimates in GiB incl. KV and vision buffers, before reserving editing headroom.
PROFILES=[(32,24,31,'21 GB'),(8,8,15,'6.2 GB'),(4,4.8,7,'3.3 GB'),(2,2.9,5,'1.9 GB')]
def tag(b):return f'qwen3-vl:{b}b-instruct'
def plan(h,installed,loaded,profile=None):
    cards=h['cards']
    rated=[g for g in cards if g.get('total',0)>0]
    reserve=0
    def budget(g):
        total=g['total']
        # Reuse a resident model estimate only on a single measured GPU.
        if g.get('free') is not None:
            usable=min(total,g['free']+(loaded if len(rated)==1 else 0))
        else:usable=total
        pad=min(3,max(.8,total*.16))
        if profile:pad=2 if profile=='quality' else 5
        return usable-pad,pad
    available,reserve=max((budget(g) for g in rated),default=(0,0))
    ram=h.get('ram') or 0
    candidates=[b for b,required,system,_ in PROFILES if available>=required and (not ram or ram>=system)]
    if not rated:candidates=[4,2] if not ram or ram>=7 else [2]
    if profile:
        limit=8 if profile=='quality' else 4
        candidates=[b for b in candidates if b<=limit]
        if h.get('available') and h['available']<8:candidates=[b for b in candidates if b<=4]
    if h.get('available') and h['available']<2:candidates=[]
    recommended=tag(candidates[0]) if candidates else ''
    fitting=[tag(b) for b in candidates if tag(b) in installed]
    return dict(budget=round(max(0,available),1),reserve=round(reserve,1),recommended=recommended,
                download=next((size for b,_,_,size in PROFILES if tag(b)==recommended),''),
                fitting=fitting,installed=sorted(installed),measured=bool(rated))
def inventory(profile=None):
    from engines import ollama,LOCAL
    h=detect();names=set();resident=0
    try:
        names={m.get('name') for m in ollama('tags').get('models',[])} & LOCAL
        resident=max([0]+[m.get('size_vram',0)/G for m in ollama('ps')['models'] if m.get('name') in names])
        h['online']=True
    except (ValueError,KeyError,TypeError):h['online']=False
    h.update(plan(h,names,0 if profile else resident,profile))
    return h

def tune(model,mode,light=False):
    b=int(model.split(':')[1].split('b')[0])
    context,limit,side={2:(16384,10,280),4:(20480,16,336),8:(16384,24,384),32:(24576,24,448)}[b]
    if light:context,limit,side=12288,8,280
    # Full local meetings need more context than hybrid logging.
    if mode=='local' and b>=4 and not light:context=max(16384,context)
    return dict(ctx=context,frames=limit,side=side,raw=limit//2,review=limit)
