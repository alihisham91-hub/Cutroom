"""Paired browser companion: user-session discovery, visible-page evidence, no media downloads."""
import secrets, threading, time, re
from urllib.parse import quote,urlsplit

_lock=threading.Lock()
_pair_code=None
_pair_expires=0
_token=None
_queue=[]
_results={"status":"not paired","items":[],"issues":[],"updated":None}
_ALLOWED={"instagram","tiktok","youtube"}

def pair():
    global _pair_code,_pair_expires
    with _lock:
        _pair_code=f"{secrets.randbelow(1000000):06d}"
        _pair_expires=time.time()+300
        return {"code":_pair_code,"expiresIn":300,"instructions":"Open the Cutroom Browser Companion extension and enter this one-time code."}

def connect(data):
    global _token,_pair_code,_results
    code=str(data.get("code","")).strip()
    with _lock:
        if not _pair_code or time.time()>_pair_expires or not secrets.compare_digest(code,_pair_code):
            raise ValueError("Pairing code expired or incorrect. Generate a new code in Premiere.")
        _token=secrets.token_urlsafe(32);_pair_code=None
        _results={"status":"connected","items":[],"issues":[],"updated":time.time()}
        return {"token":_token,"status":"connected"}

def authorized(value):
    with _lock:return bool(_token and isinstance(value,str) and secrets.compare_digest(value,_token))

def enqueue(data):
    topic=str(data.get("topic","")).strip()[:120]
    if not topic:raise ValueError("Enter a video type before discovery.")
    platforms=[x for x in data.get("platforms",[]) if x in _ALLOWED]
    if not platforms:raise ValueError("Select at least one platform.")
    market="EG" if data.get("market")=="egypt" else ""
    days=int(data.get("days",30))
    if days not in (7,30,90):raise ValueError("Choose a valid date window.")
    urls={
      "instagram":"https://www.instagram.com/explore/search/keyword/?q="+quote(topic),
      "tiktok":"https://www.tiktok.com/search/video?q="+quote(topic),
      "youtube":"https://www.youtube.com/results?search_query="+quote(topic+" #shorts")
    }
    global _queue
    with _lock:
        _queue=[{"id":secrets.token_hex(6),"platform":p,"url":urls[p],"topic":topic,"market":market,"days":days} for p in platforms]
        _results.update(status="discovering",topic=topic,issues=[],items=[],updated=time.time())
        return {"queued":len(_queue),"platforms":platforms}

def next_command():
    with _lock:
        if _queue:return _queue.pop(0)
        return None

def ingest(data):
    global _results
    platform=data.get("platform")
    if platform not in _ALLOWED:raise ValueError("Unsupported platform.")
    rows=data.get("items",[])
    if not isinstance(rows,list):raise ValueError("Invalid discovery results.")
    clean=[]
    for row in rows[:30]:
        if not isinstance(row,dict):continue
        url=str(row.get("url",""))[:1000]
        try:
            parsed=urlsplit(url);host=(parsed.hostname or "").lower().removeprefix("www.");path=parsed.path
        except ValueError:continue
        if parsed.scheme!="https" or parsed.username or parsed.password:continue
        valid=(platform=="instagram" and host=="instagram.com" and re.match(r"^/(reel|reels|p)/",path))
        valid=valid or (platform=="tiktok" and host=="tiktok.com" and re.match(r"^/@[\w.-]+/video/\d+",path))
        valid=valid or (platform=="youtube" and host in ("youtube.com","youtu.be") and ("/shorts/" in path or (path=="/watch" and bool(parsed.query))))
        if not valid:continue
        image=str(row.get("screenshot",""))
        if image and (not image.startswith("data:image/jpeg;base64,") or len(image)>1800000):image=""
        frames=[]
        total=0
        for frame in row.get("frames",[])[:24] if isinstance(row.get("frames",[]),list) else []:
            if not isinstance(frame,dict):continue
            data=str(frame.get("image",""))
            if not data.startswith("data:image/jpeg;base64,") or len(data)>180000:continue
            total+=len(data)
            if total>3800000:break
            try:stamp=max(0,min(3600,float(frame.get("time",0))))
            except (TypeError,ValueError):stamp=0
            frames.append({"time":stamp,"image":data})
        clean.append({"id":secrets.token_hex(6),"url":url,"source":{"instagram":"Instagram","tiktok":"TikTok","youtube":"YouTube"}[platform],
          "title":str(row.get("title",""))[:220],"author":str(row.get("author",""))[:100],
          "date":str(row.get("date",""))[:40],"views":str(row.get("views",""))[:40],
          "observation":str(row.get("observation",""))[:500],"watchIssue":str(row.get("watchIssue",""))[:220],
          "screenshot":image,"frames":frames})
    with _lock:
        by_url={x["url"]:x for x in _results["items"]}
        added=0
        for row in clean:
            previous=by_url.get(row["url"])
            if previous:
                for key in ("title","author","date","views","observation"):
                    if row.get(key):previous[key]=row[key]
                if row.get("screenshot"):previous["screenshot"]=row["screenshot"]
                if row.get("frames"):previous["frames"]=row["frames"]
                if row.get("watchIssue"):previous["watchIssue"]=row["watchIssue"]
                elif row.get("frames"):previous["watchIssue"]=""
            else:
                _results["items"].append(row);by_url[row["url"]]=row;added+=1
        _results["updated"]=time.time()
        _results["status"]="discovered" if not _queue else "discovering"
        return {"accepted":len(clean),"added":added,"total":len(_results["items"])}

def status():
    with _lock:
        return {"status":_results["status"],"topic":_results.get("topic",""),
          "items":[{k:v for k,v in x.items() if k not in ("screenshot","frames")} | {"hasFrames":bool(x.get("frames")),"frameCount":len(x.get("frames",[]))} for x in _results["items"]],
          "screenshots":sum(bool(x.get("screenshot")) for x in _results["items"]),"watched":sum(bool(x.get("frames")) for x in _results["items"]),"frames":sum(len(x.get("frames",[])) for x in _results["items"]),
          "issues":list(_results["issues"]),"queued":len(_queue),"updated":_results["updated"]}

def get_screenshots(ids):
    with _lock:return [dict(x) for x in _results["items"] if x["id"] in ids and x.get("screenshot")]

def selected_rows(ids):
    with _lock:
        wanted=set(ids if isinstance(ids,list) else [])
        return [dict(x) for x in _results["items"] if x["id"] in wanted]

def revoke(value):
    global _token
    with _lock:
        if _token and isinstance(value,str) and secrets.compare_digest(value,_token):
            _token=None
            _queue.clear()
            _results.update(status="disconnected",items=[],issues=[],updated=time.time())
            return True
        return False
