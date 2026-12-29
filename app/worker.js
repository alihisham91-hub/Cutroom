'use strict';
const canvas=new OffscreenCanvas(W,H), ctx=canvas.getContext('2d',{willReadFrequently:true});
const clamp=(v,a=0,b=1)=>Math.max(a,Math.min(v,b)),mix=(a,b,t)=>a+(b-a)*t,
ease=t=>.5-.5*Math.cos(Math.PI*clamp(t)),out=t=>1-(1-clamp(t))**4,
gate=(a,b,t)=>clamp((t-a)/(b-a)), TAU=2*Math.PI;
function rand(n){let t=Math.sin(n*36.125+3.71)*45243.555;return t-Math.floor(t)}
function label(text,x,y,size,font='Heavy',color='#ffffff',align='center'){
 ctx.font=size+'px '+font;ctx.textAlign=align;ctx.textBaseline='middle';ctx.fillStyle=color;ctx.fillText(text,x,y)
}
const send=self.postMessage.bind(self)
self.onmessage=async({data})=>{
 try{
  if(data.fonts){
   for(const [name,url] of data.fonts){
    const font=new FontFace(name,url);await font.load();self.fonts.add(font)
   }
   send({ready:true});return
  }
  const {i,image}=data,source=image?await createImageBitmap(image):null;
  ctx.reset();ctx.save();
  draw(ctx,W,H,i/FPS,i/(N-1),source,params);
  ctx.restore();if(source)source.close();
  const result=await canvas.convertToBlob({type:'image/png'});
  send({result})
 }catch(e){send({error:String(e)+' '+e.stack})}
}
