"""Optional local semantic video models: object tracking, cross-shot re-identification and action recognition.
Models are opt-in, local-only and never downloaded by Cutroom.
Install YOLO weights at ~/Cutroom-Models/yolo11n.pt and a Hugging Face video-classification
model directory at ~/Cutroom-Models/action-recognition (config + weights + processor config).
"""
import os,math,json,tempfile,shutil
from pathlib import Path
_YOLO_MODEL=None
_ACTION_MODEL=None
_ACTION_PROCESSOR=None

def model_root():
    return Path.home()/"Cutroom-Models"

def capabilities():
    root=model_root()
    yolo=root/"yolo11n.pt"
    action=root/"action-recognition"
    try:
        import ultralytics
        yolo_pkg=True
    except Exception:yolo_pkg=False
    try:
        import torch,transformers
        action_pkg=True
    except Exception:action_pkg=False
    return {"objectDetection":bool(yolo_pkg and yolo.is_file()),
            "objectTracking":bool(yolo_pkg and yolo.is_file()),
            "crossShotReidentification":bool(yolo_pkg and yolo.is_file()),
            "actionRecognition":bool(action_pkg and action.is_dir() and (action/"config.json").is_file()),
            "modelFolder":str(root),
            "requirements":{"ultralytics":yolo_pkg,"actionRuntime":action_pkg},
            "models":{"yoloWeights":str(yolo),"actionModel":str(action)}}

def _check(cancel):
    if cancel and cancel.is_set():raise ValueError("Stopped by editor")

