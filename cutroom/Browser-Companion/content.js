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
async function watchVideo(){
 const item={url:location.href.split("?")[0],title:document.title.slice(0,220),author:"",views:"",date:"",observation:"",frames:[],watchIssue:""};
 const videos=[...document.querySelectorAll("video")].filter(v=>v.readyState>=1||v.getBoundingClientRect().width>100);
 if(!videos.length){item.watchIssue="No accessible video element found. Sign in and open the post manually.";return item}
 const video=videos.sort((a,b)=>(b.getBoundingClientRect().width*b.getBoundingClientRect().height)-(a.getBoundingClientRect().width*a.getBoundingClientRect().height))[0];
 try{
  video.scrollIntoView({block:"center",behavior:"instant"});
  video.muted=true;video.playsInline=true;
  if(video.paused){try{await video.play()}catch(_){
    const button=[...document.querySelectorAll("button,[role=button]")].find(x=>/play/i.test((x.getAttribute("aria-label")||"")+" "+(x.innerText||"")));
    if(button)button.click();
    try{await video.play()}catch(__){}
  }}
  const start=video.currentTime,deadline=Date.now()+18000;
  for(let i=0;i<8&&Date.now()<deadline;i++){
   await sleep(i===0?1800:1600);
   if(video.readyState<2)continue;
   if(video.paused&&i>0){try{await video.play()}catch(_){}}
   const frame=await new Promise(resolve=>chrome.runtime.sendMessage({type:"CUTROOM_CAPTURE_FRAME"},r=>resolve(r?.ok?r.dataUrl:"")));
   if(frame)item.frames.push({time:Number(video.currentTime.toFixed(2)),image:frame});
   if(video.ended)break;
  }
  item.observation="Browser playback attempt · "+item.frames.length+" visible frames · "+Number(video.duration||0).toFixed(1)+"s player duration";
  if(!item.frames.length)item.watchIssue="Playback did not produce visible frame captures. The platform may require a manual play click.";
  else if(video.paused&&video.currentTime<=start)item.watchIssue="Playback did not advance; captured frames may be static.";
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
  watchVideo().then(item=>chrome.runtime.sendMessage({type:"CUTROOM_WATCH_RESULT",item}).catch(()=>{}));
 }
});
