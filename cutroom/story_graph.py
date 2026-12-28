"""Evidence-linked story graph for connected commercial analysis.

The graph separates direct measurements, model predictions and editorial hypotheses.
It does not claim to infer emotion as fact or guarantee identity across shots.
"""
import math

def _safe(value,limit=180):
    return str(value or "")[:limit]

def _time(value):
    try:
        x=float(value)
        return round(x,3) if math.isfinite(x) and x>=0 else None
    except (TypeError,ValueError):return None

def build(rows,temporal,semantic,speech=None,cross_shot=None,mode="edit",samples=()):
    """Map source-time evidence onto edit time and connect adjacent shots/events."""
    speech=speech or [];cross_shot=cross_shot or []
    temporal_by_shot={x.get("shot"):x for x in temporal if isinstance(x,dict)}
    semantic_by_shot={x.get("shot"):x for x in semantic if isinstance(x,dict)}
    nodes=[];edges=[];techniques=[];cursor=0.0;previous=None
    for index,row in enumerate(rows):
        start=_time(row.get("a")) or 0.0
        end=_time(row.get("b"))
        if end is None or end<=start:continue
        duration=end-start;sequence_start=cursor;sequence_end=cursor+duration
        source_id=row.get("id");source_name=_safe(row.get("source") or row.get("name") or ("Source "+str(source_id)))
        shot_index=row.get("shotIndex",index)
        temporal_row=temporal_by_shot.get(shot_index,{})
        analysis=temporal_row.get("analysis",{})
        sem=semantic_by_shot.get(shot_index,{})
        shot_id="shot-"+str(shot_index+1)
        nodes.append({"id":shot_id,"type":"shot","sequenceStart":round(sequence_start,3),
                      "sequenceEnd":round(sequence_end,3),"source":source_name,
                      "sourceIn":start,"sourceOut":end,"label":_safe(row.get("label") or row.get("name") or shot_id)})
        objects=sem.get("objects",[]) if isinstance(sem,dict) else []
        grouped={}
        for obj in objects:
            if not isinstance(obj,dict):continue
            cls=_safe(obj.get("class"),60);track=obj.get("trackId",-1)
            key=(cls,track)
            grouped.setdefault(key,[]).append(obj)
        for (cls,track),observations in grouped.items():
            times=[_time(x.get("time")) for x in observations]
            times=[x for x in times if x is not None]
            node_id=f"{shot_id}-entity-{len(nodes)+1}"
            node={"id":node_id,"type":"tracked-object","class":cls,"sourceTrackId":track,"shotIndex":shot_index,
                  "source":source_name,"firstSeen":round(sequence_start+max(0,min(duration,min(times)-start)),3) if times else sequence_start,
                  "lastSeen":round(sequence_start+max(0,min(duration,max(times)-start)),3) if times else sequence_end,
                  "observations":len(observations),"meanConfidence":round(sum(float(x.get("confidence",0)) for x in observations)/len(observations),3)}
            nodes.append(node);edges.append({"from":shot_id,"to":node_id,"type":"contains","evidence":"YOLO detections within this source shot"})
        for action in sem.get("actions",[]) if isinstance(sem,dict) else []:
            if not isinstance(action,dict) or not action.get("label"):continue
            action_start=_time(action.get("start"));action_end=_time(action.get("end"))
            node_id=f"{shot_id}-action-{len(nodes)+1}"
            nodes.append({"id":node_id,"type":"action-prediction","label":_safe(action.get("label"),100),
                          "confidence":action.get("confidence"),"scope":_safe(action.get("scope") or "clip-level model prediction"),
                          "sequenceStart":round(sequence_start+max(0,min(duration,(action_start-start) if action_start is not None else 0)),3),
                          "sequenceEnd":round(sequence_start+max(0,min(duration,(action_end-start) if action_end is not None else duration)),3)})
            edges.append({"from":shot_id,"to":node_id,"type":"contains-action","evidence":"Local action-recognition model"})
        for cut in analysis.get("sceneChanges",[]) if isinstance(analysis,dict) else []:
            t=_time(cut)
            if t is None or not start<t<end:continue
            seq=round(sequence_start+t-start,3)
            node_id=f"{shot_id}-transition-{len(nodes)+1}"
            nodes.append({"id":node_id,"type":"internal-transition",
                          "sequenceTime":seq,"sourceTime":t,"transition":"hard-cut candidate",
                          "evidence":"FFmpeg scene score"})
            techniques.append({"time":seq,"technique":"internal scene cut",
              "evidence":f"{source_name} at source {t}s · scene score",
              "viewerMechanism":"A cut can reset visual attention and move the story to a new beat; a motivated cut can preserve the viewer mental model.",
              "whyItMayWork":"A measurable scene-change candidate occurs at this point.",
              "risk":"Scene detection can also fire on flashes, fast movement or lighting changes; verify the actual edit.",
              "confidence":"automated scene-change candidate"})
        for black in analysis.get("blackIntervals",[]) if isinstance(analysis,dict) else []:
            if not isinstance(black,(list,tuple)) or len(black)!=2:continue
            a,b=_time(black[0]),_time(black[1])
            if a is None or b is None or b<=start or a>=end:continue
            nodes.append({"id":f"{shot_id}-black-{len(nodes)+1}","type":"transition-evidence",
                          "sequenceStart":round(sequence_start+max(0,a-start),3),
                          "sequenceEnd":round(sequence_start+min(duration,b-start),3),
                          "transition":"black/fade interval candidate","evidence":"FFmpeg blackdetect"})
        for text in analysis.get("onScreenText",[]) if isinstance(analysis,dict) else []:
            if not isinstance(text,dict):continue
            t=_time(text.get("time"))
            if t is None or not start<=t<=end:continue
            node_id=f"{shot_id}-text-{len(nodes)+1}"
            nodes.append({"id":node_id,"type":"on-screen-text","sequenceTime":round(sequence_start+t-start,3),
                          "text":_safe(text.get("text"),240),"confidenceNote":"OCR output; verify against frame"})
            edges.append({"from":shot_id,"to":node_id,"type":"displays-text","evidence":"Timestamped OCR"})
        for row_speech in speech:
            if not isinstance(row_speech,dict):continue
            if row_speech.get("source")!=source_name:continue
            for segment in row_speech.get("segments",[])[:100]:
                if isinstance(segment,dict):
                    t=_time(segment.get("start",segment.get("start_time")));text=_safe(segment.get("text"),180)
                elif isinstance(segment,(list,tuple)) and len(segment)>=3:
                    t=_time(segment[0]);text=_safe(segment[2],180)
                else:continue
                if t is None or not text or not start<=t<=end:continue
                node_id=f"{shot_id}-speech-{len(nodes)+1}"
                nodes.append({"id":node_id,"type":"speech","sequenceTime":round(sequence_start+t-start,3),
                              "text":text,"evidence":"Whisper/SRT segment; verify wording"})
                edges.append({"from":shot_id,"to":node_id,"type":"contains-speech","evidence":"Speech transcript"})
        if previous and mode=="edit":
            prev_id,prev_source,prev_end,prev_duration=previous
            boundary=round(sequence_start,3)
            edges.append({"from":prev_id,"to":shot_id,"type":"edit-cut","sequenceTime":boundary,
                          "evidence":"Selected edit order; hard cut in generated assembly"})
            techniques.append({"time":boundary,"technique":"shot-to-shot cut",
                "evidence":f"{prev_source} → {source_name}",
                "viewerMechanism":"A cut redirects attention to a new composition or story beat; if the subject/action remains legible it can preserve continuity.",
                "whyItMayWork":"The viewer receives a clear visual change at the edit boundary.",
                "risk":"A mismatch in screen direction, action phase, scale or subject position can make the cut feel discontinuous.",
                "confidence":"editorial hypothesis; verify on playback"})
        for motion in analysis.get("opticalFlow",[]) if isinstance(analysis,dict) else []:
            if not isinstance(motion,dict):continue
            direction=_safe(motion.get("direction"),60)
            if direction and direction!="mostly static" and start<=motion.get("from",start)<end:
                techniques.append({"time":round(sequence_start+motion.get("from",start)-start,3),"technique":"motion continuity candidate",
                  "evidence":f"{source_name}: {direction} · source interval {motion.get('from')}–{motion.get('to')}s",
                  "viewerMechanism":"Compatible movement direction across adjacent shots can make the viewer's eye follow the action instead of noticing the edit.",
                  "whyItMayWork":"Directional motion is measurable in the sampled frames.",
                  "risk":"Optical flow mixes camera movement, subject movement and parallax; compare the actual frames before matching movement.",
                  "confidence":"motion estimate; not semantic camera-motion proof"})
                break
        previous=(shot_id,source_name,end,duration)
        cursor=sequence_end
    # Appearance similarity is only a cross-shot candidate; never promote it to identity.
    for match in cross_shot[:80]:
        if not isinstance(match,dict):continue
        left=_safe(match.get("sourceA"));right=_safe(match.get("sourceB"))
        a=next((x for x in nodes if x.get("type")=="tracked-object" and x.get("source")==left and x.get("shotIndex")==match.get("shotA") and x.get("sourceTrackId")==match.get("trackA")),None)
        b=next((x for x in nodes if x.get("type")=="tracked-object" and x.get("source")==right and x.get("shotIndex")==match.get("shotB") and x.get("sourceTrackId")==match.get("trackB")),None)
        if a and b:
            edges.append({"from":a["id"],"to":b["id"],"type":"possible-same-appearance",
                          "similarity":match.get("appearanceSimilarity"),"status":"candidate; editor confirmation required",
                          "evidence":"Same detector class and color-histogram similarity"})
    # Evidence-bounded technique hypotheses: reveal, text timing and black/fade cues.
    for node in nodes:
        if node["type"]=="on-screen-text":
            techniques.append({"time":node["sequenceTime"],"technique":"on-screen text reveal",
              "evidence":node["text"],"viewerMechanism":"A concise label can reduce ambiguity when it appears with the relevant visual information.",
              "whyItMayWork":"OCR detected text at this point in the sequence; its semantic accuracy needs review.",
              "risk":"Text can compete with the product, face, dialogue subtitles or the intended focal point.",
              "confidence":"hypothesis based on OCR timing; verify legibility and context"})
        elif node["type"]=="transition-evidence":
            techniques.append({"time":node["sequenceStart"],"technique":"black/fade transition candidate",
              "evidence":f"{node['sequenceStart']}–{node['sequenceEnd']}s",
              "viewerMechanism":"A brief dark interval can create separation, pause or a sense of closure between beats.",
              "whyItMayWork":"Blackdetect found a dark interval in the source.",
              "risk":"Could be intentional darkness, underexposure or a camera occlusion rather than an edit transition.",
              "confidence":"transition candidate; verify source"})
    summary={"shots":sum(x["type"]=="shot" for x in nodes),
             "trackedObjects":sum(x["type"]=="tracked-object" for x in nodes),
             "actionPredictions":sum(x["type"]=="action-prediction" for x in nodes),
             "transitionEvents":sum("transition" in x["type"] for x in nodes),
             "textEvents":sum(x["type"]=="on-screen-text" for x in nodes),
             "speechEvents":sum(x["type"]=="speech" for x in nodes)}
    ordered=sorted(techniques,key=lambda x:x.get("time",0))
    beats=visual_logic(rows,temporal,semantic,samples,mode)
    agent_view={"mode":mode,"visualLogic":beats[:24],"duration":round(cursor,3),"summary":summary,
                "shotTimeline":[x for x in nodes if x["type"]=="shot"][:24],
                "actionPredictions":[x for x in nodes if x["type"]=="action-prediction"][:30],
                "trackedObjects":[x for x in nodes if x["type"]=="tracked-object"][:40],
                "identityCandidates":[x for x in edges if x["type"]=="possible-same-appearance"][:40],
                "transitionEvents":[x for x in nodes if "transition" in x["type"]][:40],
                "techniqueHypotheses":ordered[:30]}
    return {"mode":mode,"visualLogic":beats,"duration":round(cursor,3),"nodes":nodes[:1600],"edges":edges[:2400],
            "techniqueHypotheses":ordered[:160],"summary":summary,"agentView":agent_view,
            "limits":"Action labels and OCR are model predictions. Appearance matches are not proof of identity. Editing-effect explanations are testable hypotheses, not measured viewer emotion or causal proof."}

