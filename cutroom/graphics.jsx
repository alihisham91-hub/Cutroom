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

  for(var i=0;i<data.items.length;i++){
   var c=data.items[i];
   if(c.aep){useTemplate(c);continue;}
   var layer=comp.layers.addText(c.copy);
   layer.name=c.kind+" "+(i+1);
   var prop=layer.property("ADBE Text Properties").property("ADBE Text Document"),doc=prop.value;
   doc.fontSize=Math.round(Math.min(data.w,data.h)*0.067);
   doc.applyFill=true;doc.fillColor=[parseInt(hex.substr(1,2),16)/255,parseInt(hex.substr(3,2),16)/255,parseInt(hex.substr(5,2),16)/255];doc.applyStroke=true;doc.strokeColor=[0.04,0.04,0.04];
   doc.strokeWidth=Math.max(1,doc.fontSize/24);doc.strokeOverFill=false;
   doc.justification=ParagraphJustification.CENTER_JUSTIFY;
   if(style.font){try{doc.font=style.font;}catch(e){warnings.push("Font unavailable. Check "+style.font);}}
   if(data.rtl || /[\u0600-\u06ff]/.test(c.copy)){try{doc.direction=ParagraphDirection.DIRECTION_RIGHT_TO_LEFT;}catch(ignored){warnings.push("Check Arabic direction.")}}
   prop.setValue(doc);
   if(style.font && prop.value.font!=style.font)warnings.push("Verify font substitution on "+layer.name);
   layer.inPoint=c.start;layer.outPoint=c.end;
   var t=layer.property("ADBE Transform Group"),r=layer.sourceRectAtTime(c.start,false);
   var scale=Math.min(100,80*data.w/Math.max(1,r.width));
   t.property("ADBE Anchor Point").setValue([r.left+r.width/2,r.top+r.height/2]);
   t.property("ADBE Position").setValue([data.w/2,data.h*(c.position=="lower"?0.65:0.21)]);
   var a=t.property("ADBE Scale"),o=t.property("ADBE Opacity"),d=Math.min(0.16,(c.end-c.start)/3);
   if(style.animation=='slide'||style.animation=='fade'){
    a.setValue([scale,scale]);
    if(style.animation=='slide'){
     var pos=t.property("ADBE Position"),xy=pos.value;
     pos.setValueAtTime(c.start,[xy[0],xy[1]+data.h*.04]);pos.setValueAtTime(c.start+d,xy);
    }
   }else{
   a.setValueAtTime(c.start,[scale*.94,scale*.94]);a.setValueAtTime(c.start+d,[scale,scale]);
   }
   o.setValueAtTime(c.start,0);o.setValueAtTime(c.start+d,100);o.setValueAtTime(c.end-d,100);o.setValueAtTime(c.end,0);
  }
  comp.openInViewer();if(warnings.length)alert(warnings.join("\n"));
 }catch(err){alert("Cutroom stopped. Undo Cutroom graphics to revert partial changes. "+err.toString());}finally{app.endUndoGroup();}
})();
