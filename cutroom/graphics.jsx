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
   var scale=Math.min(100,78*data.w/Math.max(1,r.width),12*data.h/Math.max(1,r.height));
   t.property("ADBE Anchor Point").setValue([r.left+r.width/2,r.top+r.height/2]);
   t.property("ADBE Position").setValue([data.w/2,data.h*(c.position=="lower"?0.65:0.21)]);
   animate(layer,c,r,scale,c.animation||style.animation||"pop",doc.fillColor);
  }
  comp.openInViewer();if(warnings.length)alert(warnings.join("\n"));
 }catch(err){alert("Cutroom stopped. Undo Cutroom graphics to revert partial changes. "+err.toString());}finally{app.endUndoGroup();}
})();
