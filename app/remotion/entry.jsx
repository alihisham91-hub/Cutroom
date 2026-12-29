import React,{useState,useLayoutEffect} from 'react';
import {registerRoot,Composition,useCurrentFrame,useVideoConfig,AbsoluteFill,OffthreadVideo,staticFile,delayRender,continueRender,cancelRender} from 'remotion';
function element(n,key){
 if(n==null||typeof n!=='object')return n;
 if(Array.isArray(n))return n.map(element);
 return React.createElement(n.tag,{...n.attrs,key},element(n.children));
}
let fonts;
function Film({source,hideSource}){
 const frame=useCurrentFrame(),{width,height}=useVideoConfig();
 const [scene,setScene]=useState(null)
 useLayoutEffect(()=>{
   const handle=delayRender('Salma frame '+frame);let mounted=true;
   if(!fonts)fonts=Promise.all(['Heavy','Clean','Display','Roman','Italic'].map(async n=>{let f=new FontFace(n,'url('+staticFile(n+'.ttf')+')');document.fonts.add(await f.load())}));
   Promise.all([fetch(staticFile('s'+frame+'.json')).then(r=>r.json()),fonts]).then(([data])=>{if(mounted){setScene(data);requestAnimationFrame(()=>continueRender(handle))}}).catch(cancelRender)
   return ()=>{mounted=false;continueRender(handle)}
 },[frame]);
 return <AbsoluteFill style={{width,height,overflow:'hidden',fontFamily:'Clean'}}>{source&&!hideSource?<OffthreadVideo muted src={staticFile('plate.mp4')} style={{height:'100%',width:'100%',objectFit:'contain'}}/>:null}{element(scene)}</AbsoluteFill>
}
function Root(){return <Composition id="Salma" component={Film} durationInFrames={240} fps={30} width={1280} height={720} calculateMetadata={({props})=>({durationInFrames:props.frames,width:props.width,height:props.height})}/>}
registerRoot(Root);