def analyze(path,start,duration,cancel=None,max_frames=48):
    """Run optional local models over timestamped frames. Returns explicit unavailable states."""
    caps=capabilities()
    if not caps["objectDetection"] and not caps["actionRecognition"]:
        return {"status":"optional models not installed","capabilities":caps,"objects":[],"actions":[],"crossShotCandidates":[]}
    import cv2
    import numpy as np
    p=Path(path).resolve()
    if not p.is_file():raise ValueError("Semantic-analysis source missing.")
    root=model_root();fps=min(2.0,max(.5,max_frames/max(.1,duration)))
    stamps=[min(duration-.02,i/fps) for i in range(max(1,int(math.ceil(duration*fps))))]
    observations=[];crops=[]
    global _YOLO_MODEL
    yolo=None
    if caps["objectDetection"]:
        if _YOLO_MODEL is None:
            from ultralytics import YOLO
            _YOLO_MODEL=YOLO(str(root/"yolo11n.pt"))
        yolo=_YOLO_MODEL
        predictor=getattr(yolo,"predictor",None)
        for tracker in getattr(predictor,"trackers",[]) or []:
            try:tracker.reset()
            except Exception:pass
    cap=cv2.VideoCapture(str(p))
    if not cap.isOpened():raise ValueError("OpenCV could not open semantic-analysis source.")
    try:
        for index,t in enumerate(stamps):
            _check(cancel)
            cap.set(cv2.CAP_PROP_POS_MSEC,(start+t)*1000)
            ok,frame=cap.read()
            if not ok:continue
            h,w=frame.shape[:2]
            result=None
            if yolo is not None:
                result=yolo.track(frame,persist=True,tracker="bytetrack.yaml",conf=.25,verbose=False)[0]
            if result is None or result.boxes is None or len(result.boxes)==0:continue
            boxes=result.boxes
            xy=boxes.xyxy.cpu().numpy()
            classes=boxes.cls.cpu().numpy().astype(int)
            confs=boxes.conf.cpu().numpy()
            track_ids=boxes.id.cpu().numpy().astype(int) if boxes.id is not None else [-1]*len(xy)
            names=result.names
            for box,cls,score,tid in zip(xy,classes,confs,track_ids):
                x1,y1,x2,y2=[int(v) for v in box]
                x1=max(0,min(w-1,x1));x2=max(x1+1,min(w,x2));y1=max(0,min(h-1,y1));y2=max(y1+1,min(h,y2))
                crop=frame[y1:y2,x1:x2]
                if crop.size==0:continue
                hist=cv2.calcHist([crop],[0,1,2],None,[8,8,8],[0,256,0,256,0,256]).flatten()
                norm=float(np.linalg.norm(hist))
                if norm:hist=hist/norm
                label=str(names.get(int(cls),cls))
                observations.append({"time":round(start+t,3),"class":label,"classId":int(cls),
                    "trackId":int(tid),"confidence":round(float(score),3),
                    "box":[round(x1/w,4),round(y1/h,4),round(x2/w,4),round(y2/h,4)]})
                crops.append({"time":round(start+t,3),"class":label,"trackId":int(tid),"hist":hist.tolist()})
    finally:cap.release()
    # Within this source, track IDs are temporal identities. Across sources, histogram matches are candidates only.
    grouped={}
    for x in observations:
        key=(x["class"],x["trackId"])
        grouped.setdefault(key,[]).append(x)
    tracks=[{"class":k[0],"trackId":k[1],"firstSeen":min(x["time"] for x in rows),
             "lastSeen":max(x["time"] for x in rows),"observations":len(rows),
             "meanConfidence":round(sum(x["confidence"] for x in rows)/len(rows),3)}
            for k,rows in grouped.items()]
    # Keep a compact appearance signature per detected track for later cross-shot comparison.
    signatures=[]
    for key,rows in grouped.items():
        selected=[c for c in crops if (c["class"],c["trackId"])==key]
        if not selected:continue
        vector=np.mean(np.asarray([x["hist"] for x in selected]),axis=0)
        signatures.append({"class":key[0],"trackId":key[1],"hist":vector.tolist(),
                           "firstSeen":min(x["time"] for x in rows),"lastSeen":max(x["time"] for x in rows)})
    actions=[]
    if caps["actionRecognition"]:
        try:
            import torch
            from transformers import AutoVideoProcessor,AutoModelForVideoClassification
            global _ACTION_MODEL,_ACTION_PROCESSOR
            folder=str(root/"action-recognition")
            if _ACTION_MODEL is None or _ACTION_PROCESSOR is None:
                _ACTION_PROCESSOR=AutoVideoProcessor.from_pretrained(folder,local_files_only=True)
                _ACTION_MODEL=AutoModelForVideoClassification.from_pretrained(folder,local_files_only=True).eval()
                if torch.cuda.is_available():_ACTION_MODEL=_ACTION_MODEL.to("cuda")
            processor=_ACTION_PROCESSOR;model=_ACTION_MODEL
            window=4.0
            starts=[min(max(0,duration-.1),i*window) for i in range(max(1,int(math.ceil(duration/window))))]
            cap=cv2.VideoCapture(str(p))
            try:
                for window_start in starts[:12]:
                    _check(cancel)
                    window_end=min(duration,window_start+window)
                    stamps=[min(window_end-.02,window_start+(i+.5)*(window_end-window_start)/16) for i in range(16)]
                    frames=[]
                    for t in stamps:
                        _check(cancel);cap.set(cv2.CAP_PROP_POS_MSEC,(start+t)*1000);ok,frame=cap.read()
                        if ok:frames.append(cv2.cvtColor(cv2.resize(frame,(224,224)),cv2.COLOR_BGR2RGB))
                    if len(frames)<8:continue
                    try:inputs=processor(videos=[frames],return_tensors="pt")
                    except (TypeError,ValueError):inputs=processor(list(frames),return_tensors="pt")
                    device=next(model.parameters()).device
                    inputs={k:v.to(device) for k,v in inputs.items()}
                    with torch.inference_mode():logits=model(**inputs).logits[0]
                    probs=torch.softmax(logits,dim=-1);top=torch.topk(probs,min(3,len(probs)))
                    labels=model.config.id2label
                    for value,idx in zip(top.values.cpu(),top.indices.cpu()):
                        actions.append({"label":str(labels.get(int(idx),int(idx))),
                          "confidence":round(float(value),4),"start":round(start+window_start,3),
                          "end":round(start+window_end,3),"scope":"four-second clip-level action prediction"})
            finally:cap.release()
        except Exception as exc:
            _check(cancel);actions=[{"status":"unavailable","reason":str(exc)[:180]}]
    return {"status":"analyzed" if observations or actions else "no model detections",
            "capabilities":caps,"objects":observations[:600],"tracks":tracks[:100],
            "appearanceSignatures":signatures[:100],"actions":actions,
            "limits":"YOLO classes are model-limited. ByteTrack IDs are source-local. Cross-shot appearance matching is a candidate, not proof of product identity. Action labels are clip-level model predictions."}

def cross_shot_matches(results,threshold=.86):
    """Match same-class appearance signatures between separate source clips."""
    matches=[]
    for i,left in enumerate(results):
        for right in results[i+1:]:
            for a in left.get("appearanceSignatures",[]):
                for b in right.get("appearanceSignatures",[]):
                    if a["class"]!=b["class"]:continue
                    av=a.get("hist",[]);bv=b.get("hist",[])
                    if len(av)!=len(bv) or not av:continue
                    score=sum(x*y for x,y in zip(av,bv))
                    if score>=threshold:
                        matches.append({"sourceA":left.get("source"),"shotA":left.get("shot"),"trackA":a["trackId"],
                          "sourceB":right.get("source"),"shotB":right.get("shot"),"trackB":b["trackId"],
                          "class":a["class"],"appearanceSimilarity":round(score,3),
                          "status":"candidate - verify identity visually"})
    return sorted(matches,key=lambda x:-x["appearanceSimilarity"])[:100]
