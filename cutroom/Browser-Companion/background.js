const BASE="http://127.0.0.1:47832";
let running=false;
async function cfg(){return await chrome.storage.local.get(["token","enabled"])}
async function api(path,body,token){const r=await fetch(BASE+path,{method:"POST",headers:{"Content-Type":"application/json","X-Cutroom-Companion":token||""},body:JSON.stringify(body||{})});if(!r.ok)throw new Error("Cutroom connection failed ("+r.status+")");return r.json()}
async function poll(){if(running)return;running=true;try{const c=await cfg();if(!c.token||!c.enabled)return;const cmd=await api("/companion/next",{},c.token);if(cmd){const tab=await chrome.tabs.create({url:cmd.url,active:true});await new Promise(r=>setTimeout(r,6500));if(tab?.id)chrome.tabs.sendMessage(tab.id,{type:"CUTROOM_SCAN",platform:cmd.platform}).catch(()=>{});}}catch(e){console.warn("Cutroom companion:",e.message)}finally{running=false}}
chrome.alarms.create("cutroom-poll",{periodInMinutes:0.08});
chrome.alarms.onAlarm.addListener(poll);
chrome.runtime.onMessage.addListener((msg,sender,reply)=>{
 (async()=>{if(msg.type==="CUTROOM_CONNECT"){const r=await api("/companion/connect",{code:msg.code});await chrome.storage.local.set({token:r.token,enabled:true});reply({ok:true});return}
 if(msg.type==="CUTROOM_STATUS"){const c=await cfg();reply({paired:!!c.token,enabled:!!c.enabled});return}
 if(msg.type==="CUTROOM_SCAN_RESULT"){const c=await cfg();if(!c.token)throw Error("Pair the extension first.");let shot="";try{if(sender.tab?.windowId!=null)shot=await chrome.tabs.captureVisibleTab(sender.tab.windowId,{format:"jpeg",quality:48})}catch(_){};const rows=(msg.items||[]).map((x,i)=>({...x,screenshot:i===0?shot:""}));const r=await api("/companion/ingest",{platform:msg.platform,items:rows},c.token);reply({ok:true,...r});return}
 if(msg.type==="CUTROOM_DISCONNECT"){const c=await cfg();if(c.token)await api("/companion/disconnect",{},c.token);await chrome.storage.local.remove(["token","enabled"]);reply({ok:true});return}
 })().catch(e=>reply({ok:false,error:e.message}));return true;
});
chrome.runtime.onInstalled.addListener(()=>chrome.alarms.create("cutroom-poll",{periodInMinutes:0.08}));
