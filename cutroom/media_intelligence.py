"""Temporal visual intelligence using FFmpeg plus optional OpenCV/Tesseract/Demucs."""
import json,math,re,shutil,subprocess,tempfile,time,hashlib
from pathlib import Path
from timeline import tool,run

def _check(cancel):
    if cancel and cancel.is_set():raise ValueError("Stopped by editor")

def capabilities():
    try:
        import cv2
        optical=True;cv_version=getattr(cv2,"__version__","available")
    except Exception:
        optical=False;cv_version=None
    tess=shutil.which("tesseract")
    demucs=shutil.which("demucs")
    model_cached=False
    if demucs:
        try:
            import torch
            checkpoint=Path(torch.hub.get_dir())/"checkpoints"/"955717e8-8726e21a.th"
            model_cached=checkpoint.is_file()
        except Exception:pass
    langs=[]
    if tess:
        try:
            p=tool([tess,"--list-langs"],timeout=10)
            langs=[x.strip() for x in p.stdout.decode(errors="replace").splitlines()[1:] if x.strip()]
        except Exception:pass
    return {"sceneDetection":"FFmpeg scene score","opticalFlow":optical,"opencv":cv_version,
            "ocr":bool(tess),"ocrLanguages":langs,"audioSeparation":bool(demucs and model_cached),"demucsExecutable":bool(demucs),"demucsModelCached":model_cached,
            "speechRecognition":"Bundled Whisper when installed or SRT sidecar"}

