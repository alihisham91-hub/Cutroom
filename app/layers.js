const vm=require('vm'),fs=require('fs'),{createCanvas}=require('@napi-rs/canvas'),cp=require('child_process'),assert=require('assert')
const [input,width,height]=process.argv.slice(2),plan=JSON.parse(fs.readFileSync(input,'utf8'))
const canvas=createCanvas(+width,+height),ctx=canvas.getContext('2d')
let comps=[]
class Property{
 constructor(key){this.name=key;this.keys=[];this.value=key=='ADBE Scale'?[100,100]:key=='ADBE Opacity'?100:key=='ADBE Text Document'?{}:0;this.propertyValueType=key=='ADBE Scale'?2:1}
 setValue(x){this.value=x}
 setValueAtTime(t,x){assert(Number.isFinite(t));this.keys.push([t,x])}
 get numKeys(){return this.keys.length}
 setTemporalEaseAtKey(){}
 at(t){
 if(!this.keys.length)return this.value
 let k=this.keys.findIndex(x=>x[0]>=t)
 if(k===-1)return this.keys.at(-1)[1]
 if(!k)return this.keys[0][1]
 let [a,x]=this.keys[k-1],[b,y]=this.keys[k],v=(t-a)/(b-a)
 let lo=0,hi=1
 for(let j=0;j<12;j++){let p=(lo+hi)/2;let z=3*(1-p)**2*p*.36+3*(1-p)*p*p*.28+p**3;if(z<v)lo=p;else hi=p}
 v=lo*lo*(3-2*lo)
 return Array.isArray(x)?x.map((n,i)=>n+(y[i]-n)*v):x+(y-x)*v
 }}
class Layer{
 constructor(text){this.text=text;this.props={};this.property('ADBE Text Document').value={text}}
 property(k){if(['ADBE Root Vectors Group','ADBE Transform Group','ADBE Text Properties'].includes(k))return this;return this.props[k]??=new Property(k)}
 addProperty(k){return this}
 setParentWithJump(){}
 sourceRectAtTime(){let d=this.property('ADBE Text Document').value;ctx.font=(d.font.includes('Italic')?'italic ':d.font.includes('Bold')?'bold ':'')+d.fontSize+'px '+(d.font.includes('Georgia')?'Georgia':'Arial');return {left:0,top:0,width:ctx.measureText(d.text).width,height:d.fontSize}}
}
function comp(name,w,h,_,duration){
 let layers=[],o={name,duration,ls:layers,layers:{add:x=>new Layer(),addText:t=>add(t),addShape:()=>add(),addNull:()=>add()},get numLayers(){return layers.length},layer:i=>layers[layers.length-i],markerProperty:new Property(),openInViewer(){}}
 function add(t){let l=new Layer(t);layers.push(l);return l}
 comps.push(o);return o
}
function File(path){return {exists:true,parent:{fsName:'demo'}}}
let app={beginUndoGroup(){},endUndoGroup(){},project:{items:{addFolder:()=>({}),addComp:comp},importFile(){return {}}}}
function paint(l,t){
 if(l.guideLayer)return
 let v=k=>l.props['ADBE '+k]?.at(t),[x,y]=v('Position'),[a,b]=v('Scale')||[100,100]
 let rgb=color=>'rgb('+color.map(x=>Math.round(x*255)).join(',')+')'
 ctx.save();ctx.translate(x,y);ctx.rotate((v('Rotate Z')||0)*Math.PI/180);ctx.scale(a/100,b/100);ctx.globalAlpha=(v('Opacity')??100)/100
 if(l.text){
 let d=v('Text Document')
 ctx.fillStyle=rgb(d.fillColor);ctx.font=(d.font.includes('Italic')?'italic ':d.font.includes('Bold')?'bold ':'')+d.fontSize+'px '+(d.font.includes('Georgia')?'Georgia':'Arial')
 ctx.letterSpacing=(d.tracking*d.fontSize/1000)+'px';ctx.textAlign='center';ctx.textBaseline='middle';ctx.fillText(l.text,0,0)
 }else{
 ctx.beginPath()
 if(v('Vector Ellipse Size')){
 let [w,h]=v('Vector Ellipse Size')
 ctx.ellipse(0,0,w/2,h/2,0,(v('Vector Trim Start')||0)*Math.PI/50,(v('Vector Trim End')??100)*Math.PI/50)
 }else{let [w,h]=v('Vector Rect Size');ctx.roundRect(-w/2,-h/2,w,h,v('Vector Rect Roundness'))}
 if(v('Vector Stroke Color')){ctx.strokeStyle=rgb(v('Vector Stroke Color'));ctx.lineWidth=v('Vector Stroke Width');ctx.stroke()}
 else{ctx.fillStyle=rgb(v('Vector Fill Color'));ctx.fill()}
 }
 ctx.restore()
}

const template=fs.readFileSync(__dirname+'/Salma.jsx','utf8').replace('/*PLAN*/null','motionData')
vm.runInNewContext(template,{motionData:plan,app,File,ImportOptions:function(){},$:{fileName:'demo'},MarkerValue:function(){},ParagraphJustification:{CENTER_JUSTIFY:0},KeyframeEase:function(){},PropertyValueType:{TwoD:2,ThreeD:3},alert:e=>{throw Error(e)}},{timeout:15000})
async function exportFrames(){
 const blank=Buffer.alloc(width*height*4)
 for(let i=0;i<Math.round(plan.duration*plan.fps);i++){
  const time=i/plan.fps,j=plan.cues.findIndex(c=>time>=c.start-1e-7&&time<c.start+c.length-1e-7)
  let data=blank
  if(j>=0){
   ctx.resetTransform();ctx.clearRect(0,0,+width,+height);ctx.scale(width/plan.width,height/plan.height)
   for(const l of comps[2+j].ls)paint(l,time-plan.cues[j].start)
   data=Buffer.from(ctx.getImageData(0,0,+width,+height).data.buffer)
  }
  if(!process.stdout.write(data))await new Promise(resolve=>process.stdout.once('drain',resolve))
 }
}
exportFrames().catch(e=>{console.error(e);process.exitCode=1})

