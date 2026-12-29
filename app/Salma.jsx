// Salma / Cutroom. Native AE layers. No project is closed or overwritten.
(function(){
 var D=/*PLAN*/null;
 if(!D){alert("Generate this script in Cutroom first.");return;}
 if(!app.project)app.newProject();
 var project=app.project,empty=!project.file&&project.numItems===0;
 var base=File($.fileName).parent, W=D.width,H=D.height,F=D.fps,T=D.duration,U=Math.min(W,H)/1080;
 var speed=1,root,art,files,master,foot={},missing=[],c,L,A,B,X,Y,R;
 function col(hex){return [parseInt(hex.substr(1,2),16)/255,parseInt(hex.substr(3,2),16)/255,parseInt(hex.substr(5,2),16)/255];}
 function comp(n,d){var o=project.items.addComp(n,W,H,1,d,F);o.parentFolder=root;o.motionBlur=true;o.shutterAngle=165;return o;}
 function tr(l,k){return l.property("ADBE Transform Group").property("ADBE "+k);}
 function set(l,k,v){tr(l,k).setValue(v);}
 function key(p,t,v){p.setValueAtTime(t,v);}
 function soften(p){
  var n=p.propertyValueType===PropertyValueType.TwoD?2:p.propertyValueType===PropertyValueType.ThreeD?3:1;
  for(var j=1;j<=p.numKeys;j++){
   var a=[],b=[];for(var i=0;i<n;i++){a.push(new KeyframeEase(0,72));b.push(new KeyframeEase(0,36));}
   p.setTemporalEaseAtKey(j,a,b);
   if(p.isSpatial){p.setSpatialAutoBezierAtKey(j,false);var zero=p.propertyValueType===PropertyValueType.ThreeD_SPATIAL?[0,0,0]:[0,0];p.setSpatialTangentsAtKey(j,zero,zero);}
  }
 }
 function curve(p,times,vals){for(var j=0;j<times.length;j++)key(p,L*Math.pow(times[j],speed),vals[j]);soften(p);}
 function place(l,n,x,y){l.name=n;l.motionBlur=true;set(l,"Position",[x,y]);return l;}
 function vector(n,x,y,w,h,r,ink,stroke,oval){
  var l=place(c.layers.addShape(),n,x,y),g=l.property("ADBE Root Vectors Group");
  var path=g.addProperty(oval?"ADBE Vector Shape - Ellipse":"ADBE Vector Shape - Rect");
  path.property(oval?"ADBE Vector Ellipse Size":"ADBE Vector Rect Size").setValue([w,h]);
  if(!oval)path.property("ADBE Vector Rect Roundness").setValue(r);
  var paint=g.addProperty(stroke?"ADBE Vector Graphic - Stroke":"ADBE Vector Graphic - Fill");
  paint.property(stroke?"ADBE Vector Stroke Color":"ADBE Vector Fill Color").setValue(ink);
  if(stroke)paint.property("ADBE Vector Stroke Width").setValue(stroke);
  return l;
 }
 function label(n,s,x,y,size,ink,max,font,track){
  var l=c.layers.addText(s),src=l.property("ADBE Text Properties").property("ADBE Text Document"),d=src.value;
  d.font=font;d.fontSize=size*U;d.applyFill=true;d.fillColor=ink;d.applyStroke=false;d.tracking=track;d.justification=ParagraphJustification.CENTER_JUSTIFY;src.setValue(d);
  var box=l.sourceRectAtTime(0,false);
  if(box.width>max){d.fontSize=d.fontSize*max/box.width;src.setValue(d);box=l.sourceRectAtTime(0,false);}
  set(l,"Anchor Point",[box.left+box.width/2,box.top+box.height/2]);
  return place(l,n,x,y);
 }
 function show(l,delay,dx,dy,alpha){
  var t=tr(l,"Position"),p=t.value;
  curve(t,[delay,delay+.255,.839,.997],[[p[0]+dx,p[1]+dy],p,p,[p[0]-dx*.36,p[1]-dy*.56]]);
  curve(tr(l,"Opacity"),[delay,delay+.128,.861,.997],[0,alpha,alpha,0]);
 }
 function bloom(l,delay){
  curve(tr(l,"Scale"),[delay,delay+.26,delay+.34,.82,.998],[[4,4],[107,107],[100,100],[100,100],[70,70]]);
 }
 function line(n,x,y,w,ink,delay){
  var l=vector(n,x,y,w,3*U,1,ink,0,false);
  curve(tr(l,"Scale"),[delay,delay+.32,.77,.99],[[0,100],[100,100],[100,100],[0,100]]);
 }
 function arc(n,x,y,w,h,ink,delay,angle){
  var l=vector(n,x,y,w,h,0,ink,3*U,true),g=l.property("ADBE Root Vectors Group"),trim=g.addProperty("ADBE Vector Filter - Trim");
  curve(trim.property("ADBE Vector Trim End"),[delay,delay+.43,.91],[0,73,97]);
  curve(trim.property("ADBE Vector Trim Start"),[delay,.55,.999],[0,12,97]);
  curve(tr(l,"Rotate Z"),[0,1],[angle,angle+115]);
 }
 function cue(plan,index){
  speed=plan.speed||1;L=plan.length;c=comp("GFX "+(index+1)+"  /  "+plan.kind+"  /  "+plan.title,L);
  c.parentFolder=art;c.comment=plan.rule;
  A=col(plan.ink);B=col(plan.paper);var accent=col(plan.accent);
  X=W*.5;Y=H*plan.y;R=U*plan.radius;
  var l,i,off,bold="Arial-BoldMT",serif="Georgia-Italic",plain="ArialMT";
  var w=Math.min(W*.84,1220*U),px=U*plan.size;
  if(plan.kind==="Orbit"){
   arc("01  /  Outer filament",X,H*.48,W*.76,H*.63,accent,.01,-38);
   arc("02  /  Inner filament",X,H*.48,W*.72,H*.60,B,.08,136);
   for(i=0;i<4;i++){
    off=i%2===0?-1:1;
    var x=X+off*W*(.283+i*.024),y=H*(i<2?.355:.621);
    l=vector("Flare "+(i+1),x,y,(17+i*6)*U,(17+i*6)*U,0,i%2?accent:B,0,true);
    show(l,.07+i*.035,off*64*U,110*U,100);bloom(l,.08+i*.036);
    l=vector("Glint "+(i+1),x,y,3*U,74*U,1,B,0,false);
    show(l,.07+i*.035,off*64*U,110*U,93);set(l,"Rotate Z",35);
   }
   l=vector("Porcelain capsule",X,Y,w,153*U,77*U,B,0,false);show(l,.01,0,84*U,96);
   l=label("Hero / edit text",plan.title,X,Y,96,A,w*.83,serif,-26);show(l,.09,0,76*U,100);
   line("Gold inlay",X,Y+93*U,w*.43,accent,.13);
  }else if(plan.kind==="Cascade"){
   for(i=0;i<3;i++){
    var side=i-1;
    l=vector("Swatch "+(i+1),X+side*w*.262,Y-85*U,w*.355,242*U,24*U,i===0?accent:i===1?A:B,0,false);
    show(l,.02+i*(.018+plan.stagger),-side*w*.22,100*U,94);
    curve(tr(l,"Rotate Z"),[.02,.37,.8,.99],[0,side*21,side*16,0]);
   }
   for(i=0;i<3;i++){
    var code=label("Index "+(i+1),"0"+(i+1),X+(i-1)*w*.27,Y-152*U,49,i===2?A:B,w*.19,bold,-20);
    show(code,.18+.02*i,0,56*U,92);set(code,"Rotate Z",(i-1)*16);
   }
   l=vector("Glass face",X,Y+26*U,w,156*U,27*U,A,0,false);show(l,.11,0,82*U,91);
   l=vector("Specular rim",X,Y+26*U,w,156*U,27*U,B,2*U,false);show(l,.11,0,82*U,74);
   l=label("Card title",plan.title,X,Y+26*U,85,B,w*.84,bold,-38);show(l,.18,0,63*U,100);
   Y+=42*U;
  }else if(plan.kind==="Kinetic"){
   var parts=plan.title.split(" "), nn=Math.min(4,parts.length),gap=113*U;
   if(parts.length>nn)parts[nn-1]=parts.slice(nn-1).join(" ");
   for(i=0;i<nn;i++){
    var oy=Y+gap*(i-(nn-1)/2),dir=i%2?1:-1;
    l=vector("Ribbon "+(i+1),X+dir*30*U,oy,w*.84,112*U,0,i%2?accent:A,0,false);
    set(l,"Rotate Z",-4);show(l,.045*i,dir*w*.6,0,100);
    l=label("Word "+(i+1),parts[i],X+dir*30*U,oy,96,i%2?A:B,w*.75,bold,-35);
    set(l,"Rotate Z",-4);show(l,.055+.045*i,-dir*w*.26,0,100);
   }
  }else if(plan.kind==="Prism"){
   for(i=0;i<14;i++){
    var theta=i*2*Math.PI/14,dx=Math.cos(theta),dy=Math.sin(theta);
    l=vector("Ray "+(i+1),X+dx*w*.44,Y+dy*130*U,16*U,(33+17*(i%3))*U,9*U,i%2?B:accent,0,false);
    set(l,"Rotate Z",i*360/14+90);
    show(l,.013*i,-dx*w*.4,-dy*110*U,100);bloom(l,.013*i);
   }
   l=label("Ink shadow",plan.title,X+5*U,Y+6*U,125,A,w*.78,bold,-43);show(l,.07,0,90*U,100);
   l=label("Prismatic headline",plan.title,X,Y,125,B,w*.78,bold,-43);show(l,.12,0,90*U,100);
  }else if(plan.kind==="Signal"){
   X=W*.5;w=Math.min(.72*W,1080*U);
   for(i=0;i<12;i++){
    var t=i/11;
    l=vector("Scale tick "+i,X+w*(t-.5),Y-118*U,3*U,(i%3===0?28:14)*U,1,A,0,false);
    show(l,.02+i*.012,0,24*U,91);
   }
   l=vector("Read head",X,Y-118*U,14*U,35*U,5*U,accent,0,false);
   curve(tr(l,"Position"),[0,.46,.81,1],[[X-w*.5,Y-118*U],[X+w*.17,Y-118*U],[X+w*.38,Y-118*U],[X+w*.5,Y-118*U]]);
   curve(tr(l,"Opacity"),[0,.14,.81,.97],[0,100,100,0]);
   l=vector("Interface surface",X,Y,w,186*U,31*U,A,0,false);show(l,.01,0,54*U,97);
   for(i=0;i<6;i++){
    l=vector("Meter "+(i+1),X-w*.409+i*16*U,Y,9*U,(i%3+1)*21*U,4*U,accent,0,false);
    curve(tr(l,"Scale"),[0,.16+i*.027,.38+i*.018,.65,.95],[[100,0],[100,132],[100,65],[100,110],[100,0]]);
   }
   l=label("Live data",plan.title,X+w*.07,Y-8*U,69,B,w*.63,plain,0);show(l,.105,69*U,0,100);
   line("Progress",X+w*.07,Y+53*U,w*.62,accent,.14);
  }else{
   var words=plan.title.split(" "),first=words.shift(),second=words.join(" ");
   Y-=54*U;var ex=X-w*.13;
   l=label("Display / first",first,ex,Y-(second?45:0)*U,159,A,w*.745,bold,-60);
   show(l,.015,-188*U,0,100);
   if(second){
    l=label("Display / second",second,X+w*.155,Y+106*U,158,A,w*.665,serif,-35);
    show(l,.093,plan.axis==="horizontal"?203*U:135*U,59*U,100);
    line("Baseline",X-w*.257,Y+98*U,w*.35,A,.11);
   }
   for(i=0;i<8;i++){
    l=vector("Sunburst / "+(i+1),X+w*.37,Y-47*U,10*U,138*U,5*U,accent,0,false);
    curve(tr(l,"Rotate Z"),[0,.48,.99],[i*22.5-70,i*22.5,i*22.5+45]);bloom(l,.05+i*.009);
    curve(tr(l,"Opacity"),[.03,.21,.8,.98],[0,100,100,0]);
   }
  }
  if(plan.caption && plan.kind!=="Orbit"){
   var railY=Y+147*U,railX=X,rw=w*.52;
   if(plan.kind=="Editorial"){railX=X-w*.285;railY=Y+169*U;rw=w*.33;}
   if(plan.kind=="Cascade"){railY=Y+131*U;} if(plan.kind=="Kinetic"||plan.kind=="Prism")railY=Y-240*U;
   l=vector("Caption rail",railX,railY,rw,58*U,29*U,B,0,false);show(l,.06,0,38*U,99);
   l=label("Secondary copy",plan.caption,railX,railY,27,A,rw*.84,bold,105);show(l,.115,0,40*U,100);
  }
  if(plan.caption && plan.kind==="Orbit"){
   l=label("Brand signature",plan.caption,X,Y+147*U,31,A,w*.7,bold,160);show(l,.18,0,44*U,100);
  }
  var rig=c.layers.addNull(L);rig.name="MOVE / SCALE entire cue";rig.guideLayer=true;
  set(rig,"Position",[X,Y]);
  // Set the neutral transform before parenting animated layers.
  set(rig,"Anchor Point",[X,Y]);
  for(i=2;i<=c.numLayers;i++)c.layer(i).setParentWithJump(rig);
  var layer=master.layers.add(c);layer.startTime=plan.start;
  master.markerProperty.setValueAtTime(plan.start,new MarkerValue(plan.kind+" / "+plan.title));
  return c;
 }
 app.beginUndoGroup("Salma editable motion");
 try{
  root=project.items.addFolder("SALMA  /  "+D.title);
  art=project.items.addFolder("02  GFX  /  EDIT HERE");art.parentFolder=root;
  files=project.items.addFolder("03  SOURCE MEDIA");files.parentFolder=root;
  master=comp("01  MASTER  /  "+D.title,T);
  var edit=comp("04  EDIT  /  Source trims",T),i,row,f,item,cl;
  for(i=0;i<D.shots.length;i++){
   row=D.shots[i];f=new File(row.path);
   if(!f.exists)f=new File(base.fsName+"/"+row.file);
   if(!f.exists){missing.push(row.file);continue;}
   if(!foot[row.path]){item=project.importFile(new ImportOptions(f));item.parentFolder=files;foot[row.path]=item;}
   cl=edit.layers.add(foot[row.path]);cl.startTime=row.at-row.a;cl.inPoint=row.at;cl.outPoint=Math.min(T,row.at+row.len);
   var k=100*Math.min(W/cl.width,H/cl.height);set(cl,"Scale",[k,k]);
  }
  master.layers.add(edit);
  for(i=0;i<D.cues.length;i++)cue(D.cues[i],i);
  master.time=Math.min(T*.48,1.4);master.openInViewer();
  var output=new File(base.fsName+"/"+D.save+".aep");
  if(empty&&!output.exists)project.save(output);
  if(missing.length)alert("Graphics built. Relink missing media or put these files beside the JSX and rebuild in an empty project:\n"+missing.join("\n"));
 }catch(e){alert("Salma failed at line "+e.line+" — "+e.toString());}
 finally{app.endUndoGroup();}
})();