def visual_logic(rows, temporal, semantic, samples=(), mode="edit"):
    """One record per timeline row. Never connect measurements across missing rows."""
    metrics={x["shot"]:x for x in samples}
    details={x["shot"]:x["analysis"] for x in temporal}
    predictions={x["shot"]:x for x in semantic}
    beats=[]
    cursor=0
    for i,row in enumerate(rows):
        k=row.get("shotIndex",i)
        start,end=row["a"],row["b"]
        t=details.get(k,{})
        s=predictions.get(k,{})
        flow=[x for x in t.get("opticalFlow",[]) if start<=x["from"]<x["to"]<=end]
        text=list(dict.fromkeys(x["text"] for x in t.get("onScreenText",[]) if start<=x["time"]<end))
        actions=[x["label"] for x in s.get("actions",[]) if x.get("start",start)>=start and x.get("end",end)<=end]
        tracks={}
        occupied=[0,0]
        for obj in s.get("objects",[]):
            box=obj.get("box")
            if not box or not start<=obj["time"]<end:continue
            x,y,r,b=box
            for j,center in enumerate((.21,.65)):
                if x<.91 and r>.09 and y<center+.09 and b>center-.09:
                    occupied[j]+=1
            if obj.get("trackId",-1)>=0:
                tracks.setdefault((obj["class"],obj["trackId"]),[]).append(obj)
        subjects=[]
        for (label,_),hits in sorted(tracks.items(),key=lambda item:-len(item[1]))[:4]:
            first,last=hits[0]["box"],hits[-1]["box"]
            area=lambda box:(box[2]-box[0])*(box[3]-box[1])
            subject={"class":label,"samples":len(hits)}
            if len(hits)>1 and area(first)>0:
                subject.update(dx=round((last[0]+last[2]-first[0]-first[2])/2,3),
                    dy=round((last[1]+last[3]-first[1]-first[3])/2,3),
                    areaRatio=round(area(last)/area(first),2))
            subjects.append(subject)
        sample=metrics.get(k,{})
        if not start<=sample.get("sourceSeconds",-1)<end:sample={}
        edges=sample.get("edgeTopBottom",[0,0])
        costs=[(occupied[j]>0,occupied[j],edges[j]) for j in range(2)]
        lane="review" if all(occupied) or costs[0]==costs[1] else ("upper" if costs[0]<costs[1] else "lower")
        finish=row.get("sequenceEnd",cursor+end-start)
        beat=dict(index=k,start=round(cursor,6),end=round(finish,6),description=_safe(row.get("label")),
            subjects=subjects,actions=actions[:3],ocr=text[:3],speech=_safe(row.get("spoken")),
            flowIn=flow[0]["direction"] if flow and flow[0]["from"]-start<.4 else "",
            flowOut=flow[-1]["direction"] if flow and end-flow[-1]["to"]<=.55 else "",
            lane=lane,occupied=occupied,edgeDetail=edges if sample else [],
            coverage="sampled" if sample or flow or subjects or actions or text else "log only")
        # Describe framing changes without attributing them to a lens or operator.
        beat["framingHypotheses"]=[]
        for subject in subjects:
            ratio=subject.get("areaRatio",1)
            if ratio>=1.4 or ratio<=.7:
                change="gains prominence" if ratio>1 else "occupies less of the frame"
                beat["framingHypotheses"].append(subject["class"]+" "+change+". Check approach, reframing or occlusion.")
        if mode=="edit" and beats:
            prev=beats[-1]
            shared=sorted({x["class"] for x in subjects}&{x["class"] for x in prev["subjects"]})
            incoming,outgoing=beat["flowIn"],prev["flowOut"]
            cues=[]
            if shared:cues.append("Possible visual bridge via shared class "+", ".join(shared))
            if incoming.startswith(("pan ","tilt ")) and outgoing.startswith(("pan ","tilt ")):
                cues.append("Image motion carries through" if incoming==outgoing else "Direction change may redirect attention")
            if actions and prev["actions"] and actions[0]!=prev["actions"][0]:
                cues.append("Possible action change from "+prev["actions"][0]+" to "+actions[0])
            if set(text)-set(prev["ocr"]) and prev["ocr"]:cues.append("Check reading time for changed copy")
            beat["cutHypotheses"]=cues or ["Verify motivation on playback"]
        beats.append(beat)
        cursor=finish
    return beats
