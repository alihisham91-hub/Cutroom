const pr=require("premierepro"),uxp=require("uxp"),fs=uxp.storage.localFileSystem;
const $=id=>document.getElementById(id), controls={},pages={},tabs={};
let base="",checked=false,available="";
let state={media:[]},rows=[],token="",timer,waiting="",connected=false,hw,dirty=false,undo=null,sourcePage=0,audioPage=0,editPage=0;
const value=k=>String(controls[k].value||"").trim(), yes=k=>!!controls[k].checked;
const clone=o=>JSON.parse(JSON.stringify(o)),note=s=>$("note").textContent=s;
function el(parent,tag,text,cls){
 const n=document.createElement(tag);
 if(cls)n.className=cls;if(text!=null)n.textContent=String(text);
 parent.appendChild(n);return n;
}
const p=(a,t,c)=>el(a,"p",t,c),line=a=>el(a,"div",null,"row"),card=a=>el(a,"div",null,"card"),title=(a,t)=>p(a,t,"title");
function clear(a){while(a.firstChild)a.removeChild(a.firstChild)}
function btn(a,t,f,accent=false){
 const b=el(a,"button",t,accent?"active":"");
 b.addEventListener("click",async()=>{b.disabled=true;note("");try{await f()}catch(e){note(e.message||String(e))}finally{b.disabled=false;if(t==="Install on exit"&&!available)b.disabled=true}});
 return b;
}
function field(a,k,label,init="",type="text"){
 if(type==="check"){
  const l=el(a,"label");const x=controls[k]=el(l,"input");x.type="checkbox";x.checked=init===true;el(l,"span"," "+label);return x;
 }
 p(a,label,"muted");
 const x=controls[k]=el(a,type==="long"?"textarea":type==="list"?"select":"input");
 if(type==="list"){
  for(const pair of init){const [v,t]=Array.isArray(pair)?pair:[pair,pair];const opt=el(x,"option",t);opt.value=v}
  x.selectedIndex=0;x.value=Array.isArray(init[0])?init[0][0]:init[0];
 }else{if(type==="text")x.type="text";x.value=init}
 return x;
}
const choose=(a,k,t,opts)=>field(a,k,t,opts,"list"),check=(a,k,t,on=false)=>field(a,k,t,on,"check");
function show(name){
 for(const n of Object.keys(pages)){pages[n].style.display=n===name?"block":"none";tabs[n].className=n===name?"active":""}
 $("workspace").scrollTop=0;
}
for(const n of ["Engine","Media","Brief","Sound","Edit","Review","Deliver"]){
 pages[n]=el($("workspace"),"div");tabs[n]=btn($("tabs"),n,()=>show(n))
}
async function api(route,data={},binary=false){
 if(!token)throw Error("Connect in Engine first.");
 const r=await fetch(base+route,{method:"POST",headers:{"Content-Type":"application/json","X-Cut":token},body:JSON.stringify(data)});
 if(!r.ok){if(r.status===403)throw Error("Reconnect to the engine.");let err;try{err=(await r.json()).error}catch(_){}throw Error(err||"Engine request failed.")}
 return binary?r.arrayBuffer():r.json();
}
async function poll(){
 clearTimeout(timer);
 try{
  const s=await api("panel");$("status").textContent=s.status;
  if(s.busy){if(!connected){connected=true;refreshMetrics()}timer=setTimeout(poll,1400);return}
  const next=await api("state");
  if(!connected||["scan","analyze","pipeline"].includes(waiting)||next.shoot!==state.shoot){
   rows=clone(next.rows||[]);dirty=false;undo=null;editPage=sourcePage=0;
   if(next.shoot)controls.folder.value=next.shoot;
  }
  state=next;connected=true;waiting="";render();refreshMetrics();
 }catch(e){note("Engine unavailable. "+e.message)}
}
async function job(route,data){
 if(waiting)throw Error("Wait for the current job or refresh.");
 waiting=route;
 try{await api(route,{...data,performance:value("performance")})}catch(e){waiting="";throw e}
 await poll()
}
async function connect(){
 let key="";
 if(!key){
  const entries=await (await fs.getPluginFolder()).getEntries();
  const config=entries.find(f=>f.name==="port.txt");
  if(!config)throw Error("Missing connection settings. Install the migration package.");
  const port=(await config.read()).trim();
  if(!/^[0-9]{4,5}$/.test(port)||+port>65535||+port<1024)throw Error("Bad local port");
  base="http://127.0.0.1:"+port+"/";
  const identity=await fetch(base+"cutroom-identity");
  if(!identity.ok||(await identity.json()).id!=="com.cutroom.studio.windows")throw Error("Unexpected local service. No pairing key sent.");
  const session=entries.find(f=>f.name==="session.txt");
  if(!session)throw Error("Pairing file missing. Reinstall Cutroom.");
  key=(await session.read()).trim();
 }
 if(!/^[\w-]{43}$/.test(key))throw Error("Invalid session key.");
 token=key;await api("panel");await poll();if(!checked){checked=true;checkRelease().catch(e=>updateMsg.textContent=e.message)}
}
let pendingLaunch=null;
function launch(){
 if(!pendingLaunch)pendingLaunch=startEngine().finally(()=>{pendingLaunch=null});
 return pendingLaunch
}
async function startEngine(){
 $("status").textContent="Connecting to Cutroom…";
 try{await connect();return}catch(_){}
 $("status").textContent="Starting local engine…";
 const root=await fs.getPluginFolder();
 let msg;try{msg=await uxp.shell.openPath(root.nativePath+"\\Launch.cmd","Start the local Cutroom processing engine.")}catch(e){msg=e.message||"Launch blocked."}
 if(msg)throw Error("Run Start.cmd once and click Connect. "+msg);
 for(let i=0;i<35;i++){await new Promise(r=>setTimeout(r,600));try{await connect();return}catch(_){}}
 note("Check %LOCALAPPDATA%/Cutroom/engine.log, then retry.")
}
async function save(name,data,binary=false){
 const file=await fs.getFileForSaving(name,{types:[name.split(".").pop()]});
 if(file){if(binary)await file.write(data,{format:uxp.storage.formats.binary});else await file.write(data);note("Saved "+file.name)}
}
async function pick(k,folder=true){
 const f=folder?await fs.getFolder():await fs.getFileForOpening();
 if(f){controls[k].value=f.nativePath;if(k==="assets")controls.rights.checked=false}
}
function inspect(a,obj){
 if(obj==null)return;
 if(typeof obj!=="object"){p(a,obj);return}
 for(const [key,v] of Object.entries(obj)){
  if(v==null||v==="")continue;
  if(typeof v==="object"){
   if(!Object.keys(v).length)continue;
   const c=card(a);title(c,Array.isArray(obj)?"#"+(+key+1):key.toUpperCase());inspect(c,v)
  }else p(a,(Array.isArray(obj)?"":key+"  ·  ")+v)
 }
}
function details(a,label,obj){
 if(!obj)return;
 const box=el(a,"div");let open=false;
 const b=btn(box,"+ "+label,()=>{open=!open;clear(body);b.textContent=(open?"− ":"+ ")+label;if(open)inspect(body,obj)});
 const body=el(box,"div");
}
btn($("bar"),"Refresh",poll);btn($("bar"),"Stop",async()=>{await api("stop");note("Stop requested after the current task.")});
const E=pages.Engine,M=pages.Media,B=pages.Brief,S=pages.Sound,T=pages.Edit,R=pages.Review,D=pages.Deliver;
title(E,"01   /   Local engine · Cutroom 2.4.0");
let bar=line(E);btn(bar,"Start engine",launch,true);btn(bar,"Connect",connect);
p(E,"Automatic startup enabled. If blocked, run Start.cmd from %LOCALAPPDATA%/Cutroom and connect.","muted");
btn(E,"Shut down engine",async()=>{
 if(dirty)throw Error("Save selects before shutting down.");
 await api("shutdown");clearTimeout(timer);connected=false;token="";waiting="";
 $("status").textContent="Engine stopped. Click Start engine to resume."
});
p(E,"Save the handoff first. Shutting down clears engine session results.","muted");
const updateCard=card(E);
title(updateCard,"Updates");
p(updateCard,"GitHub · alihisham91-hub/Cutroom","muted");
const updateLast=p(updateCard,"","muted"),updateMsg=p(updateCard,"Checks when the panel connects.");
async function checkRelease(){
 available="";installUpdate.disabled=true;
 const info=await api("updates/info");
 updateLast.textContent=info.last||"";
 cancelUpdate.disabled=!info.queued;
 if(info.queued){updateMsg.textContent="Waiting for Premiere to close.";return}
 updateMsg.textContent="Checking GitHub Releases…";
 try{
  const found=await api("updates/check");
  available=found.version||"";
  installUpdate.disabled=!available;
  updateMsg.textContent=available?"Available · "+available:"Up to date · "+info.current;
 }catch(e){updateMsg.textContent=e.message}
}
btn(updateCard,"Check for updates",checkRelease);
p(updateCard,"Save your handoff and selects first. Installation ends the engine session when Premiere closes.","muted");
const installUpdate=btn(updateCard,"Install on exit",async()=>{
 if(dirty||waiting)throw Error("Save manual changes and wait for processing first.");
 if(!available)throw Error("Check for a new release first.");
 updateMsg.textContent="Downloading and verifying "+available+"…";
 try{
  await api("updates/queue",{version:available});
  available="";cancelUpdate.disabled=false;
  updateMsg.textContent="Verified. Quit Premiere to install. Wait for Adobe to finish before reopening.";
 }catch(e){updateMsg.textContent=e.message}
});
const cancelUpdate=btn(updateCard,"Cancel update",async()=>{
 await api("updates/cancel");updateMsg.textContent="Cancelled. Check again to reschedule.";
});
installUpdate.disabled=true;cancelUpdate.disabled=true;
title(E,"Processing");
choose(E,"mode","AI mode",[["hybrid","Hybrid · GPU + Pro text"],["local","Local GPU"],["cli","Antigravity · Pro"]]);
choose(E,"performance","Workload · applies to the next job",[["auto","Auto · follows PC activity"],["background","Background · 4B / 8 threads"],["quality","Quality · 8B / 18 threads"]]).addEventListener("change",()=>{hw=null;refreshMetrics()});
const monitorBox=card(E),loadText=p(monitorBox,"Waiting for engine"),memoryText=p(monitorBox,""),profileText=p(monitorBox,""),cacheText=p(monitorBox,"","muted"),health=p(monitorBox,"","muted");
let resourceTimer,reading=false;
async function refreshMetrics(){
 clearTimeout(resourceTimer);
 if(!connected||reading)return;
 reading=true;
 try{
  const v=await api("resources",{performance:value("performance")});
  if(!v.cache)return;
  const name=v.busy?v.active:v.next;
  loadText.textContent="CPU "+v.cpu+"%    GPU "+(v.gpu==null?"n/a":v.gpu+"%");
  memoryText.textContent="RAM "+(v.ram-v.available).toFixed(1)+" / "+v.ram+" GiB"+(v.total?"    VRAM "+(v.total-v.free).toFixed(1)+" / "+v.total+" GiB":"    VRAM n/a");
  profileText.textContent=(v.busy?"Active":"Next")+" · "+name+" · "+(v.busy?v.threads:name==="quality"?18:8)+" threads · "+(name==="quality"?2:5)+" GiB reserve target";
  cacheText.textContent=(v.vision||"Vision idle")+" · Speech "+v.speech+(v.audio?" · CLAP "+v.audio:"")+
   "\nReused · "+v.cache.shots+" shots · "+v.cache.speech+" transcripts · "+v.cache.audio+" sounds";
  health.textContent=v.warning||"";
 }catch(e){health.textContent="Monitor disconnected"}
 finally{reading=false;if(connected&&typeof window!=="undefined")resourceTimer=setTimeout(refreshMetrics,3000)}
}
p(E,"Auto prefers Background during PC use. After 90 idle seconds, spare capacity can enable Quality. Manual vision picks override model size.","muted");
choose(E,"local","Local vision",["auto",...[2,4,8,32].map(n=>"qwen3-vl:"+n+"b-instruct")]);
choose(E,"speech","Optional local speech",[["","Off"],["ar","Arabic"],["en","English"],["auto","Detect language"]]);
choose(E,"cloud","Antigravity model",["gemini-3.8-flash-medium","gemini-4-hydrogen-medium","gemini-4-neon-medium","gemini-helium-medium","gemini-4-argon-medium"]);
check(E,"personal","Pro modes · I verified personal login, credits off and no paid billing.");
const specs=el(E,"div"),profile=el(E,"div");
btn(E,"Detect PC",async()=>{hw=await api("hardware",{performance:value("performance")});clear(specs);p(specs,(hw.cpu||hw.system)+" · "+hw.ram+" GiB");for(const g of hw.cards)p(specs,g.name+" · "+(g.free==null?"Unknown":g.free)+" GiB free");p(specs,hw.online?"Recommended · "+(hw.recommended||"Low memory")+" "+(hw.download||""):"Start Ollama and rescan.");details(specs,"Hardware details",hw)});
btn(E,"Download recommended model",()=>{if(!hw||!hw.recommended)throw Error("Detect PC first.");return job("install",{model:hw.recommended})});
btn(E,"Clear memory cache",async()=>{await api("reset");note("In-memory replies cleared. Disk selects remain.")});
const approvals=[];
function approve(a){
 const c=card(a),k="consent"+approvals.length;approvals.push(k);
 const desc=p(c,"","muted");controls[k+"desc"]=desc;check(c,k,"I authorize this mode for the next AI action.");return k
}
function privacy(){
 for(const k of approvals){controls[k].checked=false;controls[k+"desc"].textContent=({local:"Local inference on this PC.",hybrid:"Hybrid sends project text and transcripts to Google. Vision runs locally.",cli:"Pro sends video proxies and project text to Google."})[value("mode")]}
}
controls.mode.addEventListener("change",privacy);
const test=approve(E);btn(E,"Test with synthetic video",()=>ai("verify",test));
title(M,"02   /   Source footage");
field(M,"folder","Shoot folder");bar=line(M);btn(bar,"Browse",()=>pick("folder"));btn(bar,"Scan folder",()=>{if(!value("folder"))throw Error("Choose footage first.");replaceCheck();return job("scan",{folder:value("folder")})},true);
p(M,"Scanning replaces the working cut and previous team results. Save first.","muted");
field(M,"search","Filter sources").addEventListener("input",()=>{sourcePage=0;sources()});
const library=el(M,"div");
title(B,"03   /   Project");
field(B,"name","Sequence name","Client edit");field(B,"target","Duration in seconds","45");
field(B,"brief","Client brief","Open with the strongest visual. Avoid duplicate takes and end on a hero shot.","long");
field(B,"focus","Audience, must-keep moments and brand rules","","long");
check(B,"egypt","Egyptian Arabic · protect spoken cues");
field(B,"script","Script · السكريبت بالمصري","","long").setAttribute("dir","auto");
field(B,"style","Sound, captions and motion direction","","long");
p(B,"Set up music and automatic mixing under Sound. A new edit replaces the last team run.","muted");
const runOK=approve(B);btn(B,"Run full team edit",()=>ai("pipeline",runOK),true);
btn(B,"Quick assembly",()=>ai("analyze",runOK));btn(B,"Pitch creative directions",()=>ai("creative",runOK));
title(S,"04   /   Sound designer");
field(S,"assets","Local music and effects folder").addEventListener("input",()=>controls.rights.checked=false);btn(S,"Browse library",()=>pick("assets"));
check(S,"rights","I have rights to use these assets for this project.");
choose(S,"listener","Analysis",[["acoustic","Acoustic"],["clap","CLAP · requires installed listener"]]);
check(S,"first","Choose music before editing");choose(S,"strength","Beat alignment",[["balanced","Balanced · 160 ms"],["gentle","Gentle · 80 ms"],["tight","Strong · 250 ms"]]);
check(S,"autoMix","Mix automatically after picture review");check(S,"bed","Use a music bed",true);
field(S,"tags","Music keywords and tempo");field(S,"music","Music target · dBFS","-23");field(S,"sfx","Effects target · dBFS","-16");
btn(S,"Analyze library",()=>{audioPage=0;return job("listen-library",mix())},true);
btn(S,"Mix recommended cut",()=>job("mix",mix(false)));
p(S,"Music first includes a bed and an automatic mix. Manual edits stay separate.","muted");
field(S,"query","Search sounds").addEventListener("input",()=>{audioPage=0;sounds()});
choose(S,"kind","Category",[["all","All"],"music","sfx","review"]).addEventListener("change",()=>{audioPage=0;sounds()});
const catalog=el(S,"div");
function mix(first=yes("first")){
 if(!yes("rights")||!value("assets"))throw Error("Choose and authorize your library in Sound.");
 const music=+value("music"),sfx=+value("sfx");
 if(![music,sfx].every(n=>n>=-48&&n<=-8))throw Error("Use targets from −48 to −8 dBFS.");
 return {performance:value("performance"),folder:value("assets"),authorized:true,listener:value("listener"),music,sfx,bed:first||yes("bed"),tags:value("tags"),musicFirst:first,strength:value("strength")}
}
function projectData(){
 const d={egypt:yes("egypt"),performance:value("performance")};
 for(const k of ["name","brief","script","style","target","focus","mode","speech","cloud","local"])d[k]=value(k);
 return d
}
function replaceCheck(){if(dirty)throw Error("Save your selects in Edit before replacing the cut.")}
async function ai(route,key){
 const d=projectData();
 if(!yes(key))throw Error("Authorize the next action above.");
 if(d.mode!=="local"&&!yes("personal"))throw Error("Confirm Pro usage settings in Engine.");
 if(route!=="verify"&&(!d.name||!(Number.isInteger(+d.target)&&+d.target>0&&+d.target<=3600)))throw Error("Enter a name and 1–3600 whole seconds in Brief.");
 if(["pipeline","analyze"].includes(route)&&!state.media.length)throw Error("Scan footage first.");
 if(["pipeline","analyze"].includes(route))replaceCheck();
 if(route==="pipeline"&&(yes("first")||yes("autoMix")))d.mixOptions=mix();
 if(["rough","teamcut"].includes(route)){d.rows=assembly().rows;d.source="assembly"}
 if(["finish","teamfile"].includes(route)){d.file=value("file");d.source="export";if(!d.file)throw Error("Choose a finished video.")}
 if(d.source==="export"&&yes("attachMap")){
  d.brief+=timingBrief(snapshot);controls.attachMap.checked=false;
 }
 d.permission=true;d.personal=yes("personal");privacy();
 await job(route.startsWith("team")?"team":route,d)
}
function paged(a,items,page,go,draw){
 const count=Math.ceil(items.length/8);page=Math.max(0,Math.min(page,count-1));
 const r=line(a);p(r,items.length+" items"+(count>1?" · "+(page+1)+"/"+count:""));
 if(page)btn(r,"Previous",()=>go(page-1));
 if(page+1<count)btn(r,"Next",()=>go(page+1));
 items.slice(page*8,page*8+8).forEach((x,i)=>draw(card(a),x,i+page*8))
}
async function monitor(data,path){
 if(!path)path=(await api("monitor",data)).path;
 if(!await pr.SourceMonitor.openFilePath(path))throw Error("Premiere could not open "+path);
 note("Loaded in Source Monitor. Press Play to audition.")
}
function sources(){
 clear(library);details(library,"Scan issues",state.issues);
 paged(library,state.media.filter(m=>m.name.toLowerCase().includes(value("search").toLowerCase())),sourcePage,n=>{sourcePage=n;sources()},(c,m)=>{
  p(c,m.name);p(c,m.seconds.toFixed(2)+" s · "+m.w+" × "+m.h+" · "+m.fps+" fps "+m.note,"muted");
  const r=line(c);btn(r,"Monitor",()=>monitor(null,m.path));btn(r,"Add to edit",()=>{change(()=>rows.push({id:m.id,a:0,b:m.seconds,label:m.name}));note("Added · "+rows.length+" clips")})
 })
}
function sounds(){
 clear(catalog);const cat=state.catalog;if(!cat)return;
 p(catalog,cat.engine+" · "+cat.cached+" cached · "+cat.duplicates+" duplicates");details(catalog,"Warnings",cat.warnings);
 const hits=cat.items.filter(x=>(value("kind")==="all"||value("kind")===x.kind)&&JSON.stringify(x).toLowerCase().includes(value("query").toLowerCase()));
 paged(catalog,hits,audioPage,n=>{audioPage=n;sounds()},(c,x)=>{
  p(c,x.label+" · "+x.kind);p(c,[x.duration+" s",x.bpm?x.bpm+" BPM":"",x.tags].filter(Boolean).join(" · "),"muted");
  btn(c,"Audition",()=>monitor({kind:"audio",digest:x.digest}));details(c,"Analysis",x);
  const l=line(c);for(const kind of ["music","sfx","review","auto"])btn(l,kind==="review"?"Exclude":kind,async()=>{Object.assign(x,await api("category",{digest:x.digest,kind}));sounds()})
 })
}
title(T,"05   /   Working cut");
p(T,"Times are source seconds. Preview loads up to 90 seconds. Save before a new scan or team run.","muted");
bar=line(T);btn(bar,"Save selects",saveEdit,true);btn(bar,"Load selects",loadEdit);btn(bar,"Undo",()=>{if(undo){rows=undo;dirty=true;undo=null;edit()}});
const timeline=el(T,"div");
function change(fn){if(waiting)throw Error("Editing resumes after processing.");undo=clone(rows);fn();dirty=true;edit()}
function assembly(){if(!rows.length)throw Error("Add clips in Media or run an edit first.");return {rows,name:value("name")||"Working cut"}}
async function saveEdit(){
 const d=projectData();d.rows=rows.map(x=>({...x,path:state.media[x.id].path}));
 const file=await fs.getFileForSaving("Selects.json",{types:["json"]});
 if(file){await file.write(JSON.stringify(d,null,2));dirty=false;note("Saved "+file.name)}
}
async function loadEdit(){
 replaceCheck();
 const f=await fs.getFileForOpening({types:["json"]});if(!f)return;
 const d=JSON.parse(await f.read()),loaded=d.rows.map(x=>{
  const m=state.media.find(y=>x.path===y.path);
  if(!m||!(+x.a>=0&&+x.b>+x.a&&+x.b<=m.seconds+.001))throw Error("Check source paths and ranges. Scan the original shoot first.");
  return {...x,id:m.id,a:+x.a,b:+x.b}
 });
 change(()=>rows=loaded);dirty=false;
 for(const k of ["name","brief","focus","script","style","target"])controls[k].value=String(d[k]||"");
 controls.egypt.checked=!!d.egypt;controls.rights.checked=controls.personal.checked=false;privacy();
 note("Loaded working cut. Team outputs remain tied to the original run.")
}
function edit(){
 clear(timeline);const b=state.production;
 if(b&&b.versions)for(const [v,cut] of Object.entries(b.versions))btn(timeline,"Load "+v,()=>{editPage=0;change(()=>rows=clone(cut))});
 title(timeline,rows.reduce((n,x)=>n+x.b-x.a,0).toFixed(2)+" s"+(dirty?"  ·  Unsaved":""));
 paged(timeline,rows,editPage,n=>{editPage=n;edit()},(c,x,i)=>{
  const m=state.media[x.id];p(c,(i+1)+"   "+m.name);p(c,x.label||"","muted");
  const l=line(c);
  function input(label,v){p(l,label);const n=el(l,"input");n.type="text";n.style.width="78px";n.value=String(+v.toFixed(5));return n}
  const a=input("In",x.a),b=input("Out",x.b);
  if(x.spoken)p(c,"Protected dialogue","muted");
  else btn(c,"Apply trim",()=>{const start=+a.value,end=+b.value;if(!(start>=0&&end>start&&end<=m.seconds+.00001))throw Error("Check range · max "+m.seconds+" s");change(()=>{x.a=start;x.b=Math.min(end,m.seconds)})});
  const r=line(c);btn(r,"Preview",()=>monitor({...x,kind:"clip"}));
  if(i)btn(r,"Up",()=>change(()=>rows.splice(i-1,0,rows.splice(i,1)[0])));
  if(i+1<rows.length)btn(r,"Down",()=>change(()=>rows.splice(i+1,0,rows.splice(i,1)[0])));
  btn(r,"Remove",()=>change(()=>rows.splice(i,1)))
 })
}
title(R,"06   /   Screening room");
p(R,"Review the Cutroom assembly, or choose a rendered export to review your finished Premiere timeline.","muted");
function scrollPanel(direction){
 const w=$("workspace");
 w.scrollTop=Math.max(0,(w.scrollTop||0)+direction*Math.max(80,Math.floor((w.clientHeight||220)*.78)));
}
btn($("bar"),"↑ Up",()=>scrollPanel(-1));
btn($("bar"),"↓ Down",()=>scrollPanel(1));
async function optionalRead(o,method){
 try{return await o[method]()}catch(_){return null}
}
async function scanSequence(){
 const project=await pr.Project.getActiveProject();
 const seq=project&&await project.getActiveSequence();
 if(!seq)throw Error("Open a Premiere sequence first.");
 const data={sequence:seq.name||"Active sequence",units:"seconds",clips:[],warnings:[]};
 const kind=(pr.Constants||pr.constants).TrackItemType.CLIP;
 for(const type of ["Video","Audio"]){
  const count=await seq["get"+type+"TrackCount"]();
  for(let i=0;i<count;i++){
   const track=type[0]+(i+1);
   try{
    const t=await seq["get"+type+"Track"](i);
    const muted=await optionalRead(t,"isMuted");
    const items=await t.getTrackItems(kind,false);
    let n=0;
    for(const item of items){
     const id=track+"."+ ++n;
     try{
      const c={id,track,muted,name:await optionalRead(item,"getName")||id};
      for(const [field,method] of [["start","getStartTime"],["end","getEndTime"],["sourceIn","getInPoint"],["sourceOut","getOutPoint"]]){
       const time=await optionalRead(item,method);
       c[field]=time&&Number.isFinite(time.seconds)?time.seconds:null;
       if(c[field]===null)data.warnings.push(id+" missing "+field);
      }
      c.speed=await optionalRead(item,"getSpeed");
      c.reversed=await optionalRead(item,"isSpeedReversed");
      c.disabled=await optionalRead(item,"isDisabled");
      data.clips.push(c);
     }catch(e){data.warnings.push(id+" unavailable")}
    }
   }catch(e){data.warnings.push(track+" unavailable: "+String(e.message||e))}
  }
 }
 data.clips.sort((a,b)=>(a.start==null?Infinity:a.start)-(b.start==null?Infinity:b.start));
 return data
}
const stamp=x=>x==null?"?":x.toFixed(3);
function timing(c){
 return c.id+"  "+stamp(c.start)+"–"+stamp(c.end)+"  /  "+stamp(c.sourceIn)+"–"+stamp(c.sourceOut)
 + (c.muted?" muted":"")+(c.disabled?" disabled":"")+(c.reversed?" reversed":"")+(c.speed!=null&&c.speed!==1?" speed="+c.speed:"")
}
function timingBrief(map){
 if(!map||!map.clips.length)throw Error("Scan the matching sequence first.");
 const lines=map.clips.map(timing).join("\n");
 if(lines.length>6000)throw Error("Timing map too long for a single review. Turn off attachment or scan a shorter sequence.");
 return "\nPremiere clip snapshot (seconds): track.item timeline start–end / source In–Out. ? means unknown. "+map.warnings.length+" scan warnings. Reference clip IDs when suggesting trims. Check against export, do not assume hidden layers are visible or infer unused frames, nested edits or speed ramps.\n"+lines
}
let snapshot=null;
title(R,"Premiere sequence · read only");
p(R,"Open an edited sequence, then scan. Times in seconds. Rescan after editing or switching sequences.","muted");
const actions=line(R),summary=p(R,""),list=el(R,"div");
function paintMap(page){
 clear(list);
 paged(list,snapshot.clips,page,n=>paintMap(n),(a,c)=>{
  p(a,c.name);p(a,"Timeline / Source In–Out","muted");p(a,timing(c))
 })
}
btn(actions,"Scan active sequence",async()=>{
 snapshot=null;controls.attachMap.checked=false;clear(list);summary.textContent="Reading tracks…";
 try{
  snapshot=await scanSequence();
  summary.textContent=snapshot.sequence+" · "+snapshot.clips.length+" clips · "+snapshot.warnings.length+" warnings\n"+snapshot.warnings.slice(0,3).join("\n");
  paintMap(0)
 }catch(e){summary.textContent="Scan failed.";throw e}
},true);
btn(actions,"Save clip map",()=>{if(!snapshot)throw Error("Scan first.");return save("Premiere-clips.json",JSON.stringify(snapshot,null,2))});
check(R,"attachMap","Include timing snapshot in next export review. I matched the full export to this sequence from its start.");
p(R,"Hybrid and Pro send attached timings and track IDs to Google. Clip names stay out of the timing attachment.","muted");