def inspect(path,start=0,duration=None,cancel=None,detail="standard"):
    p=Path(path).resolve()
    if not p.is_file():raise ValueError("Media file not found.")
    _check(cancel)
    meta=json.loads(run("ffprobe","-v","error","-select_streams","v:0","-show_entries","stream=width,height,r_frame_rate:format=duration","-of","json",str(p)))
    stream=meta["streams"][0];total=float(meta["format"]["duration"])
    start=max(0,float(start))
    if not math.isfinite(start) or start>=total:raise ValueError("Analysis start is outside the video.")
    duration=max(.05,min(float(duration or total-start),total-start))
    if not math.isfinite(duration) or duration<=0:raise ValueError("Invalid analysis interval.")
    fps=2.0 if detail=="deep" else 1.0
    count=min(180 if detail=="deep" else 90,max(2,int(math.ceil(duration*fps))))
    if duration*fps>count:fps=count/duration
    stamps=sorted({round(min(duration-.02,i/fps),3) for i in range(count)})
    # Decode a denser temporal signal than the old eight-frame browser sample.
    args=["ffmpeg","-hide_banner","-nostdin","-v","info","-ss",str(start),"-i",str(p),"-t",str(duration),
          "-vf", "fps="+str(fps)+",scale=320:-2,select='gt(scene,0.16)',showinfo",
          "-an","-f","null","-"]
    proc=tool(args,timeout=max(90,min(600,int(duration*3+60))))
    if proc.returncode:raise ValueError("Scene-change analysis failed.")
    logs=proc.stderr.decode(errors="replace")
    cuts=[]
    for raw in re.findall(r"pts_time:([0-9]+(?:\.[0-9]+)?)",logs):
        t=round(start+float(raw),3)
        if start+.08<t<start+duration-.08 and (not cuts or t-cuts[-1]>.12):cuts.append(t)
    # Detect fades/black holds independently from hard scene cuts.
    black=[];fade_reasons=[]
    try:
        q=tool(["ffmpeg","-hide_banner","-nostdin","-v","info","-ss",str(start),"-i",str(p),"-t",str(duration),
                "-vf","blackdetect=d=0.12:pix_th=0.08","-an","-f","null","-"],timeout=max(90,min(600,int(duration*2+45))))
        for a,b in re.findall(r"black_start:([0-9.]+) black_end:([0-9.]+)",q.stderr.decode(errors="replace")):
            black.append([round(start+float(a),3),round(start+float(b),3)])
    except Exception as e:
        _check(cancel);fade_reasons.append("Black/fade detector unavailable: "+str(e)[:100])
    frames=[];motion=[];ocr=[];warnings=[]
    try:
        import cv2
        import numpy as np
        cap=cv2.VideoCapture(str(p))
        if cap.isOpened():
            previous=None;previous_t=None
            for i,t in enumerate(stamps):
                _check(cancel)
                cap.set(cv2.CAP_PROP_POS_MSEC,(start+t)*1000)
                ok,frame=cap.read()
                if not ok:continue
                h,w=frame.shape[:2]
                small=cv2.resize(frame,(min(480,w),max(2,round(h*min(480,w)/w))))
                gray=cv2.cvtColor(small,cv2.COLOR_BGR2GRAY)
                item={"time":t,"width":w,"height":h}
                frames.append(item)
                if previous is not None:
                    flow=cv2.calcOpticalFlowFarneback(previous,gray,None,.5,3,15,3,5,1.2,0)
                    dx=float(np.median(flow[...,0]));dy=float(np.median(flow[...,1]))
                    magnitude=np.sqrt(flow[...,0]**2+flow[...,1]**2)
                    spread=float(np.percentile(magnitude,75))
                    direction="mostly static"
                    if abs(dx)>abs(dy)*1.35 and abs(dx)>0.45:direction="pan right" if dx>0 else "pan left"
                    elif abs(dy)>abs(dx)*1.35 and abs(dy)>0.45:direction="tilt down" if dy>0 else "tilt up"
                    elif spread>1.4 and math.hypot(dx,dy)<.8:direction="mixed/local motion or zoom"
                    elif spread>2.8:direction="high motion / possible camera movement"
                    motion.append({"from":round(start+previous_t,3),"to":round(start+t,3),"direction":direction,
                                   "medianVector":[round(dx,2),round(dy,2)],"motionSpread":round(spread,2),
                                   "limit":"Optical flow is image motion; subject movement can resemble camera movement."})
                previous=gray;previous_t=t
            cap.release()
        else:warnings.append("OpenCV could not decode this source.")
    except ImportError:
        warnings.append("OpenCV not installed; optical-flow camera-motion estimates skipped.")
    except Exception as e:
        _check(cancel);warnings.append("Optical flow unavailable: "+str(e)[:120])
    # OCR runs on a sparse subset. FFmpeg provides the frame fallback when OpenCV is absent.
    tess=shutil.which("tesseract")
    if tess:
        cap=None;cv2=None
        try:
            import cv2 as cv
            cv2=cv;cap=cv2.VideoCapture(str(p))
        except Exception:pass
        try:
            picks=sorted({round(i*(len(stamps)-1)/max(1,min(12,len(stamps)-1))) for i in range(min(12,len(stamps)))})
            languages=capabilities()["ocrLanguages"]
            language="+".join(x for x in ("eng","ara") if x in languages) or "eng"
            if language=="eng" and "eng" not in languages:language=languages[0] if languages else ""
            for ix in picks:
                _check(cancel);t=stamps[ix]
                with tempfile.TemporaryDirectory(prefix="Cutroom-OCR-") as folder:
                    image=Path(folder)/"frame.png"
                    if cap is not None and cap.isOpened():
                        cap.set(cv2.CAP_PROP_POS_MSEC,t*1000);ok,frame=cap.read()
                        if not ok:continue
                        cv2.imwrite(str(image),frame)
                    else:
                        run("ffmpeg","-nostdin","-v","error","-ss",str(start+t),"-i",str(p),"-frames:v","1","-vf","scale=960:-2",str(image))
                    if not image.is_file() or image.stat().st_size==0:continue
                    cmd=[tess,str(image),"stdout","tsv"]
                    if language:cmd+=["-l",language]
                    result=tool(cmd,timeout=20)
                    lines=result.stdout.decode(errors="replace").splitlines()
                    words=[]
                    for line in lines[1:]:
                        cols=line.split("\t")
                        if len(cols)>=12 and cols[11].strip():
                            try:confidence=float(cols[10])
                            except ValueError:confidence=0
                            if confidence>=35:words.append(cols[11].strip())
                    text=" ".join(words)[:500]
                    if text:ocr.append({"time":round(start+t,3),"text":text,"language":language or "default","limit":"OCR is fallible; verify spelling, Arabic RTL and reading order."})
        except Exception as e:
            _check(cancel);warnings.append("OCR pass incomplete: "+str(e)[:120])
        finally:
            if cap is not None:cap.release()
    else:warnings.append("Tesseract not installed; typography OCR skipped.")
    return {"duration":round(duration,3),"sampleRate":round(fps,3),"temporalSamples":len(stamps),"decodedFrames":len(frames),
      "sceneChanges":cuts,"sceneChangeCount":len(cuts),"blackIntervals":black,"opticalFlow":motion,
      "motionSummary":_summarize_motion(motion),"onScreenText":ocr,"toolCapabilities":capabilities(),
      "warnings":warnings+fade_reasons,"limit":"Temporal samples are measurements and estimates, not a frame-perfect semantic video model."}

