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
//=== CUTROOM PAPER TEMPLATE ===
// Cutroom paper graphics. Run from After Effects: File > Scripts > Run Script File.
// Builds one transparent main comp and one editable comp per graphic.
(function () {
  var DATA = /*PAPER*/null;
  if (!DATA) { alert("Run the script that Cutroom generated for your video."); return; }

  // ---------- CLIENT LOOK ----------
  var L0 = DATA.look, NAVY = L0.paper, DARK = L0.dark, CYAN = L0.accent, CREAM = L0.text, EDGE = L0.edge;
  var FONT_BIG = L0.fontBig, FONT_SMALL = L0.fontSmall;

  // ---------- COMP ----------
  // Graphics are drawn at 2160 x 3840, then scaled to the video.
  var W = 2160, H = 3840, FPS = DATA.fps, TOTAL = DATA.duration, FIT = DATA.w / W;
  var TOP = {lower: 1950, middle: 1400, upper: 420}[L0.position];
  var STEP = L0.step, TORN = L0.edges === "torn";

  var ICONS = {
    scales: [{v: [[24,7],[24,41]],i: [[0,0],[0,0]],o: [[0,0],[0,0]],c: false},{v: [[14,41],[34,41]],i: [[0,0],[0,0]],o: [[0,0],[0,0]],c: false},{v: [[9,13],[39,13]],i: [[0,0],[0,0]],o: [[0,0],[0,0]],c: false},{v: [[12,13],[6,28],[18,28]],i: [[0,0],[0,0],[0,0]],o: [[0,0],[0,0],[0,0]],c: true},{v: [[36,13],[30,28],[42,28]],i: [[0,0],[0,0],[0,0]],o: [[0,0],[0,0],[0,0]],c: true}],
    watch: [{v: [[24,11],[40,27],[24,43],[8,27]],i: [[-8.8368,0],[0,-8.8368],[8.8368,0],[0,8.8368]],o: [[8.8368,0],[0,8.8368],[-8.8368,0],[0,-8.8368]],c: true},{v: [[24,18],[24,27],[30,31]],i: [[0,0],[0,0],[0,0]],o: [[0,0],[0,0],[0,0]],c: false},{v: [[18,5],[30,5]],i: [[0,0],[0,0]],o: [[0,0],[0,0]],c: false}],
    gavel: [{v: [[22,6],[32,16],[22,26],[12,16]],i: [[0,0],[0,0],[0,0],[0,0]],o: [[0,0],[0,0],[0,0],[0,0]],c: true},{v: [[27,21],[41,35]],i: [[0,0],[0,0]],o: [[0,0],[0,0]],c: false},{v: [[8,42],[30,42]],i: [[0,0],[0,0]],o: [[0,0],[0,0]],c: false}],
    book: [{v: [[24,12],[6,9],[6,38],[24,41],[42,38],[42,9]],i: [[5,-4],[6,-1],[0,0],[-5,-4],[-6,-1],[0,0]],o: [[-5,-4],[0,0],[6,-1],[5,-4],[0,0],[-6,-1]],c: true},{v: [[24,12],[24,41]],i: [[0,0],[0,0]],o: [[0,0],[0,0]],c: false}],
    list: [{v: [[11,5],[31,5],[38,12],[38,43],[11,43]],i: [[0,0],[0,0],[0,0],[0,0],[0,0]],o: [[0,0],[0,0],[0,0],[0,0],[0,0]],c: true},{v: [[18,19],[31,19]],i: [[0,0],[0,0]],o: [[0,0],[0,0]],c: false},{v: [[18,27],[31,27]],i: [[0,0],[0,0]],o: [[0,0],[0,0]],c: false},{v: [[18,35],[26,35]],i: [[0,0],[0,0]],o: [[0,0],[0,0]],c: false}],
    hands: [{v: [[15,7],[22,14],[15,21],[8,14]],i: [[-3.8661000000000003,0],[0,-3.8661000000000003],[3.8661000000000003,0],[0,3.8661000000000003]],o: [[3.8661000000000003,0],[0,3.8661000000000003],[-3.8661000000000003,0],[0,-3.8661000000000003]],c: true},{v: [[33,7],[40,14],[33,21],[26,14]],i: [[-3.8661000000000003,0],[0,-3.8661000000000003],[3.8661000000000003,0],[0,3.8661000000000003]],o: [[3.8661000000000003,0],[0,3.8661000000000003],[-3.8661000000000003,0],[0,-3.8661000000000003]],c: true},{v: [[3,40],[15,26],[24,31],[33,26],[45,40]],i: [[0,0],[-7,0],[-2,-3],[-4,0],[0,-9]],o: [[0,-9],[4,0],[2,-3],[7,0],[0,0]],c: false}],
    shield: [{v: [[24,5],[40,11],[40,23],[24,44],[8,23],[8,11]],i: [[0,0],[0,0],[0,0],[9,-4],[0,10],[0,0]],o: [[0,0],[0,0],[0,10],[-9,-4],[0,0],[0,0]],c: true},{v: [[16,24],[22,30],[32,18]],i: [[0,0],[0,0],[0,0]],o: [[0,0],[0,0],[0,0]],c: false}],
    person: [{v: [[24,5],[33,14],[24,23],[15,14]],i: [[-4.9707,0],[0,-4.9707],[4.9707,0],[0,4.9707]],o: [[4.9707,0],[0,4.9707],[-4.9707,0],[0,-4.9707]],c: true},{v: [[7,43],[24,27],[41,43]],i: [[0,0],[-10,0],[0,-11]],o: [[0,-11],[10,0],[0,0]],c: false}],
    court: [{v: [[5,18],[24,6],[43,18]],i: [[0,0],[0,0],[0,0]],o: [[0,0],[0,0],[0,0]],c: true},{v: [[11,18],[11,37]],i: [[0,0],[0,0]],o: [[0,0],[0,0]],c: false},{v: [[20,18],[20,37]],i: [[0,0],[0,0]],o: [[0,0],[0,0]],c: false},{v: [[28,18],[28,37]],i: [[0,0],[0,0]],o: [[0,0],[0,0]],c: false},{v: [[37,18],[37,37]],i: [[0,0],[0,0]],o: [[0,0],[0,0]],c: false},{v: [[5,42],[43,42]],i: [[0,0],[0,0]],o: [[0,0],[0,0]],c: false}],
    bag: [{v: [[5,15],[43,15],[43,40],[5,40]],i: [[0,0],[0,0],[0,0],[0,0]],o: [[0,0],[0,0],[0,0],[0,0]],c: true},{v: [[17,15],[17,8],[31,8],[31,15]],i: [[0,0],[0,0],[0,0],[0,0]],o: [[0,0],[0,0],[0,0],[0,0]],c: false},{v: [[5,26],[43,26]],i: [[0,0],[0,0]],o: [[0,0],[0,0]],c: false}]
  };

  function slip(at, x, y, w, h, r, big, size, small, icon, layout) {
    return {k: "slip", at: at, x: x, y: y, w: w, h: h, r: r, big: big, size: size, small: small, icon: icon, layout: layout};
  }
  function bound(v, a, b) { return Math.max(a, Math.min(b, v)); }
  // Places the planned pieces. Times are seconds after the graphic starts.
  function arrange(G) {
    var out = [], i, e, n = {line: 0, card: 0}, lines = 0, cards = 0, w;
    for (i = 0; i < G.items.length; i++) if (G.items[i].type === "line") lines++;
    for (i = 0; i < G.items.length; i++) {
      e = G.items[i];
      if (e.type === "head") out.push(slip(e.at, 130, 196, 1600, 300, -2.5, e.text, bound(e.text.length * 107, 700, 1440), "", "", "center"));
      else if (e.type === "slip") out.push(slip(e.at, 250, 510, 1360, 330, 2, e.text, 110, e.small, e.icon, "side"));
      else if (e.type === "card") {
        out.push(slip(e.at, (cards === (arabic(e.text) ? 1 : 0)) ? 130 : 945, cards ? 518 : 500, 785, 400, cards ? -2.2 : 2.2, e.text, 88, e.small, e.icon, "card"));
        cards++;
      } else if (e.type === "stamp") {
        w = bound(88 + e.text.length * 44, 420, 800);
        out.push({k: "stamp", at: e.at, x: lines ? 190 : 170, y: lines ? 765 : 40, w: w, h: 158, r: -8, big: e.text, size: 76});
      } else {
        out.push({k: "line", at: e.at, words: e.words, right: 1740, y: lines > 1 && !n.line ? 85 : 430, maxH: lines > 1 && !n.line ? 205 : 330,
          maxW: lines > 1 && !n.line ? 1250 : 1480, color: lines > 1 && !n.line ? CREAM : CYAN, big: e.text, r: -4});
        n.line++;
      }
    }
    return out;
  }

  // ---------- HELPERS ----------
  var warnings = [], missing = {};
  function warn(m) { if (!missing[m]) { missing[m] = true; warnings.push(m); } }
  function arabic(s) { return /[\u0590-\u08ff]/.test(s); }
  function rgb(h) { return [parseInt(h.substr(1, 2), 16) / 255, parseInt(h.substr(3, 2), 16) / 255, parseInt(h.substr(5, 2), 16) / 255]; }
  function tr(layer, name) { return layer.property("ADBE Transform Group").property(name); }
  function pos(l) { return tr(l, "ADBE Position"); }
  function anc(l) { return tr(l, "ADBE Anchor Point"); }
  function scl(l) { return tr(l, "ADBE Scale"); }
  function rot(l) { return tr(l, "ADBE Rotate Z"); }

  function ease(prop) {
    // fast in, soft landing. Failure here only changes the feel, never the layout.
    try {
      var i, d, n = 1, e, o, a;
      if (prop.propertyValueType === PropertyValueType.TwoD) n = 2;
      if (prop.propertyValueType === PropertyValueType.ThreeD) n = 3;
      for (i = 1; i <= prop.numKeys; i++) {
        e = []; o = [];
        for (a = 0; a < n; a++) { e.push(new KeyframeEase(0, 75)); o.push(new KeyframeEase(0, 20)); }
        prop.setTemporalEaseAtKey(i, e, o);
      }
    } catch (err) {}
  }
  function keys(prop, list, soft) {
    var i;
    for (i = 0; i < list.length; i++) prop.setValueAtTime(list[i][0], list[i][1]);
    if (soft) ease(prop);
    straight(prop);
  }
  // Straight motion paths, so nothing drifts between two equal position keys
  function straight(prop) {
    var i, z;
    if (prop.propertyValueType !== PropertyValueType.TwoD_SPATIAL && prop.propertyValueType !== PropertyValueType.ThreeD_SPATIAL) return;
    z = prop.propertyValueType === PropertyValueType.ThreeD_SPATIAL ? [0, 0, 0] : [0, 0];
    for (i = 1; i <= prop.numKeys; i++) {
      prop.setSpatialAutoBezierAtKey(i, false);
      prop.setSpatialContinuousAtKey(i, false);
      prop.setSpatialTangentsAtKey(i, z, z);
    }
  }
  function control(comp, name, x, y) {
    var c = comp.layers.addShape();
    c.name = name; c.label = 8;
    anc(c).setValue([0, 0]); pos(c).setValue([x, y]);
    return c;
  }
  function shapeLayer(comp, name) {
    var l = comp.layers.addShape();
    l.name = name;
    anc(l).setValue([0, 0]); pos(l).setValue([0, 0]);
    return l;
  }
  function newGroup(layer, name) {
    var root = layer.property("ADBE Root Vectors Group");
    root.addProperty("ADBE Vector Group").name = name;
    return root.numProperties;
  }
  function vec(layer, index) {
    return layer.property("ADBE Root Vectors Group").property(index).property("ADBE Vectors Group");
  }
  function addPath(layer, index, pts, ins, outs, closed) {
    var s = new Shape();
    s.vertices = pts; s.inTangents = ins; s.outTangents = outs; s.closed = closed;
    vec(layer, index).addProperty("ADBE Vector Shape - Group").property("ADBE Vector Shape").setValue(s);
  }
  function addFill(layer, index, color) {
    vec(layer, index).addProperty("ADBE Vector Graphic - Fill").property("ADBE Vector Fill Color").setValue(rgb(color).concat([1]));
  }
  function addStroke(layer, index, color, width) {
    var s = vec(layer, index).addProperty("ADBE Vector Graphic - Stroke");
    s.property("ADBE Vector Stroke Color").setValue(rgb(color).concat([1]));
    s.property("ADBE Vector Stroke Width").setValue(width);
    s.property("ADBE Vector Stroke Line Cap").setValue(2);
    s.property("ADBE Vector Stroke Line Join").setValue(2);
  }
  function zeros(n) { var a = [], i; for (i = 0; i < n; i++) a.push([0, 0]); return a; }
  function polygon(comp, name, pts, color) {
    var l = shapeLayer(comp, name), g = newGroup(l, name);
    addPath(l, g, pts, zeros(pts.length), zeros(pts.length), true);
    addFill(l, g, color);
    return l;
  }
  function rectangle(layer, name, x, y, w, h, radius, fill, stroke, width) {
    var g = newGroup(layer, name), r = vec(layer, g).addProperty("ADBE Vector Shape - Rect");
    r.property("ADBE Vector Rect Size").setValue([w, h]);
    r.property("ADBE Vector Rect Position").setValue([x + w / 2, y + h / 2]);
    r.property("ADBE Vector Rect Roundness").setValue(radius);
    if (fill) addFill(layer, g, fill);
    if (stroke) addStroke(layer, g, stroke, width);
  }
  // Torn outline around a rectangle, in comp coordinates
  function torn(x, y, w, h, seed) {
    if (!TORN) return [[x, y], [x + w, y], [x + w, y + h], [x, y + h]];
    var s = seed, p = [], a = 0;
    function r() { s = (s * 16807) % 2147483647; return s / 2147483647; }
    while (a < w) { p.push([x + a, y + r() * 14 + (r() > 0.85 ? 8 : 0)]); a += 14 + r() * 30; }
    a = 0; while (a < h) { p.push([x + w - r() * 7, y + a]); a += 40 + r() * 50; }
    a = w; while (a > 0) { p.push([x + a, y + h - r() * 14 - (r() > 0.85 ? 8 : 0)]); a -= 14 + r() * 30; }
    a = h; while (a > 0) { p.push([x + r() * 7, y + a]); a -= 40 + r() * 50; }
    return p;
  }
  function icon(comp, name, cx, cy, size, color, at) {
    var l = shapeLayer(comp, "Icon " + name), paths = ICONS[name], g = newGroup(l, name), k = size / 48, i, j, p, a, b, c, t;
    for (i = 0; i < paths.length; i++) {
      p = paths[i]; a = []; b = []; c = [];
      for (j = 0; j < p.v.length; j++) {
        a.push([(p.v[j][0] - 24) * k, (p.v[j][1] - 24) * k]);
        b.push([p.i[j][0] * k, p.i[j][1] * k]);
        c.push([p.o[j][0] * k, p.o[j][1] * k]);
      }
      addPath(l, g, a, b, c, p.c);
    }
    t = vec(l, g).addProperty("ADBE Vector Filter - Trim").property("ADBE Vector Trim End");
    keys(t, [[at + 0.1, 0], [at + 0.65, 100]], false);
    addStroke(l, g, color, 3 * k);
    pos(l).setValue([cx, cy]);
    return l;
  }
  // Text centred on cx, cy by its real ink. Shrinks to fit maxW and maxH, so no dot or tail is cut.
  function text(comp, name, str, font, size, color, cx, cy, maxW, maxH, fill) {
    var l = comp.layers.addText(str), src = l.property("ADBE Text Properties").property("ADBE Text Document"), d = src.value, b, s;
    l.name = name;
    d.resetCharStyle();
    d.font = font; d.fontSize = size; d.applyFill = true; d.fillColor = rgb(color);
    d.tracking = 0;
    d.applyStroke = false;
    d.justification = ParagraphJustification.CENTER_JUSTIFY;
    src.setValue(d);
    try { d = src.value; d.direction = arabic(str) ? ParagraphDirection.DIRECTION_RIGHT_TO_LEFT : ParagraphDirection.DIRECTION_LEFT_TO_RIGHT; src.setValue(d); } catch (e1) {}
    try { d = src.value; d.composerEngine = ComposerEngine.UNIVERSAL_TYPE_ENGINE; d.ligature = true; src.setValue(d); } catch (e3) {}
    try { if (src.value.font !== font || src.value.fontObject.isSubstitute) warn("Font not found: " + font + ". Install it, restart After Effects and run again."); } catch (e2) {}
    b = l.sourceRectAtTime(0, false);
    s = fill ? 100000 : 100;
    if (maxW) s = Math.min(s, 100 * maxW / b.width);
    if (maxH) s = Math.min(s, 100 * maxH / b.height);
    if (s !== 100) { d = src.value; d.fontSize = size * s / 100; src.setValue(d); b = l.sourceRectAtTime(0, false); }
    anc(l).setValue([b.left + b.width / 2, b.top + b.height / 2]);
    pos(l).setValue([cx, cy]);

    return l;
  }
  function effect(layer, matchName, values) {
    try {
      var fx = layer.property("ADBE Effect Parade").addProperty(matchName), i;
      for (i = 0; i < values.length; i++) fx.property(values[i][0]).setValue(values[i][1]);
    } catch (e) { warn("Effect skipped: " + matchName); }
  }
  // Soft shadow only, to lift bare lettering off the footage
  function lift(layer) {
    effect(layer, "ADBE Drop Shadow", [[1, rgb(DARK).concat([1])], [2, 200], [3, 180], [4, 8], [5, 45]]);
  }
  function live(layers, from, to) {
    var i;
    for (i = 0; i < layers.length; i++) { layers[i].inPoint = from; layers[i].outPoint = to; }
  }
  function attach(layers, parent) { var i; for (i = 0; i < layers.length; i++) layers[i].parent = parent; }
  function boil(prop, amount, seed) {
    try { prop.expression = "value + (Math.floor((time + " + seed + ") / 0.4) % 2 ? 1 : -1) * " + amount + ";"; } catch (e) {}
  }
  // Everything drops out of the bottom of frame at the end
  function fall(ctrl, dur, order) {
    var p = pos(ctrl), r = rot(ctrl), t = dur - 0.55 + order * 0.04, p0 = p.valueAtTime(t, true), r0 = r.valueAtTime(t, true);
    p.setValueAtTime(t, p0); p.setValueAtTime(t + 0.1, [p0[0], p0[1] + 130]); p.setValueAtTime(t + 0.38, [p0[0], p0[1] + 2700]); straight(p);
    r.setValueAtTime(t, r0); r.setValueAtTime(t + 0.38, r0 + (order % 2 ? 14 : -14));
  }

  // ---------- BUILDERS ----------
  function buildSlip(comp, e, i, seed) {
    var x = e.x, y = e.y + TOP, cx = x + e.w / 2, cy = y + e.h / 2, L = [], side = i % 2 ? 1 : -1, t = e.at, c, sh, face, edgePts, tx, tw;
    edgePts = torn(x - 9, y - 9, e.w + 18, e.h + 18, 41 + seed * 29 + i * 577);
    sh = polygon(comp, "Shadow " + (i + 1), edgePts, DARK); tr(sh, "ADBE Opacity").setValue(60);
    L.push(sh);
    L.push(polygon(comp, "Torn edge " + (i + 1), edgePts, EDGE));
    face = polygon(comp, "Paper " + (i + 1), torn(x, y, e.w, e.h, 77 + seed * 13 + i * 991), NAVY);
    effect(face, "ADBE Noise", [[1, 5]]);
    L.push(face);
    if (e.layout === "center") {
      L.push(text(comp, e.big, e.big, FONT_BIG, 200, CREAM, cx, cy, e.size, e.h - 64, true));
    } else if (e.layout === "card") {
      L.push(icon(comp, e.icon, cx, y + 96, 116, CYAN, t));
      L.push(text(comp, e.big, e.big, FONT_SMALL, e.size, CREAM, cx, y + 222, e.w - 60, 0));
      if (e.small) L.push(text(comp, e.small, e.small, FONT_SMALL, 56, CYAN, cx, y + 326, e.w - 60, 0));
    } else {
      tx = x + e.w - 70 - e.h * 0.29;
      L.push(icon(comp, e.icon, tx, cy, e.h * 0.58, CYAN, t));
      tw = e.w - 70 - e.h * 0.58 - 100;
      tx = x + 60 + tw / 2;
      L.push(text(comp, e.big, e.big, FONT_SMALL, e.size, CREAM, tx, e.small ? cy + 44 : cy, tw, 0));
      if (e.small) L.push(text(comp, e.small, e.small, FONT_SMALL, 58, CYAN, tx, cy - 92, tw, 0));
    }
    c = control(comp, "MOVE slip " + (i + 1), cx, cy);
    attach(L, c);
    // shadow starts far away and closes as the paper lands
    var s0 = pos(sh).value;
    keys(pos(sh), [[t, [s0[0] + 60, s0[1] + 94]], [t + 0.34, [s0[0] + 11, s0[1] + 14]]], true);
    keys(pos(c), [[t, [cx + side * 120, cy - 260]], [t + 0.34, [cx, cy]]], true);
    keys(rot(c), [[t, e.r + side * 16], [t + 0.34, e.r]], true);
    keys(scl(c), [[t, [140, 140]], [t + 0.34, [100, 100]]], true);
    boil(rot(c), 0.3, i * 0.2);
    L.push(c); live(L, t, comp.duration);
    fall(c, comp.duration, i);
  }

  function buildStamp(comp, e, i) {
    var x = e.x, y = e.y + TOP, cx = x + e.w / 2, cy = y + e.h / 2, t = e.at, L = [], sh, p, c;
    sh = shapeLayer(comp, "Stamp shadow"); rectangle(sh, "shadow", x + 8, y + 10, e.w, e.h, 26, DARK, null, 0);
    tr(sh, "ADBE Opacity").setValue(60);
    p = shapeLayer(comp, "Stamp");
    // first group added sits on top in a shape layer
    rectangle(p, "inner line", x + 15, y + 15, e.w - 30, e.h - 30, 16, null, DARK, 5);
    rectangle(p, "outer line", x + 3, y + 3, e.w - 6, e.h - 6, 24, null, DARK, 6);
    rectangle(p, "fill", x, y, e.w, e.h, 26, CYAN, null, 0);
    L.push(sh); L.push(p);
    L.push(text(comp, e.big, e.big, FONT_SMALL, e.size, DARK, cx, cy, e.w - 80, 0));
    c = control(comp, "MOVE stamp", cx, cy);
    attach(L, c);
    keys(scl(c), [[t, [250, 250]], [t + 0.07, [165, 165]], [t + 0.14, [115, 115]], [t + 0.2, [100, 100]]], false);
    keys(rot(c), [[t, e.r - 10], [t + 0.2, e.r]], false);
    L.push(c); live(L, t, comp.duration);
    fall(c, comp.duration, i);
  }

  // One word that pops in. x = centre of the word, y = baseline.
  function buildWord(comp, str, font, size, color, x, y, at, n) {
    var l, b, c;
    l = text(comp, str, str, font, size, color, 0, 0, 0, 0);
    b = l.sourceRectAtTime(0, false);
    anc(l).setValue([b.left + b.width / 2, 0]);
    pos(l).setValue([x, y]);
    lift(l);
    c = control(comp, "POP " + str, x, y - size * 0.3);
    attach([l], c);
    keys(scl(c), [[at, [50, 50]], [at + 0.2, [112, 112]], [at + 0.33, [100, 100]]], false);
    keys(rot(c), [[at, n % 2 ? 10 : -10], [at + 0.2, n % 2 ? -2 : 2], [at + 0.33, 0]], false);
    live([l, c], at, comp.duration);
    return c;
  }
  function inkOf(comp, str, size) {
    var l = text(comp, "measure", str, FONT_BIG, size, DARK, 0, 0, 0, 0), b = l.sourceRectAtTime(0, false);
    l.remove();
    return b;
  }
  // A line of words. Sized from its real ink, so any font fills the same space.
  function buildLine(comp, e, i) {
    var words = e.big.split(" "), w = [], total = 0, k, b = inkOf(comp, e.big, 200), f = Math.min(e.maxW / b.width, e.maxH / b.height), size = 200 * f, gap, x = e.right, y, c, list = [], q, rtl = arabic(e.big);
    for (k = 0; k < words.length; k++) { w.push(inkOf(comp, words[k], size).width); total += w[k]; }
    gap = Math.max((b.width * f - total) / Math.max(1, words.length - 1), 46);
    y = e.y + TOP - (b.top + b.height / 2) * f;
    for (q = 0; q < words.length; q++) {
      k = rtl ? q : words.length - 1 - q;
      list.push(buildWord(comp, words[k], FONT_BIG, size, e.color, x - w[k] / 2, y, e.words[k], k));
      x -= w[k] + gap;
    }
    c = control(comp, "MOVE line " + (i + 1), e.right, e.y + TOP);
    attach(list, c);
    rot(c).setValue(e.r);
    live([c], e.at, comp.duration);
    fall(c, comp.duration, i);
    boil(rot(c), 0.2, i * 0.2);
  }

  // ---------- RUN ----------
  app.beginUndoGroup("Cutroom paper graphics");
  var done = false, main;
  try {
    if (!app.project) app.newProject();
    var folder = app.project.items.addFolder(DATA.name), g, i, k, G, comp, e, layer, P, t0, cx, cy;
    main = app.project.items.addComp(DATA.name + " - graphics", DATA.w, DATA.h, 1, TOTAL, FPS);
    main.parentFolder = folder;
    for (g = 0; g < DATA.graphics.length; g++) {
      G = {name: DATA.graphics[g].name, start: DATA.graphics[g].start, dur: DATA.graphics[g].dur, items: arrange(DATA.graphics[g])};
      comp = app.project.items.addComp(G.name, W, H, 1, Math.round(G.dur * FPS) / FPS, FPS);
      comp.parentFolder = folder;
      for (i = 0; i < G.items.length; i++) {
        e = G.items[i];
        if (e.k === "slip") buildSlip(comp, e, i, g + 1);
        else if (e.k === "stamp") buildStamp(comp, e, i);
        else buildLine(comp, e, i);
      }
      if (STEP) { comp.frameRate = FPS / 2; comp.preserveNestedFrameRate = true; }
      layer = main.layers.add(comp);
      t0 = Math.round(G.start * FPS) / FPS;
      layer.startTime = t0;
      scl(layer).setValue([100 * FIT, 100 * FIT]);
      pos(layer).setValue([DATA.w / 2, DATA.h - H * FIT / 2]);
      cx = DATA.w / 2; cy = DATA.h - H * FIT / 2;
      // small shake when a stamp lands
      P = pos(layer);
      for (k = 0; k < G.items.length; k++) if (G.items[k].k === "stamp") {
        e = t0 + G.items[k].at + 0.2;
        keys(P, [[e - 0.04, [cx, cy]], [e, [cx + 12 * FIT, cy + 16 * FIT]], [e + 0.07, [cx - 8 * FIT, cy - 7 * FIT]], [e + 0.14, [cx, cy]]], false);
      }
    }
    main.openInViewer();
    done = true;
  } catch (err) {
    alert("Stopped at line " + err.line + ":\n" + err.toString() + "\n\nUse Edit > Undo and keep a copy of this message.");
  }
  app.endUndoGroup();
  if (done) alert("Done: " + DATA.graphics.length + " graphics in \"" + main.name + "\"." + (warnings.length ? "\n\nCheck:\n- " + warnings.join("\n- ") : ""));
})();
