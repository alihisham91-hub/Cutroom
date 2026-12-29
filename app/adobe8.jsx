// Scene literal is supplied by the local exporter. No generated expressions.
(function(s){
  app.beginUndoGroup("Cutroom Director");
  try {
    var project=app.project || app.newProject(), folder=new File($.fileName).parent;
    var master=project.items.addComp(s.id+" • Edit",s.w,s.h,1,s.duration,30);
    var art=project.items.addComp(s.id+" • Graphics",s.w,s.h,1,s.duration,30);
    var media=project.importFile(new ImportOptions(new File(folder.parent.fsName+"/plate.mp4")));
    var base=master.layers.add(media), fit=100*s.w/media.width;
    base.transform.scale.setValue([fit,fit]);master.layers.add(art);
    var warnings=[],controls=0;
    function expose(prop,label){
      try{
        if(prop.canAddToMotionGraphicsTemplate(art) && prop.addToMotionGraphicsTemplateAs(art,label))controls++;
        else warnings.push(label);
      }catch(e){warnings.push(label);}
    }
    function rgb(hex){return [parseInt(hex.substr(1,2),16)/255,parseInt(hex.substr(3,2),16)/255,parseInt(hex.substr(5,2),16)/255];}
    function shape(r,label){
      var layer=art.layers.addShape(),g=layer.property("ADBE Root Vectors Group"),q;
      if(r.kind=="path"){
        var sh=new Shape(),v=[],a=[],b=[];
        for(var j=0;j<r.points.length;j++){
          var p=r.points[j];v.push([p[0],p[1]]);a.push([p[2]||0,p[3]||0]);b.push([p[4]||0,p[5]||0]);
        }
        sh.vertices=v;sh.inTangents=a;sh.outTangents=b;sh.closed=r.closed;
        g.addProperty("ADBE Vector Shape - Group").property("ADBE Vector Shape").setValue(sh);
      }else{
        var type=r.kind=="rect"?"Rect":"Ellipse";
        g.addProperty("ADBE Vector Shape - "+type).property("ADBE Vector "+type+" Size").setValue([r.w,r.h]);
      }
      if(r.fill){
        q=g.addProperty("ADBE Vector Graphic - Fill").property("ADBE Vector Fill Color");q.setValue(rgb(r.color));expose(q,label+" fill");
      }
      if(r.line){
        q=g.addProperty("ADBE Vector Graphic - Stroke");q.property("ADBE Vector Stroke Color").setValue(rgb(r.stroke));
        q.property("ADBE Vector Stroke Width").setValue(r.line);expose(q.property("ADBE Vector Stroke Color"),label+" stroke");
      }
      return layer;
    }
    function write(p,t,v,smooth){
      p.setValueAtTime(t,v);
      if(smooth){
        var ease=[],i=p.nearestKeyIndex(t);
        for(var j=0;j<p.keyInTemporalEase(i).length;j++)ease.push(new KeyframeEase(0,33.333));
        p.setTemporalEaseAtKey(i,ease,ease);
      }
    }
    for(var i=0;i<s.layers.length;i++){
      var r=s.layers[i],l,label=(i+1)+" "+r.name;
      if(r.kind=="text"||r.kind=="caption"){
        l=art.layers.addText(r.text.replace(/\n/g,"\r"));
        var prop=l.property("ADBE Text Properties").property("ADBE Text Document"),doc=prop.value;
        try{doc.font=r.font;}catch(e){warnings.push(label+" font");}
        doc.fontSize=Math.max(1,r.size);doc.applyFill=true;doc.fillColor=rgb(r.color);doc.applyStroke=r.line>0;
        if(r.line){doc.strokeColor=rgb(r.stroke);doc.strokeWidth=r.line;}
        doc.justification=ParagraphJustification.CENTER_JUSTIFY;
        try{if(/[\u0600-\u06ff]/.test(r.text))doc.direction=ParagraphDirection.DIRECTION_RIGHT_TO_LEFT;}catch(e){warnings.push(label+" RTL");}
        prop.setValue(doc);
        l.transform.anchorPoint.expression="var b=sourceRectAtTime(time,false);[b.left+b.width/2,b.top+b.height/2]";
        expose(prop,label+" copy");
      }else l=shape(r,label);
      l.name=label;l.inPoint=r.start;l.outPoint=r.end;
      var g=l.transform;g.position.setValue([r.x,r.y]);
      for(var j=0;j<r.keys.length;j++){
        var k=r.keys[j],smooth=r.ease=="smooth";
        write(g.position,k[0],[k[1],k[2]],smooth);write(g.scale,k[0],[k[3],k[3]],smooth);
        write(g.opacity,k[0],k[4],smooth);write(g.rotation,k[0],k[5],smooth);
        g.position.setSpatialTangentsAtKey(g.position.nearestKeyIndex(k[0]),[0,0],[0,0]);
      }
      var fx=l.property("ADBE Effect Parade"),pos=fx.addProperty("ADBE Point Control");
      pos.name="Director Offset";pos.property(1).setValue([0,0]);expose(pos.property(1),label+" offset");
      g.position.expression='value+effect("Director Offset")(1)';
      var scale=fx.addProperty("ADBE Slider Control");scale.name="Director Scale";scale.property(1).setValue(100);
      expose(scale.property(1),label+" scale");g.scale.expression='value*effect("Director Scale")(1)/100';
    }
    master.openInViewer();
    art.motionGraphicsTemplateName=s.id;
    if(controls && confirm("Export transparent Premiere MOGRT? Save the After Effects project if prompted.")){
      if(!art.exportAsMotionGraphicsTemplate(true,folder.fsName))warnings.push("MOGRT export failed");
    }
    if(warnings.length)alert("Review these controls in After Effects\n"+warnings.join("\n"));
  }catch(e){alert("Cutroom line "+e.line+" • "+e.toString());}
  finally{app.endUndoGroup();}
})(scene8);
