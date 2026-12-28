// Cutroom. Run from After Effects with a project open. Creates a new transparent composition.
(function(){
 var data=/*DATA*/null;
 if(!data || !app.project) {alert("Run the generated handoff script with a project open.");return;}
 app.beginUndoGroup("Cutroom graphics");
 try{
  var style=data.motion||{},hex=style.color||'#FFFFFF',warnings=[];
  var comp=app.project.activeItem,cache=[];
  if(data.linked){
   if(!(comp instanceof CompItem)){alert("Activate the linked composition in After Effects first.");return;}
   if(comp.width!=data.w || comp.height!=data.h || Math.abs(comp.frameRate-data.fps)>.02 || comp.duration+comp.frameDuration<data.duration){
    alert("Check the linked composition dimensions, frame rate and duration. Expected "+data.w+" x "+data.h+" at "+data.fps+" fps for "+data.duration+" s.");return;
   }
   if(!confirm("Add new layers to "+comp.name+" at sequence times from zero? Check this is the intended Dynamic Link composition."))return;
  }else comp=app.project.items.addComp("Cutroom | Callouts",data.w,data.h,1,data.duration,data.fps);
  if(!data.linked)comp.motionBlur=true;
  function collect(folder,arr){
   for(var j=1;j<=folder.numItems;j++){
    var x=folder.item(j);
    if(x instanceof CompItem)arr.push(x);
    else if(x instanceof FolderItem)collect(x,arr);
   }
  }
  function useTemplate(c){
   var src=new File(c.aep),list=null,j;
   if(!src.exists)throw Error("Missing template "+src.name);
   if(app.project.file && app.project.file.fsName.toLowerCase()==src.fsName.toLowerCase())throw Error("Use a separate AE project for the linked composition.");
   for(j=0;j<cache.length;j++)if(cache[j].path==c.aep)list=cache[j].list;
   if(!list){
    var opts=new ImportOptions(src);
    if(!opts.canImportAs(ImportAsType.PROJECT))throw Error("Cannot import "+src.name);
    opts.importAs=ImportAsType.PROJECT;
    var folder=app.project.importFile(opts);list=[];collect(folder,list);
    cache.push({path:c.aep,list:list});
   }
   if(!list.length)throw Error("No compositions found.");
   var w=new Window("dialog","Cutroom | "+c.copy),names=[];
   for(j=0;j<list.length;j++)names.push((j+1)+"  "+list[j].parentFolder.name+" / "+list[j].name);
   var menu=w.add("dropdownlist",undefined,names);menu.selection=0;menu.preferredSize.width=440;
   w.add("statictext",undefined,"Exact top-level text layer to replace (blank keeps original)");
   var field=w.add("edittext",undefined,"");field.characters=38;
   w.add("button",undefined,"Use composition",{name:"ok"});w.add("button",undefined,"Cancel",{name:"cancel"});
   if(w.show()!=1)throw Error("Template selection cancelled.");
   var original=list[menu.selection.index],dup=original.duplicate(),prop=null;
   dup.name="Cutroom | "+original.name+" | "+c.start;
   if(field.text){
    var hit=0;
    for(j=1;j<=dup.numLayers;j++)if(dup.layer(j).name==field.text){
     hit++;
     var props=dup.layer(j).property("ADBE Text Properties");
     if(props)prop=props.property("ADBE Text Document");
    }
    if(hit!=1 || !prop || prop.numKeys || prop.expressionEnabled)throw Error("Choose one static text layer. Animated or expression-driven source text needs manual editing.");
    var doc=prop.value;doc.text=c.copy;prop.setValue(doc);
   }else warnings.push("Template text unchanged. Check "+dup.name);
   var placed=comp.layers.add(dup);
   placed.startTime=c.start;placed.inPoint=c.start;placed.outPoint=Math.min(c.end,c.start+dup.duration);
   if(placed.hasAudio)placed.audioEnabled=false;
   placed.property("ADBE Transform Group").property("ADBE Scale").setValue([Math.min(data.w/dup.width,data.h/dup.height)*100,Math.min(data.w/dup.width,data.h/dup.height)*100]);
   if(dup.duration<c.end-c.start)warnings.push("Short template at "+c.start+"s. Check the tail.");
  }

  // One vector layer per interaction. Keyframe or scrub Interaction from 0 to 100.
  function interaction(c,xy,width,rtl){
   var icon=comp.layers.addShape(),unit=Math.min(data.w,data.h);
   icon.name="Interaction | "+c.icon+" | "+c.start;
   icon.inPoint=c.start;icon.outPoint=c.end;icon.motionBlur=true;
   var timing=c.timing||{},span=c.end-c.start,delay=c.iconDelay==null?Math.min(.22,.24*span):c.iconDelay;
   var duration=Math.min((span-delay)*.76,timing.energy=="quiet"? .74:timing.energy=="impact"? .36:.54);
   var fx=icon.property("ADBE Effect Parade").addProperty("ADBE Slider Control");
   fx.name="Interaction";
   var slider=fx.property(1);
   slider.setValueAtTime(c.start+delay,0);
   slider.setValueAtTime(c.start+delay+duration,100);
   var pre='var u=clamp(effect("Interaction")(1)/100,0,1);var p=u*u*u*(10+u*(-15+6*u));';
   var hex=timing.accent||"#D6B778",gold=[parseInt(hex.substr(1,2),16)/255,parseInt(hex.substr(3,2),16)/255,parseInt(hex.substr(5,2),16)/255];
   var dark=[.035,.043,.06],white=[1,1,1],ink=gold[0]*.21+gold[1]*.72+gold[2]*.07>.54?dark:white;
   var root=icon.property("ADBE Root Vectors Group");
   function part(name,kind,w,h,color,outline){
    var g=root.addProperty("ADBE Vector Group");g.name=name;
    var shapes=g.property("ADBE Vectors Group"),item;
    if(kind=="path"){
     item=shapes.addProperty("ADBE Vector Shape - Group");
     var path=new Shape();path.vertices=w;path.closed=!outline;
     var zero=[];for(var j=0;j<w.length;j++)zero.push([0,0]);
     path.inTangents=h?h[0]:zero;path.outTangents=h?h[1]:zero;
     item.property("ADBE Vector Shape").setValue(path);
    }else if(kind=="rect"){
     item=shapes.addProperty("ADBE Vector Shape - Rect");
     item.property("ADBE Vector Rect Size").setValue([w,h]);
     item.property("ADBE Vector Rect Roundness").setValue(Math.min(w,h)/2);
    }else{
     item=shapes.addProperty("ADBE Vector Shape - Ellipse");
     item.property("ADBE Vector Ellipse Size").setValue([w,h]);
    }
    if(outline){
     var pen=shapes.addProperty("ADBE Vector Graphic - Stroke");
     pen.property("ADBE Vector Stroke Color").setValue(color);
     pen.property("ADBE Vector Stroke Width").setValue(outline);
     pen.property("ADBE Vector Stroke Line Cap").setValue(2);
     pen.property("ADBE Vector Stroke Line Join").setValue(2);
    }else shapes.addProperty("ADBE Vector Graphic - Fill").property("ADBE Vector Fill Color").setValue(color);
    return g;
   }
   function drive(g,key,code){g.property("ADBE Vector Transform Group").property("ADBE Vector "+key).expression=pre+code;}
   function ripple(){
    var ring=part("Ripple","circle",84,84,gold,4);
    drive(ring,"Scale","var a=48+92*(1-Math.pow(1-u,3));[a,a]");
    drive(ring,"Group Opacity","100*Math.sin(Math.PI*u)*(1-u)");
   }
   var g;
   if(c.icon=="toggle"){
    part("Off","rect",100,58,dark);
    drive(part("On","rect",100,58,gold),"Group Opacity","100*p");
    drive(part("Thumb","circle",44,44,white),"Position","[-21+42*p,0]");
   }else if(c.icon=="confirm"){
    part("Badge","circle",88,88,gold);
    g=part("Check","path",[[-21,0],[-6,15],[22,-16]],null,ink,9);
    var trim=g.property("ADBE Vectors Group").addProperty("ADBE Vector Filter - Trim");
    trim.property("ADBE Vector Trim End").expression=pre+"100*p";
    ripple();
   }else if(c.icon=="play"){
    part("Disc","circle",90,90,gold);
    drive(part("Play","path",[[-12,-21],[21,0],[-12,21]],null,ink),"Group Opacity","100*(1-p)");
    for(var i=-1;i<=1;i+=2){
     g=part("Pause "+i,"rect",10,38,ink);
     drive(g,"Position","["+i+"*(4+6*p),0]");drive(g,"Group Opacity","100*p");
    }
   }else if(c.icon=="like"){
    g=part("Heart","path",[[0,39],[-43,-9],[0,-26],[43,-9]],
     [[[16,-12],[0,19],[-15,-24],[0,-28]],[[-16,-12],[0,-28],[15,-24],[0,19]]],gold);
    drive(g,"Group Opacity","60+40*p");ripple();
   }else{
    part("Target","circle",76,76,gold,5);
    drive(part("Touch","circle",45,45,gold),"Scale","var a=100-42*Math.sin(Math.PI*p);[a,a]");
    ripple();
   }
   var tr=icon.property("ADBE Transform Group"),s=unit*.00078*100;
   tr.property("ADBE Position").setValue([xy[0]+(rtl?1:-1)*(width/2+unit*.081),xy[1]]);
   var scale=tr.property("ADBE Scale"),opacity=tr.property("ADBE Opacity");
   var intro=Math.min(.22,span*.2),exit=Math.min(.17,span*.2);
   scale.setValueAtTime(c.start,[s*.76,s*.76]);scale.setValueAtTime(c.start+intro,[s,s]);
   scale.setValueAtTime(c.end-exit,[s,s]);scale.setValueAtTime(c.end,[s*.92,s*.92]);
   opacity.setValueAtTime(c.start,0);opacity.setValueAtTime(c.start+intro,100);
   opacity.setValueAtTime(c.end-exit,100);opacity.setValueAtTime(c.end,0);
   scale.expression=pre+"value*(1+"+(c.icon=="like"?"0.25":"0.08")+"*Math.sin(Math.PI*p))";
  }
  // Draw validated numeric path data only. Each path remains independently editable.
  function drawScene(c){
   var unit=Math.min(data.w,data.h)/1000;
   function keyed(prop,values,spatial){
    var ease=[],count=spatial||typeof values[0][1]=="number"?1:values[0][1].length;
    for(var j=0;j<count;j++)ease.push(new KeyframeEase(0,52));
    for(var n=0;n<values.length;n++)prop.setValueAtTime(values[n][0],values[n][1]);
    for(var k=1;k<=prop.numKeys;k++)prop.setTemporalEaseAtKey(k,ease,ease);
   }
   function contour(points,closed){
    var path=new Shape(),vertices=[],incoming=[],outgoing=[];
    for(var j=0;j<points.length;j++){
     var v=points[j];
     vertices.push([unit*v[0],unit*v[1]]);
     incoming.push([unit*v[2],unit*v[3]]);outgoing.push([unit*v[4],unit*v[5]]);
    }
    path.vertices=vertices;path.inTangents=incoming;path.outTangents=outgoing;path.closed=closed;
    return path;
   }
   var scene=app.project.items.addComp("Salma | "+c.name,data.w,data.h,1,data.duration,data.fps);
   if(!(scene instanceof CompItem))throw Error("Unable to create drawing composition");
   scene.motionBlur=true;scene.shutterAngle=144;scene.shutterPhase=-72;
   scene.workAreaDuration=Math.min(scene.duration,c.end)-c.start;scene.workAreaStart=c.start;
   var rig=scene.layers.addNull(scene.duration);rig.name="CTRL";
   function control(name,value,type){
    var fx=rig.property("ADBE Effect Parade").addProperty(type||"ADBE Slider Control");
    if(!fx)throw Error("Missing native control "+name);
    fx.name=name;fx.property(1).setValue(value);return fx.property(1);
   }
   var light=c.light||[0,0,0];
   control("Light angle",light[0],"ADBE Angle Control");
   control("Relief px",light[1]);
   control("Light amount",light[2]);control("Secondary motion",100);
   control("Artwork opacity",100);
   var tracker=control("Track offset",[0,0],"ADBE Point Control");
   var offsets=c.track?c.track.keys:[];
   for(var n=0;n<offsets.length;n++){
    var sample=offsets[n];
    tracker.setValueAtTime(sample[0]/data.fps,[sample[1]*data.w/100,sample[2]*data.h/100]);
   }
   function link(prop,expr){
    if(!prop||!prop.canSetExpression)throw Error("Missing animatable property");
    prop.expression='var rig=thisComp.layer("CTRL");\n'+expr;
    if(prop.expressionError)throw Error(prop.expressionError);
   }
   function bind(target,art,pass){
    var t=target.property("ADBE Transform Group");
    var exp='var delta='+(art.follow?'rig.effect("Track offset")(1)':'[0,0]')+';var y=0;var dx=0;var dy=0;';
    var s=art.spring;
    if(s)exp+='var t=Math.max(0,time-'+c.event+'-'+s[3]+'*thisComp.frameDuration);y='+s[0]+'*'+Math.min(data.w,data.h)/1080+'*Math.exp(-'+s[2]+'*t)*Math.sin(2*Math.PI*'+s[1]+'*t)*clamp(rig.effect("Secondary motion")(1),0,200)/100;';
    if(pass)exp+='var a=degreesToRadians(rig.effect("Light angle")(1));var r='+pass+'*'+Math.min(data.w,data.h)/1080+'*clamp(rig.effect("Relief px")(1),0,24);dx=r*Math.cos(a);dy=r*Math.sin(a);';
    link(t.property("ADBE Position"),exp+'[value[0]+delta[0]+dx,value[1]+delta[1]+dy]');
    link(t.property("ADBE Opacity"),'value*clamp(rig.effect("Artwork opacity")(1),0,100)/100'+(pass?'*clamp(rig.effect("Light amount")(1),0,100)/100':''));
   }
   function relief(layer,art,pass,rgb){
    var dup=layer.duplicate();dup.moveAfter(layer);
    dup.name=(pass>0?"Rim | ":"Shade | ")+layer.name;
    var paint=dup.property("ADBE Root Vectors Group").property(2);
    paint.property(art.width?"ADBE Vector Stroke Color":"ADBE Vector Fill Color").setValue(rgb);
    bind(dup,art,pass);
   }
   for(var index=0;index<c.layers.length;index++){
    var art=c.layers[index],layer=scene.layers.addShape(),h=art.color;
    layer.name=c.name+" | "+(index+1);layer.comment=c.event+"s | "+c.evidence;
    layer.inPoint=c.start;layer.outPoint=c.end;layer.motionBlur=true;
    var root=layer.property("ADBE Root Vectors Group");
    var curve=root.addProperty("ADBE Vector Shape - Group").property("ADBE Vector Shape");
    if(art.endPath){
     keyed(curve,[[art.keys[0][0]/data.fps,contour(art.path,art.closed)],
                  [art.keys[art.keys.length-1][0]/data.fps,contour(art.endPath,art.closed)]],true);
    }else curve.setValue(contour(art.path,art.closed));
    var rgb=[parseInt(h.substr(1,2),16)/255,parseInt(h.substr(3,2),16)/255,parseInt(h.substr(5,2),16)/255];
    var trim=null;
    if(art.width>0){
     var stroke=root.addProperty("ADBE Vector Graphic - Stroke");
     stroke.property("ADBE Vector Stroke Color").setValue(rgb);
     stroke.property("ADBE Vector Stroke Width").setValue(Math.max(1,unit*art.width));
     stroke.property("ADBE Vector Stroke Line Cap").setValue(2);
     stroke.property("ADBE Vector Stroke Line Join").setValue(2);
     trim=root.addProperty("ADBE Vector Filter - Trim").property("ADBE Vector Trim End");
    }else root.addProperty("ADBE Vector Graphic - Fill").property("ADBE Vector Fill Color").setValue(rgb);
    var tr=layer.property("ADBE Transform Group"),pos=[],size=[],rotation=[],opacity=[],draw=[];
    for(var m=0;m<art.keys.length;m++){
     var f=art.keys[m],time=f[0]/data.fps;
     pos.push([time,[data.w*f[1]/100,data.h*f[2]/100]]);
     size.push([time,[f[3],f[3]]]);rotation.push([time,f[4]]);
     opacity.push([time,f[5]]);draw.push([time,f[6]]);
    }
    keyed(tr.property("ADBE Position"),pos,true);
    keyed(tr.property("ADBE Scale"),size,false);
    keyed(tr.property("ADBE Rotate Z"),rotation,false);
    keyed(tr.property("ADBE Opacity"),opacity,false);
    if(trim)keyed(trim,draw,false);
    bind(layer,art,0);
    if(c.light&&light[1]>0&&light[2]>0){
     relief(layer,art,-1,[rgb[0]*.18,rgb[1]*.18,rgb[2]*.18]);
     relief(layer,art,.38,[.78+.22*rgb[0],.78+.22*rgb[1],.78+.22*rgb[2]]);
    }
   }
   rig.moveToBeginning();
   var nested=comp.layers.add(scene);nested.name="Salma | "+c.name;
   nested.inPoint=c.start;nested.outPoint=c.end;
   if(c.foreground&&c.foreground.length){
    var holdout=nested.property("ADBE Mask Parade").addProperty("ADBE Mask Atom");
    holdout.name="Foreground holdout";holdout.maskMode=MaskMode.SUBTRACT;
    holdout.property("ADBE Mask Feather").setValue([unit*1.5,unit*1.5]);
    var polygon=holdout.property("ADBE Mask Shape");
    var samples=c.foregroundFollows&&offsets.length?offsets:[[0,0,0]];
    for(var b=0;b<samples.length;b++){
     var shape=new Shape(),points=[],handles=[];
     for(var q=0;q<c.foreground.length;q++){
      points.push([(c.foreground[q][0]+samples[b][1])*data.w/100,(c.foreground[q][1]+samples[b][2])*data.h/100]);
      handles.push([0,0]);
     }
     shape.vertices=points;shape.inTangents=handles;shape.outTangents=handles;shape.closed=true;
     polygon.setValueAtTime(samples[b][0]/data.fps,shape);
    }
   }
  }
  function motionAt(anim,u,v,life,energy,dir){
   function clamp(x){return Math.min(1,Math.max(0,x));}
   function smooth(x){x=clamp(x);return x*x*(3-2*x);}
   var a=clamp(u),b=clamp(v),gain=energy=="quiet"? .55:energy=="impact"?1.34:1;
   var tail=b*b*b,lead=Math.pow(1-a,4),x=0,y=0,z=1;
   if(anim=="pop"){
    var bounce=energy=="quiet"?0:energy=="impact"?1.85:1.25;
    z=1+.15*gain*((bounce+1)*Math.pow(a-1,3)+bounce*Math.pow(a-1,2))-.06*tail;
   }else if(anim=="drift"){
    z=1+gain*(.055*lead-.027*smooth(life));
    x=dir*.009*gain*(smooth(life)-.5);
   }else if(anim=="veil"){
    x=dir*gain*(-.029*lead+.018*tail);
   }else if(anim!="fade"){
    y=(anim=="slide"? .057:.024)*gain*(lead-.65*tail);
   }
   return {x:x,y:y,scale:z,alpha:smooth(a*1.8)*(1-smooth(b)),
      left:smooth(b),right:smooth(a),bar:smooth((a-.16)/.84)*(1-smooth(b*1.35))};
  }
  function revealPath(rect,f,dir){
   var s=new Shape(),pad=12,top=rect.top-pad,bottom=rect.top+rect.height+pad;
   var l=rect.left-pad,w=rect.width+2*pad;
   var x1=l+w*(dir>0?f.left:1-f.right),x2=l+w*(dir>0?f.right:1-f.left);
   s.vertices=[[x1,top],[x2,top],[x2,bottom],[x1,bottom]];
   s.inTangents=s.outTangents=[[0,0],[0,0],[0,0],[0,0]];s.closed=true;return s;
  }
  function animate(layer,c,r,scale,anim,ink){
   var timing=c.timing||{},duration=c.end-c.start,dir=timing.direction||1;
   var enter=Math.min(duration*.35,(timing.enterFrames||5)/data.fps);
   var leave=Math.min(duration*.32,(timing.exitFrames||4)/data.fps);
   var tr=layer.property("ADBE Transform Group"),pos=tr.property("ADBE Position"),xy=pos.value;
   var size=tr.property("ADBE Scale"),alpha=tr.property("ADBE Opacity"),unit=Math.min(data.w,data.h);
   var mask=null,bar=null,rule=anim=="rule",w=r.width*scale/100+unit*.045;
   if(anim=="veil"){
    var group=layer.property("ADBE Mask Parade").addProperty("ADBE Mask Atom");
    mask=group.property("ADBE Mask Shape");
   }
   if(rule||anim=="plate"){
    var accentHex=timing.accent||"#D6B778";
    var color=[parseInt(accentHex.substr(1,2),16)/255,parseInt(accentHex.substr(3,2),16)/255,parseInt(accentHex.substr(5,2),16)/255];
    bar=accent(layer,c,rule,r.width*scale/100,r.height*scale/100,xy,enter,rule?color:ink);
   }
   layer.motionBlur=anim!="fade";
   var steps=Math.ceil(duration*data.fps);
   for(var k=0;k<=steps;k++){
    var dt=Math.min(duration,k/data.fps),time=k==steps?c.end:c.start+dt;
    if(anim!="drift" && dt>enter+1/data.fps && dt<duration-leave-1/data.fps)continue;
    var f=motionAt(anim,dt/enter,(dt-duration+leave)/leave,dt/duration,timing.energy,dir);
    pos.setValueAtTime(time,[xy[0]+unit*f.x,xy[1]+unit*f.y]);
    size.setValueAtTime(time,[scale*f.scale,scale*f.scale]);
    alpha.setValueAtTime(time,100*f.alpha);
    if(mask)mask.setValueAtTime(time,revealPath(r,f,dir));
    if(bar){
     var stretch=rule?f.bar:.94+.06*f.bar;
     bar.property("ADBE Scale").setValueAtTime(time,[100*stretch,100]);
     bar.property("ADBE Position").setValueAtTime(time,[xy[0]+unit*f.x-dir*w*(1-stretch)*.5,xy[1]+unit*f.y+(rule?r.height*scale/200+unit*.018:0)]);
     bar.property("ADBE Opacity").setValueAtTime(time,(rule?100:94)*f.alpha);
    }
   }
  }
  function accent(layer,c,rule,width,height,xy,d,ink){
   var shape=comp.layers.addShape();
   shape.name=(rule?"Rule | ":"Plate | ")+layer.name;
   shape.moveAfter(layer);
   shape.inPoint=c.start;shape.outPoint=c.end;
   var unit=Math.min(data.w,data.h),w=width+unit*.045;
   var group=shape.property("ADBE Root Vectors Group");
   var rect=group.addProperty("ADBE Vector Shape - Rect");
   rect.property("ADBE Vector Rect Size").setValue([w,rule?Math.max(2,unit*.006):height+unit*.03]);
   rect.property("ADBE Vector Rect Roundness").setValue(unit*.009);
   var fill=group.addProperty("ADBE Vector Graphic - Fill");
   var light=ink[0]*.213+ink[1]*.715+ink[2]*.072>.53;
   fill.property("ADBE Vector Fill Color").setValue(rule?ink:(light?[.025,.025,.035]:[1,1,1]));
   var tr=shape.property("ADBE Transform Group");
   shape.motionBlur=true;
   return tr;
  }
  for(var i=0;i<data.items.length;i++){
   var c=data.items[i];
   if(c.kind=="drawing"){drawScene(c);continue;}
   if(c.aep){useTemplate(c);continue;}
   var layer=comp.layers.addText(c.copy);
   layer.name=c.kind+" "+(i+1);
   var prop=layer.property("ADBE Text Properties").property("ADBE Text Document"),doc=prop.value;
   doc.fontSize=Math.round(Math.min(data.w,data.h)*(c.kind=="title"? .088:c.kind=="emphasis"? .078:.057));
   doc.applyFill=true;doc.fillColor=[parseInt(hex.substr(1,2),16)/255,parseInt(hex.substr(3,2),16)/255,parseInt(hex.substr(5,2),16)/255];doc.applyStroke=(c.animation!="plate");doc.strokeColor=[0.04,0.04,0.04];
   doc.strokeWidth=Math.max(1,doc.fontSize/42);doc.strokeOverFill=false;
   doc.justification=ParagraphJustification.CENTER_JUSTIFY;
   if(style.font){try{doc.font=style.font;}catch(e){warnings.push("Font unavailable. Check "+style.font);}}
   if(data.rtl || /[\u0600-\u06ff]/.test(c.copy)){try{doc.direction=ParagraphDirection.DIRECTION_RIGHT_TO_LEFT;}catch(ignored){warnings.push("Check Arabic direction.")}}
   prop.setValue(doc);
   if(style.font && prop.value.font!=style.font)warnings.push("Verify font substitution on "+layer.name);
   layer.inPoint=c.start;layer.outPoint=c.end;
   var t=layer.property("ADBE Transform Group"),r=layer.sourceRectAtTime(c.start,false);
   var scale=Math.min(100,(78*data.w-(c.icon?16*Math.min(data.w,data.h):0))/Math.max(1,r.width),12*data.h/Math.max(1,r.height));
   t.property("ADBE Anchor Point").setValue([r.left+r.width/2,r.top+r.height/2]);
   var rtlIcon=/[\u0600-\u06ff]/.test(c.copy),center=[data.w/2+(c.icon?(rtlIcon?-1:1)*Math.min(data.w,data.h)*.061:0),data.h*(c.position=="lower"?0.65:0.21)];
   t.property("ADBE Position").setValue(center);
   if(c.icon)interaction(c,center,r.width*scale/100,rtlIcon);
   animate(layer,c,r,scale,c.animation||style.animation||"pop",doc.fillColor);
  }
  comp.openInViewer();if(warnings.length)alert(warnings.join("\n"));
 }catch(err){alert("Cutroom stopped. Undo Cutroom graphics to revert partial changes. "+err.toString());}finally{app.endUndoGroup();}
})();
