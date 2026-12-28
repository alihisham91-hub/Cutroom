const BASE="http://127.0.0.1:47832";
let running=false,watching=false,scanPending=false;
async function cfg(){return await chrome.storage.local.get(["token","enabled"])}
async function api(path,body,token){const r=await fetch(BASE+path,{method:"POST",headers:{"Content-Type":"application/json","X-Cutroom-Companion":token||""},body:JSON.stringify(body||{})});if(!r.ok)throw new Error("Cutroom connection failed ("+r.status+")");return r.json()}
const wait=ms=>new Promise(resolve=>setTimeout(resolve,ms));
async function waitTab(tabId,timeout=18000){
 const end=Date.now()+timeout;
 while(Date.now()<end){try{const tab=await chrome.tabs.get(tabId);if(tab.status==="complete")return true}catch(_){return false}await wait(350)}
 return false;
}
async function watchPosts(rows,platform,token,searchTabId){
 if(watching)return;watching=true;let tabId=null;
 try{
  for(const item of rows.slice(0,12)){
   if(!tabId){const tab=await chrome.tabs.create({url:item.url,active:true});tabId=tab.id}
   else await chrome.tabs.update(tabId,{url:item.url,active:true});
   if(!tabId||!await waitTab(tabId))continue;
   await wait(2200);
   try{await chrome.tabs.sendMessage(tabId,{type:"CUTROOM_WATCH",platform,url:item.url})}
   catch(_){await api("/companion/ingest",{platform,items:[{...item,watchIssue:"Content script unavailable on this post"}]},token);continue}
   await chrome.storage.session.remove("watchResult");
   const deadline=Date.now()+240000;let done=false;
   while(Date.now()<deadline&&!done){
    await wait(900);
    const state=await chrome.storage.session.get("watchResult");
    if(state.watchResult){
     const result=state.watchResult;await chrome.storage.session.remove("watchResult");
     await api("/companion/ingest",{platform,items:[result]},token);done=true;
    }
   }
   if(!done)await api("/companion/ingest",{platform,items:[{...item,watchIssue:"Playback timed out or was blocked"}]},token);
   await wait(700);
  }
 }finally{
  watching=false;
  if(searchTabId){try{await chrome.tabs.remove(searchTabId)}catch(_){}}
 }
}
async function poll(){
 if(running||watching||scanPending)return;running=true;
 try{
  const c=await cfg();if(!c.token||!c.enabled)return;
  const cmd=await api("/companion/next",{},c.token);
  if(cmd){const tab=await chrome.tabs.create({url:cmd.url,active:true});if(tab?.id&&await waitTab(tab.id)){await wait(1800);scanPending=true;chrome.tabs.sendMessage(tab.id,{type:"CUTROOM_SCAN",platform:cmd.platform}).catch(()=>{scanPending=false;});}}
 }catch(e){console.warn("Cutroom companion:",e.message)}finally{running=false}
}
chrome.alarms.create("cutroom-poll",{periodInMinutes:0.08});
chrome.alarms.onAlarm.addListener(poll);
chrome.runtime.onMessage.addListener((msg,sender,reply)=>{
 (async()=>{
  if(msg.type==="CUTROOM_CONNECT"){const r=await api("/companion/connect",{code:msg.code});await chrome.storage.local.set({token:r.token,enabled:true});reply({ok:true});return}
  if(msg.type==="CUTROOM_STATUS"){const c=await cfg();reply({paired:!!c.token,enabled:!!c.enabled});return}
  if(msg.type==="CUTROOM_CAPTURE_FRAME"){
   if(!sender.tab?.id||sender.tab.windowId==null)throw Error("No active browser tab.");
   const [active]=await chrome.tabs.query({active:true,windowId:sender.tab.windowId});
   if(!active||active.id!==sender.tab.id)throw Error("Keep the video tab visible while Cutroom watches it.");
   const dataUrl=await chrome.tabs.captureVisibleTab(sender.tab.windowId,{format:"jpeg",quality:42});
   reply({ok:true,dataUrl});return;
  }
  if(msg.type==="CUTROOM_SCAN_RESULT"){
   scanPending=false;
   const c=await cfg();if(!c.token)throw Error("Pair the extension first.");
   let shot="";try{if(sender.tab?.windowId!=null)shot=await chrome.tabs.captureVisibleTab(sender.tab.windowId,{format:"jpeg",quality:42})}catch(_){}
   const rows=(msg.items||[]).map((x,i)=>({...x,screenshot:i===0?shot:""}));
   const r=await api("/companion/ingest",{platform:msg.platform,items:rows},c.token);
   reply({ok:true,...r});
   if(rows.length)watchPosts(rows,msg.platform,c.token,sender.tab?.id).catch(e=>console.warn("Cutroom watch queue:",e.message));
   return;
  }
  if(msg.type==="CUTROOM_WATCH_RESULT"){
   await chrome.storage.session.set({watchResult:msg.item});reply({ok:true});return;
  }
  if(msg.type==="CUTROOM_DISCONNECT"){
   const c=await cfg();if(c.token)await api("/companion/disconnect",{},c.token);
   await chrome.storage.local.remove(["token","enabled"]);reply({ok:true});return;
  }
 })().catch(e=>reply({ok:false,error:e.message}));return true;
});
chrome.runtime.onInstalled.addListener(()=>chrome.alarms.create("cutroom-poll",{periodInMinutes:0.08}));
