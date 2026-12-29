(function(s){
 app.beginUndoGroup("Salma Studio");
 try{
 if(!app.project)app.newProject();
 var dir=new File($.fileName).parent.fsName+"/",W=s.width,H=s.height;
 var comp=app.project.items.addComp(s.name,W,H,1,s.frames/s.fps,s.fps);
 function load(x){return comp.layers.add(app.project.importFile(new ImportOptions(new File(dir+x))));}
 load("plate.mp4").name="01 • Footage";
 for(var i=0;i<s.layers.length;i++){
 var a=s.layers[i],l;
 if(a.type=="text"){
 l=comp.layers.addText(a.text);var p=l.property("Source Text"),d=p.value;
 d.fontSize=W*a.size;d.font=({italic:"PlayfairDisplay-Italic",roman:"PlayfairDisplay-Regular",clean:"Montserrat-Regular",heavy:"Montserrat-Bold",display:"BebasNeue-Regular"})[a.font]||"Arial-BoldMT";d.applyFill=true;
 d.fillColor=[parseInt(a.color.substr(1,2),16)/255,parseInt(a.color.substr(3,2),16)/255,parseInt(a.color.substr(5,2),16)/255];if(a.outline){d.applyStroke=true;d.strokeColor=d.fillColor;d.strokeWidth=W*a.size*a.outline;d.applyFill=false;}p.setValue(d);
 var b=l.sourceRectAtTime(0,false);l.transform.anchorPoint.setValue([b.left+b.width/2,b.top+b.height/2]);
 }else if(a.type!="box"&&a.type!="disc"&&a.type!="ring"){l=load(i+".png");}else{
 l=comp.layers.addShape();var g=l.property("ADBE Root Vectors Group");
 var el=g.addProperty(a.type=="box"?"ADBE Vector Shape - Rect":"ADBE Vector Shape - Ellipse");
 el.property(a.type=="box"?"ADBE Vector Rect Size":"ADBE Vector Ellipse Size").setValue([W*a.size,a.type=="box"?H*(a.height||.1):W*a.size]);
 var ring=a.type=="ring",f=g.addProperty(ring?"ADBE Vector Graphic - Stroke":"ADBE Vector Graphic - Fill");
 f.property(ring?"ADBE Vector Stroke Color":"ADBE Vector Fill Color").setValue([parseInt(a.color.substr(1,2),16)/255,parseInt(a.color.substr(3,2),16)/255,parseInt(a.color.substr(5,2),16)/255]);
 if(ring)f.property("ADBE Vector Stroke Width").setValue(Math.max(2,Math.floor(W/240)));
 }
 l.name=(i+2)+" / "+(a.text||a.type);
 for(var j=0;j<a.keys.length;j++){
 var k=a.keys[j],t=k[0]*(s.frames-1)/s.fps;
 l.transform.position.setValueAtTime(t,[k[1]*W,k[2]*H]);l.transform.scale.setValueAtTime(t,[100*k[3],100*k[3]]);l.transform.opacity.setValueAtTime(t,100*k[4]);l.transform.rotation.setValueAtTime(t,k[5]);
 }
 if(!a.ease)for(var q=0;q<4;q++){
 var prop=[l.transform.position,l.transform.scale,l.transform.opacity,l.transform.rotation][q],ease=new KeyframeEase(0,33.333);
 for(var z=1;z<=prop.numKeys;z++)prop.setTemporalEaseAtKey(z,q==1?[ease,ease]:[ease],q==1?[ease,ease]:[ease]);
 }
 }
 comp.openInViewer();
 }finally{app.endUndoGroup();}
})(score);
