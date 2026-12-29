const $=id=>document.getElementById(id),key=location.hash.slice(1),esc=x=>String(x??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;'),face=i=>'<img src="'+faces[i]+'">',put=(id,x)=>$(id).innerHTML=x
let s={},chosen=[],tab=0,mode='Auto',stamp='',runId=''
$('portrait').src=faces[5];put('stack',crew.map((_,i)=>face(i)).join(''))
let editPolling=false
async function api(op,d={}){
 if(op==='state'&&editPolling)return
 if(op==='state')editPolling=true
 const controller=new AbortController(),timer=op==='state'?setTimeout(()=>controller.abort(),10000):null
 try{const x=await (await fetch('/'+op,{signal:controller.signal,method:'POST',body:JSON.stringify({...d,key})})).json()
 if(x.error)throw Error(x.error)
 if(op==='state'){s=x;try{render()}catch(e){console.error(e);$('status').textContent='Display error · '+e.message}}else await api('state')
 }catch(e){if(op==='state')$('status').textContent='Reconnecting to Cutroom…';else alert(e.message)}finally{clearTimeout(timer);if(op==='state')editPolling=false}
}
function dialog(html){put('body',html);$('modal').showModal()}
function setup(){dialog('<h3>Guided edit</h3>Footage folder<input id="folder" placeholder="D:\\Footage" value="'+esc(s.folder)+'">Concepts per reel<input id="quantity" type="number" value="6" min="1" max="20">Team brief<textarea id="idea">'+esc(s.brief)+'</textarea>Local processing<select id="engine">'+['Direct','Offline','2b','4b','8b'].map(m=>'<option value="'+m+'" '+(m===s.model?'selected':'')+'>'+(m==='Direct'?'Direct • Qwen3 VL 2B':m==='Offline'?'Offline • measured rough cut':'Ollama • Qwen3 VL '+m)+'</option>').join('')+'</select><p>Direct mode runs the installed Qwen vision model locally. Offline uses fixed rules and ignores creative prompts. Current format • '+mode+'</p><button class=primary onclick="start(false)">Analyze folder</button>'+(s.timeline?'<button onclick="start(true)">Use synced timeline</button>':'')+'<button onclick="bridge()">Connect Premiere</button>')}
function start(t){const d={concepts:+$('quantity').value||6,folder:$('folder').value,brief:$('idea').value,model:$('engine').value,mode,...(t?s.timeline:{})};$('modal').close();api('run',d)}
function bridge(){
 dialog('<h3>Premiere Bridge 4.2.0</h3><p>Premiere → Window → UXP Plugins → Cutroom Bridge 4. If missing, close Premiere and run Setup 4.2.0. Click Choose bridge folder and select this folder once.</p><input readonly onclick="this.select()" value="'+esc(s.linkPath)+'"><button id="openLink">Open folder</button><p id="linkInfo"></p><p>Sync video ranges to read a sequence. Click Enable auto import for the current project, or use Import approved reels.</p><button id="cancelLink">Clear queue</button><button id="exitApp">Quit Studio</button>')
 $('openLink').onclick=()=>api('linkFolder')
 $('cancelLink').onclick=()=>{if(confirm('Clear the pending handoff? Imports in progress may finish.'))api('clear')}
 $('exitApp').onclick=async()=>{if(!s.busy){await fetch('/quit',{method:'POST',body:JSON.stringify({key})});window.close();document.body.textContent='Studio stopped. Close this window.'}}
 linkInfoUpdate()
}
function linkInfoUpdate(){if($('linkInfo'))$('linkInfo').textContent=(s.connected?'Connected • '+(s.destination||'Open a saved project'):'Waiting for Premiere')+' • '+(s.timeline?.sources.length||0)+' video ranges • '+s.queued+' queued'+(s.connected?' • '+s.plugin+(s.automatic?' • Auto':' • Manual'):'')}
function action(op){if(op==='send'&&(!s.connected||!s.destination))return bridge();api(op,{ids:chosen})}
function refresh(){stamp='';render()}
function pick(i){chosen=chosen.includes(i)?chosen.filter(x=>x!==i):[...chosen,i].sort();refresh()}
function detail(i){studio(i)}
function clipDetail(i){let r=s.reels[i];dialog('<h3>'+esc(r.title)+'</h3>'+r.rows.map(x=>'<p>'+esc(s.media[x.id].name)+' • '+x.a.toFixed(2)+' – '+x.b.toFixed(2)+' s</p>').join('')+'<button class=primary onclick="motionPanel('+i+')">Salma • After Effects</button><button onclick="modal.close();api(\'preview\',{index:'+i+'})">Render & play styled preview</button>')}
function render(){
 studioUpdate()
 linkInfoUpdate()
 let {messages:m,reels:r,busy}=s,n=m.length
 $('status').textContent=s.status;$('status').title=s.status
 let sig=JSON.stringify([s.out,n,r.length,busy,s.connected,s.approved,s.queued,s.timeline?.sources.length,s.status.startsWith('Failed'),s.destination])
 if(sig===stamp)return;stamp=sig
 if(runId!==s.out||chosen.some(i=>!r[i])){runId=s.out;chosen=[];mode=s.mode||'Auto'}
 if(!busy&&n===8&&s.out!==window.lastDone){chosen=r.map((_,i)=>i);window.lastDone=s.out}
 $('model').textContent='● '+(s.model||'Direct');$('live').textContent=s.connected?'● Premiere':'● Desktop'
 $('project').textContent=(s.project||'Open project')+' ﹀'
 $('meta').textContent=s.media?s.media.length+' clips   ·   '+Math.round(s.media.reduce((t,x)=>t+x.seconds,0))+'s   ·   '+(s.mode||mode):'Cutroom Studio 4.2'
 put('summary','<b>'+(busy?'Working…':n===8?r.length+' reels recommended':'Start a guided edit')+'</b>'+(s.timeline&&!s.media?esc(s.timeline.project)+' synced. ': '')+esc(s.brief||m[1]||'Choose a shoot folder or sync an active sequence from Premiere.')+'<br><button onclick="setup()" '+(busy?'disabled':'')+'>Project setup ↗</button>')
 put('agents',crew.map(([a,b],i)=>'<div class=row onclick="agent('+i+')"><span>0'+(i+1)+'</span>'+face(i)+'<div>'+a+'<span>'+b+'</span></div><span class="'+(i<=n?'green':'')+'">'+(i<n?'✓':i===n?busy?'Working':'Up next':'Queued')+'</span></div>').join(''))
 $('progress').textContent='Crew sequence • '+n+' of 8 completed'
 put('tabs',['Discussion','Decisions','Review'].map((t,i)=>'<button class="'+(i===tab?'active':'')+'" onclick="tab='+i+';refresh()">'+t+'</button>').join(''))
 let log=m.map((x,i)=>'<div class=row>'+face(i)+'<div>'+crew[i][0]+' <span>'+crew[i][1]+'</span><p>'+esc(x)+'</p></div></div>')
 put('thread',(tab===0?log:tab===1?log.filter((_,i)=>[1,2,4,6].includes(i)):log.slice(5).concat((s.issues||[]).map(esc))).join('')+(n===8?'<div class=decision><b>'+r.length+' reels ready for review</b>Preview styling is separate from the editable XML. Check sound before import.</div>':!n?'<p>Team notes will appear here.</p>':''))
 put('modes',['Auto','One video','Series'].map(t=>'<button class="'+(t===mode?'active':'')+'" onclick="mode=this.textContent;refresh();setup()">'+t+'</button>').join(''))
 put('count',r.length+' suggested reels<div></div><span class=gold>'+chosen.length+' selected</span>')
 put('cards',r.map((x,i)=>'<div class="row card" onclick="detail('+i+')"><img src="/'+key+'/'+x.rows[0].id+'.jpg?v='+s.out.split('-').pop()+'"><div><label>REEL 0'+(i+1)+'</label><h3>'+esc(x.title)+'</h3><span>'+x.seconds+' sec · '+x.rows.length+' clips</span><span>View clips & preview ↗</span></div><input type=checkbox '+(chosen.includes(i)?'checked':'')+' onclick="event.stopPropagation();pick('+i+')"></div>').join(''))
 put('handoff','<label>PREMIERE HANDOFF</label><div class="row card" onclick="bridge()">'+face(5)+'<div>'+chosen.length+' editable sequences<span>'+(s.connected?'Connected':'Connect Premiere ↗')+'</span></div></div>')
 $('approve').textContent=r.length?'Approve Plan, Team Direction & '+chosen.length+' Reels →':'Start Guided Edit →'
 $('approve').disabled=busy;$('approve').onclick=()=>r.length?action('approve'):setup()
 $('stop').hidden=!busy
}
function agent(i){dialog('<h3>'+crew[i][0]+' • '+crew[i][1]+'</h3>'+esc(s.messages[i]||'Queued'))}
$('status').onclick=()=>dialog('<h3>Activity</h3>'+esc(s.status)+'<p>'+esc(s.out)+'</p>'+esc(s.issues?.join(' • ')))
$('notes').onsubmit=e=>{e.preventDefault();setup();$('idea').value+=' '+$('brief').value}
api('state');setInterval(()=>{if(!$('lab')?.open)api('state')},1200)

function motionPanel(i){
 const r=s.reels[i],a=r.ae||{}
 dialog('<h3>Salma / Motion studio</h3><p>'+esc(a.reference)+' • '+esc(a.kind)+' • '+esc(a.rule)+'</p>Live headline<input id="motionTitle" value="'+esc(r.title)+'">Secondary line<input id="motionCaption">Direction<select id="motionKind">'+['Auto','Orbit','Cascade','Signal','Editorial','Kinetic','Prism'].map(x=>'<option>'+x+'</option>').join('')+'</select>Portfolio study<select id="profile"><option value="">Match brief</option>'+s.designers.map(x=>'<option>'+esc(x)+'</option>').join('')+'</select>Placement<select id="motionPos"><option>Bottom</option><option>Top</option><option>Middle</option></select>Accent hex<input id="motionAccent" placeholder="#FFC262">Optional cue list in seconds<textarea id="motionCues" placeholder="0 | 1.5 | Headline | Secondary line"></textarea>Output<select id="motionRes"><option>Source size</option><option>3840 long edge</option></select><p>Builds a new editable composition and source edit. For automatic saving, start with an empty project.</p><button onclick="makeMotion('+i+',false)">Build files</button><button class=primary onclick="makeMotion('+i+',true)">Open in After Effects</button>')
}
function makeMotion(index,launch){
 let v=id=>$(id).value
 const options={title:v('motionTitle'),caption:v('motionCaption'),kind:v('motionKind'),position:v('motionPos'),profile:v('profile'),accent:v('motionAccent'),cues:v('motionCues'),uhd:v('motionRes').startsWith('3840')}
 $('modal').close();api('ae',{index,options,launch})
}