def _summarize_motion(rows):
    if not rows:return {"status":"unavailable"}
    from collections import Counter
    counts=Counter(x["direction"] for x in rows)
    return {"intervals":len(rows),"dominant":counts.most_common(3),"medianSpread":round(sorted(x["motionSpread"] for x in rows)[len(rows)//2],2)}

def audio_separation(path,start,duration,outdir,cancel):
    """Optional local Demucs separation. Never downloads a model or runs without explicit caller consent."""
    exe=shutil.which("demucs")
    if not exe:raise ValueError("Demucs is not installed. Install it separately to enable optional local stem separation.")
    try:
        import torch
        checkpoint=Path(torch.hub.get_dir())/"checkpoints"/"955717e8-8726e21a.th"
    except Exception:checkpoint=Path.home()/".cache"/"torch"/"hub"/"checkpoints"/"955717e8-8726e21a.th"
    if not checkpoint.is_file():
        raise ValueError("Demucs htdemucs weights are not cached locally. Install the model weights first; Cutroom will not download model weights automatically.")
    p=Path(path).resolve()
    if not p.is_file():raise ValueError("Audio source not found.")
    folder=Path(outdir).resolve();folder.mkdir(parents=True,exist_ok=True)
    digest=hashlib.sha256((str(p)+":"+str(start)+":"+str(duration)+":"+str(p.stat().st_mtime_ns)).encode()).hexdigest()[:16]
    target=folder/digest
    if (target/"vocals.wav").is_file() and (target/"no_vocals.wav").is_file():
        return {"folder":str(target),"vocals":str(target/"vocals.wav"),"noVocals":str(target/"no_vocals.wav"),"cached":True}
    with tempfile.TemporaryDirectory(prefix="Cutroom-stem-") as temp:
        wav=Path(temp)/"source.wav"
        run("ffmpeg","-nostdin","-v","error","-ss",str(start),"-i",str(p),"-t",str(duration),
            "-map","0:a:0","-ac","2","-ar","44100","-c:a","pcm_s16le",str(wav))
        _check(cancel)
        target.mkdir(parents=True,exist_ok=True)
        try:
            proc=tool([exe,"--two-stems=vocals","-n","htdemucs","-o",str(target),str(wav)],timeout=1800)
            _check(cancel)
            produced=list(target.rglob("vocals.wav"))
            instrumental=list(target.rglob("no_vocals.wav"))
            if not produced or not instrumental:raise ValueError("Demucs did not produce both expected stems.")
            dest_v=target/"vocals.wav";dest_n=target/"no_vocals.wav"
            if produced[0]!=dest_v:shutil.copy2(produced[0],dest_v)
            if instrumental[0]!=dest_n:shutil.copy2(instrumental[0],dest_n)
            return {"folder":str(target),"vocals":str(dest_v),"noVocals":str(dest_n),"cached":False}
        except BaseException:
            shutil.rmtree(target,ignore_errors=True);raise
