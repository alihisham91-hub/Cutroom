function platform() {
  const host = location.hostname.replace(/^www\./, "");
  if (host.includes("instagram")) return "instagram";
  if (host.includes("tiktok")) return "tiktok";
  return "youtube";
}
function extract() {
  const site=platform(),out=[],seen=new Set();
  for(const anchor of document.querySelectorAll("a[href]")){
    let u;try{u=new URL(anchor.href,location.href)}catch(_){continue}
    const path=u.pathname;
    const ok=site==="instagram"?/^\/(reel|reels|p)\//.test(path):site==="tiktok"?/^\/@[^/]+\/video\//.test(path):/^\/shorts\//.test(path);
    if(!ok)continue;
    const url=u.origin+path;if(seen.has(url))continue;seen.add(url);
    let node=anchor;for(let i=0;i<5&&node&&node.parentElement;i++)node=node.parentElement;
    const text=(node?.innerText||anchor.innerText||anchor.getAttribute("aria-label")||"").replace(/\s+/g," ").trim();
    out.push({url,title:text.slice(0,220),author:(text.match(/@([\w.]+)/)||[])[0]||"",
      views:(text.match(/[\d,.]+\s*[KMB]?\s*(?:views|plays)/i)||[])[0]||"",
      date:(text.match(/(?:\d{4}-\d{2}-\d{2}|\d+\s*(?:h|d|w)\s*ago)/i)||[])[0]||"",observation:text.slice(0,450)});
    if(out.length>=20)break;
  }return out;
}
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
async function compressFrame(dataUrl){
 const image=new Image();image.src=dataUrl;
 await new Promise((resolve,reject)=>{image.onload=resolve;image.onerror=reject});
 const scale=Math.min(1,480/image.width);
 const canvas=document.createElement("canvas");
 canvas.width=Math.max(2,Math.round(image.width*scale));canvas.height=Math.max(2,Math.round(image.height*scale));
 canvas.getContext("2d").drawImage(image,0,0,canvas.width,canvas.height);
 return canvas.toDataURL("image/jpeg",0.48);
}
async function watchVideo(expectedUrl){
 const item={url:expectedUrl||location.href.split("?")[0],title:document.title.slice(0,220),author:"",views:"",date:"",observation:"",frames:[],watchIssue:""};
 const videos=[...document.querySelectorAll("video")].filter(v=>v.readyState>=1||v.getBoundingClientRect().width>100);
 if(!videos.length){item.watchIssue="No accessible video element found. Sign in and open the post manually.";return item}
 const video=videos.sort((a,b)=>(b.getBoundingClientRect().width*b.getBoundingClientRect().height)-(a.getBoundingClientRect().width*a.getBoundingClientRect().height))[0];
 const capture=async()=>{
  const response=await new Promise(resolve=>chrome.runtime.sendMessage({type:"CUTROOM_CAPTURE_FRAME"},r=>resolve(r?.ok?r.dataUrl:"")));
  if(response){try{item.frames.push({time:Number(video.currentTime.toFixed(2)),image:await compressFrame(response)})}catch(_){}}
 };
 const seek=async(seconds)=>{
  if(Math.abs(video.currentTime-seconds)<0.4)return;
  await new Promise(resolve=>{
   const timer=setTimeout(resolve,5000);
   const done=()=>{clearTimeout(timer);video.removeEventListener("seeked",done);resolve()};
   video.addEventListener("seeked",done,{once:true});
   try{video.currentTime=seconds}catch(_){clearTimeout(timer);resolve()}
  });
 };
 try{
  video.scrollIntoView({block:"center",behavior:"instant"});
  video.muted=true;video.playsInline=true;
  const duration=Number.isFinite(video.duration)?video.duration:0;
  if(duration>0.5&&duration<=45){
   try{video.currentTime=0}catch(_){}
   try{await video.play()}catch(_){
    const button=[...document.querySelectorAll("button,[role=button]")].find(x=>/play/i.test((x.getAttribute("aria-label")||"")+" "+(x.innerText||"")));
    if(button)button.click();
    try{await video.play()}catch(__){}
   }
   const interval=Math.max(350,Math.min(2200,duration*1000/24));
   const deadline=Date.now()+45000;
   let last=-1;
   for(let i=0;i<24&&Date.now()<deadline;i++){
    await sleep(interval);
    if(video.paused&&!video.ended){try{await video.play()}catch(_){}}
    if(video.currentTime>last+0.15||video.ended){await capture();last=video.currentTime}
    if(video.ended)break;
   }
   item.observation="Automatic playback sampled across "+duration.toFixed(1)+" seconds · "+item.frames.length+" timed frames.";
  }else if(duration>45){
   for(let i=0;i<24;i++){
    const target=Math.max(0,Math.min(duration-0.25,duration*i/23));
    await seek(target);
    try{await video.play()}catch(_){}
    await sleep(1250);
    await capture();
    try{video.pause()}catch(_){}
   }
   item.observation="Timeline-spaced visual sampling across full "+duration.toFixed(1)+" second duration · "+item.frames.length+" frames.";
  }else{
   try{await video.play()}catch(_){}
   for(let i=0;i<16;i++){await sleep(1000);if(video.currentTime>0.1)await capture();if(video.ended)break}
   item.observation="Best-effort live/unknown-duration playback sample · "+item.frames.length+" frames.";
  }
  if(!item.frames.length)item.watchIssue="Playback did not produce visible frame captures. The platform may require a manual play click.";
 }catch(e){item.watchIssue=String(e.message||e).slice(0,180)}
 return item;
}
chrome.runtime.onMessage.addListener((message)=>{
 if(message.type==="CUTROOM_SCAN"){
  let attempts=0;const timer=setInterval(()=>{
   attempts++;const items=extract();
   if(items.length||attempts>=8){clearInterval(timer);chrome.runtime.sendMessage({type:"CUTROOM_SCAN_RESULT",platform:message.platform||platform(),items}).catch(()=>{})}
   else window.scrollBy(0,Math.max(450,innerHeight*.75));
  },1800);
 }
 if(message.type==="CUTROOM_WATCH"){
  watchVideo(message.url).then(item=>chrome.runtime.sendMessage({type:"CUTROOM_WATCH_RESULT",item}).catch(()=>{}));
 }
});
