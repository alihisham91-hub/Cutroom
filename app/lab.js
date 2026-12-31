let labData,labTab='Explainer',labId='1-5',labBefore=false,labTimer
const studies=['Phase shift','In motion','Botanical'].map((name,i)=>({id:(i+1)+'-5',name,duration:5,idea:['Parametric knot • spatial lettering','Sliced typography • radial sculpture','Animated illustration • live action'][i]}))
let statusPending=false,lastContact=Date.now(),startupRetry,misses7=0,needsState7=false
async function labCall(action,fields={}){
 const ctrl=new AbortController(),timer=setTimeout(()=>ctrl.abort(),['state','pulse7'].includes(action)?10000:30000)
 try{
  const body=JSON.stringify({key,action,...fields})
  let response,raw
  try{
   response=await fetch('/salma',{method:'POST',signal:ctrl.signal,body,cache:'no-store'})
   raw=await response.text()
  }catch(cause){throw Object.assign(Error('Local status request interrupted'),{offline7:true,cause})}
  if(response.status===403)throw Error('Session changed. Use the newest Cutroom window.')
  if(response.status>=500)throw Object.assign(Error('Local service unavailable'),{offline7:true})
  const res=JSON.parse(raw)
  if(res.error)throw Error(res.error)
  return res
 }finally{clearTimeout(timer)}
}
function showDisconnect(e){
 needsState7=true
 if(!e.offline7){
  console.error('Cutroom status',e)
  if($('lsMsg'))$('lsMsg').textContent='Status error · '+e.message
  return
 }
 misses7++
 if(!$('lsMsg'))return
 const seconds=Math.floor((Date.now()-lastContact)/1000)
 $('lsMsg').textContent=(misses7===1?'Refreshing status':'Reconnecting to Cutroom')+' · last update '+seconds+'s ago'
 $('clock6').textContent='Showing last known progress · retrying automatically'
 for(const id of ['sixStart','sixResume','queue7','lsStop'])if($(id))$(id).disabled=true
}
async function showSalma(){
 clearTimeout(startupRetry)
 try{labData=await labCall('state')}
 catch(e){
  if(!e.offline7)return alert(e.message)
  if(!$('lab').open)$('lab').showModal()
  put('lab','<div class=tray>Reconnecting to Cutroom…</div>')
  startupRetry=setTimeout(()=>{if($('lab').open)showSalma()},1200)
  return
 }
 lastContact=Date.now();misses7=0;needsState7=false
 if(!$('lab').open)$('lab').showModal()
 clearInterval(labTimer);labTimer=setInterval(labPoll,1000)
 try{labDraw()}catch(e){showDisconnect(e);return}
 if(!labData.busy&&!labData.checking)account6('status6')
}
async function labPoll(){
 if(!$('lab').open){clearInterval(labTimer);return}
 if(statusPending||!labData)return
 statusPending=true
 let prev=labData,next
 try{
  if(needsState7)next=await labCall('state')
  else{
   const tick=await labCall('pulse7')
   next=tick.rev===prev.rev?{...prev,...tick}:await labCall('state')
  }
  lastContact=Date.now();misses7=0;needsState7=false
 }catch(e){statusPending=false;showDisconnect(e);return}
 try{
  labData=next
  if(prev.rev==='starting'&&next.rev!=='starting'){labDraw();if(!next.busy&&!next.checking)account6('status6');return}
  labStatus()
 if(JSON.stringify(prev.models)!==JSON.stringify(labData.models))fillModels($('lsModel').value)
 if(labTab==='Remotion'&&JSON.stringify(prev.r6)!==JSON.stringify(labData.r6))sixBoard()
 if(labTab==='Studio'&&prev.jobs.length!==labData.jobs.length){labId=labData.jobs[0].id;labList();labPlay()}
 if((prev.busy||prev.waiting)&&!labData.busy&&!labData.waiting){if(labTab==='Explainer')explainer.refresh();else if(labTab==='Director')director.refresh();else if(labTab==='Remotion')sixBoard();else if(labTab==='Studio'&&prev.research.length!==labData.research.length)labDraw();else if(labTab==='Studio')labList();else labDraw()}
 }catch(e){
  console.error('Cutroom display',e)
  labData=prev;needsState7=true
  if($('lsMsg'))$('lsMsg').textContent='Display error · '+e.message
 }finally{statusPending=false}
}
async function account6(action){
 try{await labCall(action);await labPoll()}catch(e){$('account6').textContent=e.message}
}
function time6(n){
 n=Math.max(1,Math.round(n))
 return (n>=3600?Math.floor(n/3600)+'h ':'')+(n>=60?Math.floor(n/60)%60+'m ':'')+n%60+'s'
}
function labStatus(){
 if($('account6')){
  $('account6').textContent=labData.account+(labData.activeModel?' · Using '+labData.activeModel:labData.models.length?' · Auto prefers '+labData.models[0]:'')
  for(const id of ['login6','status6'])$(id).disabled=labData.busy||labData.checking
 }
 const q=labData.quota||{}, waiting=labData.waiting
 const date=t=>new Date(t*1000).toLocaleString()
 const windows=[['five','5h'],['week','Week']].filter(([k])=>q[k])
 $('lsBudget').textContent=windows.map(([k,title])=>title+' '+q[k].left+'%').join(' · ')||'Claude allowance shows after the first job'
 $('lsBudget').title=windows.map(([k,title])=>title+' reset '+(q[k].reset?date(q[k].reset):'unknown')).join(' · ')
 if($('limit6')){
  $('limit6').hidden=!waiting&&!labData.previousFailure&&!labData.uncertain
  $('why6').textContent=labData.uncertain?'A Claude reply may have completed. Automatic retries are paused.':waiting?labData.waitReason:''
  $('wait6').textContent=waiting?(labData.polling?'Checking Claude…':labData.nextPoll?'Auto-resume check '+date(labData.nextPoll)+' · '+time6(labData.nextPoll-Date.now()/1000):'Checking Claude when connected'):''
  $('checkQuota6').hidden=$('stopWait6').hidden=!waiting
  $('prior6').textContent=labData.previousFailure?'Last problem · '+labData.previousFailure:''
  for(const id of ['sixStart','sixResume'])if($(id))$(id).disabled=!!(waiting||labData.busy||labData.checking)
 }
 const m=labData.meter, bar=$('bar6')
 bar.hidden=!m||!labData.busy
 $('clock6').textContent=''
 if(m){
  const parts=[m.elapsed?time6(m.elapsed)+' elapsed':'0s elapsed']
  if(labData.busy){
   if(m.stage)parts.unshift(m.stage)
   const value=m.frame??m.percent
   if(value==null)bar.removeAttribute('value')
   else bar.value=value
   if(m.frame!=null)parts.push(m.frame+'% rendered')
   if(m.renderLeft!=null)parts.push('~'+time6(m.renderLeft)+' left in render')
   if(m.remaining!=null)parts.push('~'+time6(m.remaining)+' left in job')
   else if(m.renderLeft==null)parts.push('Estimating time left…')
  }
  $('clock6').textContent=parts.join(' · ')
 }
 if($('worker7')){
  $('worker7').dataset.state=labData.worker?.ready?'online':'offline'
  const w=labData.worker
  $('worker7').textContent=w?(w.ready?(w.age>5?'Worker delayed':'Worker online')+' · '+w.age.toFixed(1)+'s since update':'Restoring worker')+' · '+(labData.queued||0)+' queued':'Starting worker'
  $('queue7').disabled=!w?.ready
  $('queue7').hidden=!labData.busy&&!labData.waiting
  $('clear7').hidden=!labData.queued
 }
 $('lsMsg').textContent=labData.status
 if(labData.uncertain){
  $('lsMsg').textContent=labData.status?.startsWith('Paused')?labData.status:'Claude reply unverified · Confirm before retrying'
  const n=labData.r6?.studios?.length||0
  if(n)$('clock6').textContent=n+' studios saved · '+(labData.r6?.films?.length||0)+' films saved · Resume keeps this session'
 }
 if(waiting)$('lsMsg').textContent=labData.waitReason+' · Auto-resume queued'
 $('lsStop').textContent=waiting?'Cancel auto-resume':'Stop job'
 $('lsStop').disabled=!labData.busy&&!waiting
 if($('lsResume'))$('lsResume').hidden=labData.busy||!labData.checkpoint
}
async function task(action,extra={}){
 try{
 if(labData.uncertain&&['resume','canvas','assess','remix','direct','review','reference'].includes(action)){
  if(!confirm('A previous Claude reply could not be verified. Retry with possible duplicate quota use?'))return
  extra.confirmRetry=true
 }
 if(labData.checkpoint&&!labData.busy&&['canvas','assess','remix'].includes(action)&&!confirm('Replace the paused checkpoint? Completed versions remain available.'))return
 if((['resume','canvas','assess','direct','review','reference'].includes(action)||action==='remix'&&($('lsRef').value||$('lsSamples').value||$('lsQA').checked))&&!confirm('Send frames from the project and selected references, with the brief, to Claude? Creative direction includes recent saved notes. Each review may use two calls. Generated programs can use one extra code repair per project.'))return
 await labCall(action,{sample:$('lsSamples')?.value,seconds:$('lsSeconds')?.value,resolution:$('lsRes')?.value,count:$('lsCount')?.value,reference:$('lsRef')?.value,alpha:$('lsAlpha')?.checked,path:$('lsPath')?.value,brief:$('lsBrief')?.value,duration:$('lsDuration')?.value,blend:$('lsBlend')?.checked,review:$('lsQA')?.checked,model:$('lsModel').value,id:labId,...extra})
 await labPoll()
 if(['settings','note'].includes(action))labDraw()
 }catch(e){alert(e.message)}
}
function fillModels(previous){
 const select=$('lsModel'), ids=labData.models
 select.innerHTML='<option value="auto">Auto · Best Claude</option>'+ids.map(m=>'<option>'+esc(m)+'</option>').join('')
 select.value=ids.includes(previous)?previous:'auto'
 select.title=select.value
 select.onchange=()=>select.title=select.value
}
function labDraw(){
 const model=$('lsModel')?.value, tabs=['Explainer','Director','Remotion','Studio','Evidence','Research','Memory','Controls']
 put('lab','<div class="tray line"><span class=title>SALMA <span style="color:#85dbc4">/ 8.1.2</span></span>'+tabs.map(t=>'<button class="'+(t===labTab?'sel':'')+'" onclick="labTab=this.textContent;labDraw()">'+t+'</button>').join('')+'<span class=fill></span><small id=lsBudget></small><button class=upgrade7 onclick="openUpdates()">Updates</button><button onclick="$(\'lab\').close()">Back to edit ×</button></div><div id=lsBody class=body></div><div class="tray line foot"><select style="width:225px;margin:0" id=lsModel>'+labData.models.map(m=>'<option>'+esc(m)+'</option>').join('')+'</select><div class=fill style="min-width:240px"><div id=lsMsg role=status></div><div id=clock6></div><progress id=bar6 max=100 hidden aria-label="Current job progress"></progress></div><button id=lsStop onclick="task(\'stop\')">Stop job</button><button onclick="task(\'home\')">Studio files ↗</button></div>')
 fillModels(model)
 labStatus()
 if(labTab==='Explainer'){explainer.draw();return}
 if(labTab==='Director'){director.draw();return}
 if(labTab==='Remotion'){sixDraw();return}
 if(labTab==='Studio'){
 put('lsBody',`
 <div class=col>
 <div class=eyebrow>01 &nbsp; / &nbsp; Motion design</div><h1>Direct a film</h1>
 Source video <span class=muted>· optional</span><input id=lsPath placeholder="Blank opens a 16:9 canvas">
 Quality reference<input id=lsRef placeholder="Local reference video path">
 <select id=lsSamples><option value="">Or choose sampled references</option><option value="auto">Match up to four sampled portfolios</option>${labData.research.map((r,i)=>r.samples.length>=6?'<option value="'+i+'">'+esc(r.title||r.url)+'</option>':'').join('')}</select>
 Brief<textarea id=lsBrief rows=3 placeholder="Audience, exact copy, visual idea, what to avoid…"></textarea>
 <div class=strip><div style="flex:1">Seconds<input type=number id=lsSeconds min=.5 max=120 step=.1 value=5></div><div style="flex:2">Long edge<select id=lsRes><option>1280</option><option>1920</option><option>960</option></select></div></div>
 <select id=lsCount><option value=1>One original program</option><option value=3>Three independent programs</option></select>
 <div><input type=checkbox id=lsAlpha> Export ProRes 4444 overlay</div>
 <div><input type=checkbox id=lsQA> Review even without reference</div>
 <p>Adding a reference requests a review and up to one revision. Each generation or review uses your local budget.</p>
 <button id=lsResume onclick="task('resume')">Resume saved job</button> <button class=mint onclick="task('canvas')">Create with Claude ↗</button>
 <div class=divider></div>
 <details><summary>Source analysis and layer workflow</summary>
 <p>Use a local video above. The older layer workflow renders vertical studies and supports Blender sequencer export.</p>
 <div class=line><button onclick="task('quick')">Quick scan</button><button onclick="task('analyze')">Full analysis</button></div>
 <select id=lsDuration><option value=5>5 seconds</option><option value=12>12 seconds</option><option value=both>Both</option></select>
 <input type=checkbox checked id=lsBlend> Blender timeline if installed
 <button onclick="task('direct')">Generate layer scores</button>
 <button onclick="loadScore()">Load layer score</button><textarea id=lsScore rows=8></textarea><button onclick="task('custom',{score:$('lsScore').value})">Render layers</button></details>
 </div>
 <div class="col stage"><div class=eyebrow id=lsName></div>
 <video playsinline loop muted id=lsFilm onclick="toggleFilm()"></video>
 <div class="line scrub"><button id=lsRun onclick="toggleFilm()">Play</button><input type=range min=0 max=1000 value=0 id=lsSeek oninput="$('lsFilm').currentTime=$('lsFilm').duration*this.value/1000"><span id=lsTime></span></div>
 <div class=line><button id=lsB onclick="swapLab(true)">Before</button><button id=lsA onclick="swapLab(false)">After</button><button onclick="task('assess')">Review ↗</button></div>
 <div class=line><button class=mint onclick="editProgram()">Edit design</button><button onclick="task('folder')">Files</button><button onclick="task('ae')">AE</button><button onclick="labSend()">Premiere</button></div>
 </div><div class=col id=lsList></div>`)
 for(const id of ['lsPath','lsRef','lsBrief','lsSeconds','lsRes','lsCount']){const el=$(id);el.value=sessionStorage[id]||el.value;el.oninput=()=>sessionStorage[id]=el.value}
 if(sessionStorage.lsSamples==='auto')$('lsSamples').value='auto'
 $('lsSamples').onchange=()=>sessionStorage.lsSamples=$('lsSamples').value
 const film=$('lsFilm');film.ontimeupdate=()=>{if(!$('lsSeek'))return;$('lsSeek').value=1000*film.currentTime/(film.duration||1);$('lsTime').textContent=film.currentTime.toFixed(2)+'s'}
 film.onplay=()=>{if($('lsRun'))$('lsRun').textContent='Pause'};film.onpause=()=>{if($('lsRun'))$('lsRun').textContent='Play'}
 labList();labPlay();return}
 let body='',info=labData.log.join('\n')
 if(labTab==='Evidence'){
 body='<div class=eyebrow>Local measurements</div><h1>Visual evidence</h1><p>Start a scan in Studio. Full JSON reports and the Story Graph are saved in Studio files.</p><button onclick="task(\'analyze\',{path:sessionStorage.lsPath||\'\',refresh:true})">Refresh full scan</button><pre>'+esc(JSON.stringify(labData.analysis||'No scans yet',null,2))+'</pre><h3>Latest creative review</h3><pre>'+esc(JSON.stringify(labData.review||'No Claude review yet',null,2))+'</pre>'
 info=JSON.stringify(labData.tools,null,2)}
 if(labTab==='Research'){
 body='<div class=eyebrow>Private Edge profile</div><h1>Artist research</h1><button class=mint onclick="task(\'portfolio\')">Scan four studios + three projects</button> <button onclick="task(\'catalog\')">Scan full directory</button><p>Local only. Where playback permits, the scanner captures up to 24 frames. Choose samples in Studio to compare visual design. A full film is stronger evidence for timing.</p><div class=line>'+Object.keys(labData.directory).map((n,i)=>'<button onclick="$(\'lsUrl\').value=Object.values(labData.directory)['+i+']">'+esc(n)+'</button>').join('')+'</div><div class=divider></div>Public HTTPS page<input id=lsUrl value="https://buck.co/"><div class=line><button class=mint onclick="task(\'browse\',{url:$(\'lsUrl\').value,visible:true})">Watch browser · 90s</button><button onclick="task(\'browse\',{url:$(\'lsUrl\').value})">Scan in background</button></div><p>Collects links and up to 24 samples from the first visible HTML video where playback works. No automatic cloud calls.</p>'+labData.research.map((r,i)=>'<div class=tile><b>'+esc(r.title)+'</b>'+esc(r.date)+' · '+r.samples.length+' samples · '+esc(r.url)+'<p>'+esc(r.warning||'')+'</p>'+(r.samples.length>1?'<button onclick="task(\'reference\',{index:'+i+'})">Study with Claude</button>':'')+'<details><summary>'+r.links.length+' discovered links</summary>'+r.links.map((a,j)=>'<button onclick="$(\'lsUrl\').value=labData.research['+i+'].links['+j+'][1]">'+esc(a[0])+'</button>').join(' ')+'</details></div>').join('')}
 if(labTab==='Memory')body='<div class=eyebrow>Creative memory</div><h1>Lessons and feedback</h1><p>The most recent eight notes guide Claude, up to 3,000 characters.</p><textarea id=lsNote rows=5 placeholder="Which choices worked? What should Salma avoid?"></textarea><button onclick="if($(\'lsNote\').value.trim())task(\'note\',{note:$(\'lsNote\').value})">Save lesson</button>'+labData.notes.map(n=>'<div class=tile>'+esc(n)+'</div>').join('')
 if(labTab==='Controls')body='<div class=eyebrow>Claude & automation</div><h1>Claude plan allowance</h1><p>Cutroom uses your Claude plan, never an API key. The five-hour and weekly allowance is read from each reply. When it runs out, the job waits and resumes after the reset.</p><h3>Research watchlist</h3>One public URL per line, up to 20<textarea id=lsWatch rows=7>'+esc(labData.watch.join('\n'))+'</textarea><div><input type=checkbox id=lsAuto '+(labData.auto?'checked':'')+'> Daily background scan while Cutroom runs</div><p>Enabling this keeps the process running when the window closes. Quit from the Premiere dialog. Weekly.md contains a rolling seven-day log.</p><button class=mint onclick="task(\'settings\',{watch:$(\'lsWatch\').value,auto:$(\'lsAuto\').checked})">Save settings</button>'
 put('lsBody','<div class=area>'+body+'</div><div class=col><div class=eyebrow>'+(labTab==='Evidence'?'Tool availability':'Activity')+'</div><pre>'+esc(info)+'</pre></div>')
}
function labList(){
 const item=j=>'<button class="tile '+(labId===j.id?'sel':'')+'" onclick="labId=\''+j.id+'\';labList();labPlay()"><span class=eyebrow>'+j.duration+' SEC &nbsp; / &nbsp; '+(j.qa?(j.qa.code?(j.qa.alpha?'CODE + ALPHA':'CODE'):j.qa.blend?'BLENDER + JSX':'JSX'):'LOCAL STUDY')+'</span><b>'+esc(j.name)+'</b>'+esc(j.idea)+'<br>'+esc(j.verdict||j.qa?.issues?.join(' · ')||'')+esc(j.review?' · '+j.review.critique:'')+'</button>'
 put('lsList','<div class=eyebrow>02 &nbsp; / &nbsp; Versions</div><h1>Review room</h1>'+(labData.draft?'<button onclick="editProgram(true)">Last program</button>':'')+labData.jobs.map(item).join('')+'<h3>Editable programs</h3><p>Select a design, then Edit design to adapt its copy, colors or drawing code.</p>'+studies.map(item).join(''))
}
function labPlay(t=null,play=false){
 const v=$('lsFilm');$('lsName').textContent=[...studies,...labData.jobs].find(j=>j.id===labId).name
 v.onloadedmetadata=()=>{v.currentTime=t??(v.duration*0.31);if(play)v.play().catch(()=>{})}
 v.src='/'+key+'/lab/'+labId+'/'+(labBefore?'plate':'film')+'.mp4'
 $('lsA').className=labBefore?'':'sel';$('lsB').className=labBefore?'sel':''
}
function swapLab(before){const v=$('lsFilm');labBefore=before;labPlay(v.currentTime,!v.paused)}
async function loadScore(){$('lsScore').value=JSON.stringify(await labCall('score',{id:labId}),null,2)}
async function labSend(){await api('state');if(!s.connected||!s.destination)return alert('Connect the Premiere bridge and open a saved project.');if(confirm('Import as a new sequence in '+s.destination+'?'))task('send',{target:s.destination})}
function toggleFilm(){let f=$('lsFilm');if(f.paused)f.play();else f.pause()}
async function editProgram(resume=false){
 const c=resume?labData.draft:await labCall('score',{id:labId})
 if(!c?.code)return alert('This version uses the layer workflow. Load its score under Source analysis.')
 const panel=$('lsList')
 panel.innerHTML=`<div class=eyebrow>Local editor</div><h1>Adapt design</h1><div id=lsParams></div><details><summary>Drawing program</summary><textarea spellcheck=false rows=17 id=lsCode></textarea></details><p>Uses the project source and output settings on the left. Clear the reference and review checkbox for offline rendering.</p><div class=line><button class=mint id=lsApply>Render new version</button><button onclick="labList()">Cancel</button></div>`
 if(labId==='3-5'&&!$('lsPath').value&&!resume){
 const demo=document.createElement('button');demo.textContent='Use included footage';demo.onclick=()=>{$('lsPath').value='@detail';sessionStorage.lsPath='@detail'};panel.prepend(demo)
 }
 $('lsCode').value=c.code
 const params=c.params||{}
 for(const key of Object.keys(params)){
  const a=document.createElement('label'),i=document.createElement('input');a.textContent=key
  if(typeof params[key]==='string'&&/^#[0-9a-f]{6}$/i.test(params[key]))i.type='color'
  i.value=typeof params[key]==='string'?params[key]:JSON.stringify(params[key])
  i.onchange=()=>{try{params[key]=typeof params[key]==='string'?i.value:JSON.parse(i.value)}catch{alert('Enter valid JSON')}}
  a.append(i);$('lsParams').append(a)
 }
 $('lsApply').onclick=()=>task('remix',{score:JSON.stringify({...c,code:$('lsCode').value,params})})
}
showSalma()
function sixDraw(){
 put('lsBody',`<div class="col sixForm">
 <div class=eyebrow>01 / Claude + Remotion</div><h1>Independent studio</h1>
 <div class="line workerStrip"><small id=worker7></small><button hidden id=clear7 onclick="if(confirm('Remove waiting films from the queue?'))task('clear7')">Clear queue</button></div>
 <div class=auth6><div id=account6 role=status></div><div class=line><button id=login6 onclick="account6('login6')">Sign in to Claude ↗</button><button id=status6 onclick="account6('status6')">Check account</button></div></div>
 <div class=auth6 id=limit6 hidden><strong id=why6></strong><div id=wait6></div><p id=prior6 style="overflow-wrap:anywhere"></p><div class=line><button id=checkQuota6 onclick="task('recheckQuota')">Check now</button><button id=stopWait6 onclick="task('stop')">Cancel auto-resume</button></div></div>
 <label>Creative brief</label><textarea id=sixBrief rows=4 placeholder="Leave blank for Salma to choose every creative decision."></textarea>
 <label>Source footage · optional</label><input id=sixPath placeholder="Local file or blank canvas">
 <div class=strip><div style="flex:2">Composition<select id=sixShape><option value=auto>Match footage · Auto</option><option value=wide>1280 × 720</option><option value=tall>720 × 1280</option><option value=square>1080 × 1080</option><option value=full>1920 × 1080</option><option value=reel>1080 × 1920</option></select></div><div style="flex:1">Seconds<input type=number id=sixSeconds min=2 max=30 value=8></div></div>
 <label id=refChoice><input type=checkbox id=sixRefs> Include studio references with footage</label>
 <input type=checkbox id=sixAlpha> ProRes 4444 overlay
 <p>Auto follows your footage at a 1920 px long edge. Without footage, Auto uses 1280 × 720 with studio research. Proxies are silent. Supply exact wording in the brief. Uses 3–6 Claude requests.</p>
 <div class=line><button class=mint id=sixStart onclick="sixRun(false)">Create three films</button><button hidden id=queue7 onclick="sixRun(false,true)">Queue next project</button><button id=sixResume onclick="sixRun(true)">Resume</button></div>
 <div class=divider></div><button onclick="task('check6')">Check connections</button><div class=muted id=sixTools></div>
 </div><div class="area review6"><div class=eyebrow>02 / Review room</div><h1>Project screenings</h1><div id=sixBoard></div><div id=sixEdit></div></div>`)
 for(const id of ['sixBrief','sixPath','sixShape','sixSeconds']){const x=$(id);const storageKey=id==='sixShape'?'shape722':id;x.value=sessionStorage[storageKey]||x.value;x.oninput=()=>sessionStorage[storageKey]=x.value}
 const refs=$('sixRefs')
 refs.checked=sessionStorage.refs722==='yes'
 refs.onchange=()=>sessionStorage.refs722=refs.checked?'yes':'no'
 sixBoard();labStatus()
}
function sixBoard(){
 if(!$('sixBoard'))return
 const d=labData.r6,a=d.films||[]
 $('sixResume').hidden=!labData.latest6||d.done
 $('sixTools').textContent=['ffmpeg','ffprobe','claude'].map(x=>x+' '+(labData.tools[x]?'found':'missing')).join(' · ')
 const action=(label,op,f)=>'<button onclick="task(\''+op+'\',{version:\''+f.dir+'\'})">'+label+'</button>'
 put('sixBoard',`<div class="line"><small>${d.canvas?.[0]?d.canvas.join(' × ')+' · ':''}${d.solo?'Source only':(d.studios||[]).length+' studios sampled'}</small><span class=fill></span>${labData.latest6?'<button onclick="task(\'session6\')">Session files ↗</button>':''}${d.review?'<button onclick="task(\'review6\')">Review report ↗</button>':''}</div><p>${esc((d.studios||[]).join(' · '))}</p>`+
 (a.length?a.map(f=>`<div class=screen6><div class=frame722 style="width:min(100%,${d.canvas?.[1]?55*d.canvas[0]/d.canvas[1]:97.78}vh);aspect-ratio:${d.canvas?.[0]?d.canvas.join('/'):'16/9'}"><video controls muted playsinline loop src="/${key}/render6/${f.dir}/film.mp4"></video></div>
 <div class=line>${d.hasSource?'<button onclick="compare722(this)">View original</button>':''}<button aria-pressed="false" onclick="guides722(this)">Show guides</button></div>
 <div class=eyebrow>${esc(f.dir)} &nbsp; / &nbsp; ${esc(f.status)}</div><h3>${esc(f.name)}</h3>
 <p>${esc(f.idea)} ${esc(f.reason)}</p><div class=line><button class=mint onclick="sixEditor('${f.dir}')">Edit components</button>${action('Remotion Studio','studio6',f)}${action('Files','files6',f)}${action('After Effects','ae6',f)}<button onclick="sixPremiere('${f.dir}')">Premiere</button></div></div>`).join(''):d.solo?'<div class=waiting6>Using your source and creative brief. No studio clips.</div>':`<div class=waiting6><div class=eyebrow>Studio research</div><h1>27 projects / 9 studios</h1><p>BUCK · ManvsMachine · Giant Ant · Ordinary Folk · Studio Dumbar · DIA · Found · Builders Club · Tendril</p><div class=divider></div><p>At least four studios must provide usable footage. Your films will appear here after rendering. Existing demos remain in Studio.</p></div>`))
}
async function sixRun(resume6,enqueue=false){
 const id=$('lsModel').value
 const label=id==='auto'?'Auto (best Claude)':id
 if(labData.checking)return alert('Wait for the account check to finish.')
 if(id!=='auto'&&!labData.models.includes(id))return alert('Choose a Claude model in the bottom bar.')
 if(labData.busy&&!enqueue)return alert('A job is already running.')
 if(!enqueue&&!resume6&&labData.latest6&&!labData.r6.done&&!confirm('Starting a new project changes the Resume target. The previous files stay on disk. Continue?'))return
 if(labData.uncertain&&!enqueue&&!confirm('Claude may already have processed a request. The response could not be verified. Allow a new request that may use quota again?'))return
 if(!confirm((enqueue?'Queue with '+label+' and run automatically after the current project?':resume6?'Resume with '+label+'? Saved model was '+labData.r6.model+'. Completed work will be kept.':'Create a new session with '+label+'? Older projects remain on disk.')+' Frames from the footage, any research samples and renders go to Claude. If your plan limit is reached, the job resumes after the reset. The results ZIP includes your footage proxy if supplied.'))return
 $('sixEdit').innerHTML=''
 await task(enqueue?'enqueue7':'run6',{resume6,research:$('sixRefs').checked,confirmRetry:!enqueue&&!!labData.uncertain,brief:$('sixBrief').value,path:$('sixPath').value,shape:$('sixShape').value,seconds:+$('sixSeconds').value,alpha:$('sixAlpha').checked})
}
async function sixEditor(version){
 const d=await labCall('code6',{version})
 put('sixEdit','<div class=divider></div><h3>Parameters</h3><textarea id=sixParams rows=5></textarea><select id=sixFiles>'+d.components.map((v,i)=>'<option value="'+i+'">'+esc(v.name)+'.jsx</option>').join('')+'</select><textarea rows=16 id=sixJs></textarea><button class=mint id=sixSave>Render local edit</button> <button onclick="$(\'sixEdit\').innerHTML=\'\'">Close</button>')
 $('sixParams').value=JSON.stringify(d.params||{},null,2)
 const el=$('sixJs'),choose=$('sixFiles');choose.onchange=()=>el.value=d.components[+choose.value].jsx;choose.onchange()
 el.oninput=()=>d.components[+choose.value].jsx=el.value
 $('sixSave').onclick=()=>{try{task('edit6',{version,changes:{params:JSON.parse($('sixParams').value),components:d.components}})}catch(e){alert(e.message)}}
 $('sixEdit').scrollIntoView()
}
async function sixPremiere(version){await api('state');if(!s.connected||!s.destination)return alert('Connect Premiere first.');if(confirm('Import the rendered film into '+s.destination+'?'))task('send',{version,target:s.destination})}

if(typeof window!=='undefined'){
 const refresh7=()=>{if($('lab')?.open&&labData&&!document.hidden){needsState7=true;labPoll()}}
 window.addEventListener('online',refresh7)
 window.addEventListener('pageshow',refresh7)
 document.addEventListener('visibilitychange',refresh7)
}

function guides722(button){
 const active=button.closest('.screen6').querySelector('.frame722').classList.toggle('guides722')
 button.setAttribute('aria-pressed',String(active))
 button.textContent=active?'Hide guides':'Show guides'
}
function compare722(button){
 const video=button.closest('.screen6').querySelector('video')
 const t=video.currentTime,playing=!video.paused,original=video.src.endsWith('/film.mp4')
 const before=video.src
 button.disabled=true
 video.pause()
 video.onerror=()=>{
  video.onerror=video.onloadedmetadata=null
  video.src=before
  button.disabled=false
  button.textContent='Preview unavailable · retry'
 }
 video.onloadedmetadata=()=>{
  video.onerror=video.onloadedmetadata=null
  video.currentTime=Math.min(t,video.duration)
  video.muted=true
  button.textContent=original?'View design':'View original'
  button.disabled=false
  if(playing)video.play().catch(()=>{})
 }
 video.src=before.replace(/(film|plate)\.mp4$/,original?'plate.mp4':'film.mp4')
}