field(R,"file","Finished export");btn(R,"Choose video",()=>pick("file",false));
const reviewOK=approve(R);
for(const [route,label] of [["rough","Director · edit"],["teamcut","Team · edit"],["finish","Director · export"],["teamfile","Team · export"]])btn(R,label,()=>ai(route,reviewOK));
const report=el(R,"div");
function review(){
 clear(report);const b=state.production,r=state.report;
 if(r){
  title(report,r.title||"Latest report");p(report,r.summary||"");
  for(const x of [...(r.options||[]),...(r.notes||[])]){
   const c=card(report);inspect(c,x);btn(c,"Append to brief",()=>{controls.brief.value=value("brief")+"\n"+(x.plan||x.edit);note("Added to Brief.")})
  }
  details(report,"Full report",r);
  btn(report,"Save report",()=>save("Review.json",JSON.stringify(r,null,2)));
  btn(report,"Save notes",()=>save("Notes.txt",readable(r)))
 }
 if(!b)return;
 title(report,b.name+" · "+b.result);
 if(b.music)p(report,b.music.label+" · "+(b.music.bpm||"Accents")+" · "+b.music.reason);
 for(const [k,label] of Object.entries({discussion:"Raw footage discussion",rounds:"Directions and votes",v1Reason:"V1 rationale",review:"V1 screening",changes:"Changes",v2Reason:"V2 rationale",checks:"Final checks",coverage:"Script check",cues:"Sound and motion",snap:"Beat adjustments",warnings:"Warnings"}))details(report,label,b[k]);
 btn(report,"Save meeting",()=>save("Meeting.json",JSON.stringify(b,null,2)))
}
function readable(o){
 return typeof o==="object"&&o!==null?Object.entries(o).map(([k,v])=>k+"  ·  "+readable(v)).join("\n\n"):String(o)
}
title(D,"07   /   Premiere handoff");
p(D,"Working cut includes applied manual edits and original source sound.");
btn(D,"Import working cut",()=>importCut("working"),true);
btn(D,"Save working XML",async()=>save("Working.xml",await api("export",assembly(),true),true));
const delivery=el(D,"div");
async function importCut(version){
 const project=await pr.Project.getActiveProject();if(!project)throw Error("Open a project first.");
 const {path}=version==="working"?await api("working-file",assembly()):await api("panel-file",{version});
 note("Import manually if needed · "+path);
 try{
  if(await project.importFiles([path],false,await project.getRootItem(),false))note("Import requested. Verify the sequence, timecodes and audio tracks.")
 }catch(e){note("File > Import · "+path)}
}
function render(){
 clear(profile);details(profile,"Last model test",state.profile);
 sources();sounds();edit();review();clear(delivery);
 const m=state.mix,b=state.production;if(!b||!b.selected)return;
 title(delivery,b.name+" · "+b.selected);
 p(delivery,"Team snapshot only. Subsequent manual changes stay in the working cut.","muted");
 btn(delivery,"Import picture + source audio",()=>importCut("picture"));
 if(m){
  btn(delivery,"Import editable mix",()=>importCut("mix"),true);btn(delivery,"Import rendered levels",()=>importCut("render"));
  btn(delivery,"Monitor mix",()=>monitor({kind:"mix"}));btn(delivery,"Open mix folder",()=>api("openmix"));
  details(delivery,"Placements and levels",m.events);details(delivery,"Mix warnings",m.warnings)
 }
 const extras=["Finishing.txt"];
 if((b.points||[]).some(x=>x.text))extras.push("Dialogue.srt");
 if((b.cues||[]).some(plan=>(plan.items||[]).some(x=>["title","callout","emphasis"].includes(x.kind))))extras.push("Cutroom-Graphics.jsx");
 if(b.music)extras.push("Beat-map.csv");
 for(const name of extras)btn(delivery,"Save "+name,async()=>save(name,await api("asset",{name},true),true));
 btn(delivery,"Save team handoff ZIP",async()=>save("Handoff.zip",await api("handoff",{},true),true));
 p(delivery,"Includes XML, meeting, and available timing, captions and After Effects files. Keep sources and mix folder in place.","muted")
}
privacy();show("Engine");launch().catch(e=>{$("status").textContent="Engine offline";note(e.message)});
