// Cutroom. Run from After Effects with a project open. Creates a new transparent composition.
(function(){
 var data=/*DATA*/null;
 if(!data || !app.project) {alert("Run the generated handoff script with a project open.");return;}
 app.beginUndoGroup("Cutroom graphics");
 try{
  var comp=app.project.items.addComp("Cutroom | Callouts",data.w,data.h,1,data.duration,data.fps);
  for(var i=0;i<data.items.length;i++){
   var c=data.items[i],layer=comp.layers.addText(c.copy);
   layer.name=c.kind+" "+(i+1);
   var prop=layer.property("ADBE Text Properties").property("ADBE Text Document"),doc=prop.value;
   doc.fontSize=Math.round(Math.min(data.w,data.h)*0.067);
   doc.applyFill=true;doc.fillColor=[1,1,1];doc.applyStroke=true;doc.strokeColor=[0.04,0.04,0.04];
   doc.strokeWidth=Math.max(1,doc.fontSize/24);doc.strokeOverFill=false;
   doc.justification=ParagraphJustification.CENTER_JUSTIFY;
   if(data.rtl){try{doc.direction=ParagraphDirection.DIRECTION_RIGHT_TO_LEFT;}catch(ignored){}}
   prop.setValue(doc);
   layer.inPoint=c.start;layer.outPoint=c.end;
   var t=layer.property("ADBE Transform Group"),r=layer.sourceRectAtTime(c.start,false);
   var scale=Math.min(100,80*data.w/Math.max(1,r.width));
   t.property("ADBE Anchor Point").setValue([r.left+r.width/2,r.top+r.height/2]);
   t.property("ADBE Position").setValue([data.w/2,data.h*(c.position=="lower"?0.65:0.21)]);
   var a=t.property("ADBE Scale"),o=t.property("ADBE Opacity"),d=Math.min(0.16,(c.end-c.start)/3);
   a.setValueAtTime(c.start,[scale*.94,scale*.94]);a.setValueAtTime(c.start+d,[scale,scale]);
   o.setValueAtTime(c.start,0);o.setValueAtTime(c.start+d,100);o.setValueAtTime(c.end-d,100);o.setValueAtTime(c.end,0);
  }
  comp.openInViewer();
 }finally{app.endUndoGroup();}
})();
