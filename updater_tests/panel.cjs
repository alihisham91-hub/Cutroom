const vm=require('vm'), assert=require("assert");
class Node {
 constructor(){this.children=[];this.style={};this.events={}}
 setAttribute(){}
 get firstChild(){return this.children[0]}
 removeChild(){this.children.shift()}
 appendChild(x){this.children.push(x)}
 addEventListener(e,f){this.events[e]=f}
 set selectedIndex(i){this.value=this.children[i].value}
}
const ids={},document={createElement:()=>new Node(),getElementById:id=>ids[id]||(ids[id]=new Node())};
let calls=[],imports=[],mock={media:[{id:0,name:"Shot",seconds:2,path:"a.mp4"}],rows:[]};
const context={document,console,assert,setTimeout,clearTimeout,require:n=>n==="uxp"?{storage:{localFileSystem:{getPluginFolder:async()=>({getEntries:async()=>[{name:"port.txt",read:async()=>"47832"},{name:"session.txt",read:async()=>"A".repeat(43)}]})}}}:{Project:{getActiveProject:async()=>({getRootItem:async()=>1,importFiles:async paths=>imports.push(paths)})}},fetch:async(url,d)=>{const route=url.split("/").pop();calls.push([route,d&&d.body&&JSON.parse(d.body)]);return {ok:true,json:async()=>route==="cutroom-identity"?{id:"com.cutroom.studio.windows",version:JSON.parse(require("fs").readFileSync("Premiere/manifest.json","utf8")).version}:route==="state"?mock:{path:"a.xml"}}},calls,imports,mock};
vm.runInNewContext(require("fs").readFileSync("Premiere/panel.js","utf8")+`
(async()=>{
 await connect();assert(connected);
 assert.equal(base,"http://localhost:47832/");
 const original=fetch;
 fetch=async(url,d)=>{if(url.includes("localhost:"))throw Error("Manifest entry not found");return original(url,d)};
 await connect();assert.equal(base,"http://127.0.0.1:47832/");
 fetch=async()=>{throw Error("Permission denied")};
 await assert.rejects(connect(),/denied both/);assert.equal(token,"");
 fetch=async()=>({ok:true,json:async()=>({id:"wrong"})});
 await assert.rejects(connect(),/Unexpected/);assert.equal(token,"");
 fetch=original;await connect();
 assert.equal(value("mode"),"hybrid");
 state.social={topic:"Tutorial",items:[{id:"post1",source:"Instagram",url:"https://www.instagram.com/reel/example/"}],issues:[],patterns:[]};
 showResults();assert(controls.watchRights);assert(controls.postpost1);assert(safeSocial(state.social.items[0].url));
 assert(!safeSocial("https://unrelated.invalid/reel/example"));refShow(2);assert.equal(profilesBox.style.display,"block");
 state.social=null;showResults();
 clientBlank={name:"",lang:"ar",look:{paper:"#111111",dark:"#000000",accent:"#FFFFFF",text:"#FFFFFF",edge:"#FFFFFF",fontBig:"A",fontSmall:"B",edges:"torn",position:"lower",step:true},fixes:"",notes:""};
 clientForm("");controls.cName.value="Demo";assert.equal(clientData().look.paper,"#111111");
 state.explainer={id:"t1",name:"Talk",notes:[],lines:[{keep:true,text:"one two",a:0}],graphics:[]};explainerState();
 await assert.rejects(buildTalk(),/wording/);controls.xWords.checked=true;xBuilt=null;
 {const real=api;api=async(r,d)=>{assert.equal(r,"explain-build");assert.equal(d.lines[0].keep,true);assert.equal(d.reviewed,true);return {xml:"Cut.xml",srt:"Captions.srt",seconds:2,graphics:0,folder:"x"}};
 await buildTalk();api=real}
 assert.equal(imports.length,1);assert(!yes("xWords"));imports.length=0;state.explainer=null;explainerState();assert.equal(talk,null);
 change(()=>rows.push({a:0,b:2,id:0}));await importCut("working");assert.equal(imports.length,1);
 dirty=false;controls.personal.checked=true;controls[runOK].checked=true;controls.assets.value="music";controls.rights.checked=true;controls.first.checked=true;
 await ai("pipeline",runOK);assert(calls.find(([r])=>r==="pipeline")[1].mixOptions.musicFirst);assert(!yes(runOK));
 mock.plan={id:"case",videos:[{title:"A",shots:[0],why:"hook",seconds:2}],pool:[{id:0,a:0,b:2,label:"A"}]};
 await poll();assert(yes("pick0"));assert.equal(crew.length,8);
 mock.production={name:"Test",selected:"V1",versions:{V1:[]}};mock.mix={events:[]};mock.report={notes:[{edit:"test"}]};mock.catalog={items:[{label:"test",kind:"music"}]};
 await poll();await importCut("mix");assert.equal(imports.length,2);const placement=[];
 const seq={name:"Test",getVideoTrackCount:async()=>2,getAudioTrackCount:async()=>4,getVideoTrack:async()=>({getTrackItems:async()=>[]}),getAudioTrack:async()=>({getTrackItems:async()=>[]})};
 pr.Project.getActiveProject=async()=>({getActiveSequence:async()=>seq});
 pr.Constants={TrackItemType:{CLIP:1}};pr.TickTime={createWithSeconds:x=>x};
 pr.SequenceEditor={getEditor:()=>({insertMogrtFromPath:(...args)=>{placement.push(args);return [{}]}})};
 const prior=api;api=async(route,d)=>route==="reference-template"?{path:"trusted.mogrt"}:prior(route,d);
 refs=[{id:"key",name:"trusted.mogrt",kind:"mogrt"}];chosen.add("key");
 mock.production.cues=[{role:"Motion Graphics Designer",items:[{copy:"Test",start:1,end:2,template:"key"}]}];
 motionUI();controls.motionCue.value="0";controls.motionAsset.value="recommended";controls.trustedAsset.checked=true;controls.seqTarget.value="Test";
 const insert=motionBox.children.find(n=>n.textContent==="Place MOGRT at cue");
 await insert.events.click();assert.equal(placement.length,1);assert.equal(placement[0].join(","),"trusted.mogrt,1,1,3");
 controls.trustedAsset.checked=true;seq.getVideoTrack=async()=>({getTrackItems:async()=>[{}]});await insert.events.click();assert.equal(placement.length,1);
 console.log("Panel and mock MOGRT placement passed");
})()`,context)
