const director=(()=>{
 let p={},i=0,j=0,dirty=false,drag,undo=[],pending,inputs={},before=false
 const idea=()=>p.ideas[i],rows=()=>idea().layers,row=()=>rows()[j],video=()=>$('movie8'),time=()=>video()?.currentTime||0
 const notify=s=>{if($('msg8'))$('msg8').textContent=s}
 const uid=()=>Array.from(crypto.getRandomValues(new Uint8Array(8)),n=>n.toString(16).padStart(2,'0')).join('')
 async function api(op,args={}){
  const r=await fetch('/director8',{method:'POST',body:JSON.stringify({key,op,uid:p.uid,rev:p.rev,index:i,...args})})
  const data=await r.json();if(data.error)throw Error(data.error);return data
 }
 function safe(fn){return async(...args)=>{try{return await fn(...args)}catch(e){notify(e.message);console.error(e)}}}
 function pose(r,t){
  const a=r.keys||[];if(!a.length)return [t,r.x,r.y,100,100,0]
  let n=a.findIndex(k=>k[0]>=t)
  if(n<=0)return [...a[n<0?a.length-1:0]]
  const u=a[n-1],v=a[n];let f=(t-u[0])/(v[0]-u[0])
  if(r.ease!=='linear')f=f*f*(3-2*f)
  return u.map((x,b)=>x+(v[b]-x)*f)
 }
 function paint(c,t,inspect=false,check=null){
  c.clearRect(0,0,p.w,p.h)
  if(before&&inspect)return
  rows().forEach((r,n)=>{
   if(t<r.start||t>=r.end)return
   const [,x,y,s,a,rot]=pose(r,t)
   c.save();c.translate(x,y);c.rotate(rot*Math.PI/180);c.scale(s/100,s/100);c.globalAlpha=a/100
   c.fillStyle=r.color;c.strokeStyle=r.stroke;c.lineWidth=r.line||1;c.lineJoin='round'
   let w=r.w,h=r.h
   if(['caption','text'].includes(r.kind)){
    c.font=r.size+'px "'+r.font.replace(/["\\]/g,'')+'", Arial, sans-serif'
    c.textAlign='center';c.textBaseline='middle';c.direction=/[\u0600-\u06ff]/.test(r.text)?'rtl':'ltr'
    let lines=r.text.split('\n');h=r.size*1.2*lines.length;w=0
    lines.forEach((l,b)=>{
     let dy=(b-(lines.length-1)/2)*r.size*1.2
     w=Math.max(w,c.measureText(l).width)
     if(!check){if(r.line)c.strokeText(l,0,dy);c.fillText(l,0,dy)}
    })
    if(check&&a>10){
     const q=Math.abs(Math.cos(rot*Math.PI/180)),z=Math.abs(Math.sin(rot*Math.PI/180))
     const dx=(q*w+z*h+r.line)*s/200,dy=(z*w+q*h+r.line)*s/200
     if(x-dx<0||x+dx>p.w||y-dy<0||y+dy>p.h)check(r,'clipped',t,true)
     else if(x-dx<.08*p.w||x+dx>.92*p.w||y-dy<.08*p.h||y+dy>.84*p.h)check(r,'near interface',t)
     if(r.size<Math.min(p.w,p.h)*.031)check(r,'small type',t)
     if(r.kind==='caption'&&(r.end-r.start<.24||r.text.length/(r.end-r.start)>24))check(r,'fast caption',t)
    }
   }else if(!check){
    c.beginPath()
    if(r.kind==='rect')c.rect(-w/2,-h/2,w,h)
    if(r.kind==='ellipse')c.ellipse(0,0,w/2,h/2,0,0,2*Math.PI)
    if(r.kind==='path'){
     const v=r.points;c.moveTo(...v[0].slice(0,2))
     for(let k=1;k<v.length+Number(r.closed);k++){
      let b=v[k%v.length],a=v[k-1]
      c.bezierCurveTo(a[0]+(a[4]||0),a[1]+(a[5]||0),b[0]+(b[2]||0),b[1]+(b[3]||0),b[0],b[1])
     }
    }
    if(r.fill)c.fill();if(r.line)c.stroke()
   }
   if(inspect&&j===n&&video().paused&&$('guide8').checked){c.strokeStyle='#85efcf';c.lineWidth=2;c.strokeRect(-w/2,-h/2,w,h)}
   c.restore()
  })
  if(inspect&&$('guide8').checked){c.strokeStyle='#ffffff66';c.lineWidth=2;c.strokeRect(.08*p.w,.08*p.h,.84*p.w,.76*p.h)}
 }
 function render(){
  if(!$('ink8')||!p.uid)return
  paint($('ink8').getContext('2d'),time(),true)
  $('seek8').value=time();$('tc8').textContent=time().toFixed(2)+'s'
 }
 function audit(){
  const alerts=new Map(),c=document.createElement('canvas').getContext('2d')
  let fail=false
  const words=s=>s.toLowerCase().replace(/[\u0640\u064b-\u065f]/g,'').match(/[\p{L}\p{N}]+/gu)||[]
  const approved=new Set(words(p.copy+' '+p.brief))
  for(const r of rows())if(['text','caption'].includes(r.kind)&&words(r.text).some(w=>!approved.has(w)))check(r,'verify copy against speech',r.start)
  function check(r,msg,t,bad){if(bad)fail=true;const id=(rows().indexOf(r)+1)+' '+r.name+' • '+msg;if(!alerts.has(id))alerts.set(id,t.toFixed(2)+'s')}
  for(let f=0;f<p.duration*30;f++)paint(c,f/30,false,check)
  $('qa8').textContent=[...alerts].map(([msg,t])=>t+' · '+msg).join('\n')||'Text bounds checked at 30 fps. Verify type, contrast and motion by eye.'
  return !fail
 }
 function history(){
  undo.push(JSON.stringify(rows()));if(undo.length>30)undo.shift()
  dirty=true;delete idea().review
  if($('read8')?.querySelector('.eyebrow'))$('read8').querySelector('.eyebrow').textContent='Draft • edited'
  notify('Unsaved changes');$('qa8').textContent=''
 }
 function controls(){
  const r=row()
  put('ins8','<div class=eyebrow>03 / Layer controls</div><select id=layer8>'+rows().map((l,k)=>'<option value="'+k+'">'+(k+1)+' · '+esc(l.name)+'</option>').join('')+'</select><button id=add8>+ Text</button><button id=undo8>Undo</button><button id=del8>Delete</button><button id=save8>Save</button><div id=fields8></div><div id=qa8></div><div id=out8></div>')
  $('layer8').value=j;$('layer8').onchange=e=>{j=+e.target.value;video().currentTime=rows()[j].start;controls();render()}
  $('add8').onclick=()=>{history();j=rows().push({kind:'text',text:'Title',name:'Title',x:p.w/2,y:p.h/2,w:200,h:100,start:time(),end:p.duration,size:64,font:'ArialMT',color:'#ffffff',stroke:'#000000',line:0,keys:[],ease:'smooth'})-1;controls();render()}
  $('undo8').onclick=()=>{if(undo.length){idea().layers=JSON.parse(undo.pop());dirty=true;delete idea().review;j=0;controls();render()}}
  $('del8').onclick=()=>{if(r){history();rows().splice(j,1);j=0;controls();render()}}
  $('save8').onclick=safe(save)
  if(r){
   let field=(k,type='number')=>'<label>'+esc(k)+'<input data-k="'+k+'" type="'+type+'" step="any" value="'+esc(r[k])+'"></label>'
   let text=['caption','text'].includes(r.kind)
   put('fields8',(text?'<textarea dir=auto data-k="text">'+esc(r.text)+'</textarea>'+field('font','text')+'<label><input type=checkbox id=sub8 '+(r.kind==='caption'?'checked':'')+'> Include as caption</label>':'')+
    '<div class=duo8>'+['start','end','x','y',...(text?['size']:['w','h']),'line'].map(k=>field(k)).join('')+field('color','color')+field('stroke','color')+'</div><select id=ease8><option>smooth</option><option>linear</option></select><button id=key8>Set key here</button><button id=track8>Track point</button><details><summary>Keyframes and paths</summary><p>[sec, x, y, scale %, opacity %, degrees]</p><textarea data-k="keys">'+esc(JSON.stringify(r.keys))+'</textarea>'+(r.kind==='path'?'<textarea data-k="points">'+esc(JSON.stringify(r.points))+'</textarea>':'')+'</details>')
   if(text)$('sub8').onchange=e=>{history();r.kind=e.target.checked?'caption':'text'}
   for(const el of $('fields8').querySelectorAll('[data-k]'))el.onchange=safe(()=>{
    let k=el.dataset.k,v=el.type==='number'?+el.value:el.value
    if(k==='keys'||k==='points'){v=JSON.parse(v);if(!Array.isArray(v)||!v.every(a=>Array.isArray(a)&&(k==='keys'?a.length===6:[2,6].includes(a.length))&&a.every(Number.isFinite))||(k==='points'&&v.length<2))throw Error('Check numeric rows')}
    if(['size','line','w','h'].includes(k)&&v<0)throw Error('Use positive values')
    history();if(k==='x'||k==='y')for(const key of r.keys)key[k==='x'?1:2]+=v-r[k]
    r[k]=v;render()
   })
   $('ease8').value=r.ease;$('ease8').onchange=e=>{history();r.ease=e.target.value;render()}
   $('key8').onclick=()=>{history();let k=pose(r,time());k[0]=time();r.keys=r.keys.filter(a=>Math.abs(a[0]-time())>.015).concat([k]).sort((a,b)=>a[0]-b[0]);controls()}
   $('track8').onclick=safe(async()=>{
    if(r.keys.length&&!confirm('Replace motion with point tracking?'))return
    let a=Math.max(time(),r.start),res=await api('track',{start:a,end:Math.min(a+15,r.end),x:r.x,y:r.y})
    if(row()!==r)return
    history();r.keys=res.keys;r.ease='linear';controls();render();notify(res.lost?'Track lost. Review the final key.':'Tracked '+r.keys.length+' points. Review drift.')
   })
  }
  put('out8','<h3>Finish</h3><button id=audit8>Check bounds</button><button id=proof8>Claude critique</button><button id=ae8>Open in AE</button><button id=export8>Adobe files ↗</button><p>Run Build.jsx in After Effects for native layers and MOGRT export. Import the template above plate.mp4 in Premiere. SRT contains caption layers.</p>')
  $('audit8').onclick=audit;$('proof8').onclick=safe(proof)
  for(let op of ['ae','export'])$(op+'8').onclick=safe(async()=>{
   await save();if(!audit())throw Error('Move clipped text inside the frame before export.')
   if(idea().review?.verdict!=='pass'&&!confirm('This draft has no passing Claude critique. Export editable working files?'))return
   notify((await api(op)).path)
  })
 }
 async function save(){
  if(!dirty)return
  const data=JSON.stringify(rows()),rev=p.rev,scene=p
  let reply=await api('save',{layers:rows()})
  if(scene!==p||rev!==p.rev)return
  p.rev=reply.rev
  if(data!==JSON.stringify(rows()))throw Error('More edits pending. Save again.')
  dirty=false;notify('Saved revision '+p.rev)
 }
 async function submit(fields){
  if(labData.busy||labData.checking)throw Error('Wait for the current job or account check.')
  if(labData.uncertain){if(!confirm('An earlier reply is uncertain. Risk a duplicate request?'))return;fields.confirmRetry=true}
  await labCall('direct8',{...fields,model:$('lsModel').value})
  pending=fields.uid;notify('Sent to Salma');await labPoll()
 }
 async function proof(){
  await save();audit()
  const v=video();v.pause()
  let batch=uid(),c=document.createElement('canvas'),rate=Math.min(12,Math.ceil(240/p.duration)),jobs=Math.ceil(rate*p.duration),rev=p.rev,which=i
  c.width=p.w/2;c.height=p.h/2
  const g=c.getContext('2d');g.scale(.5,.5)
  for(let n=0;n<jobs;n++){
   if(video()!==v||dirty||rev!==p.rev||i!==which)throw Error('Proof cancelled after edit')
   paint(g,n/rate)
   notify('Sampling motion '+(n+1)+' / '+jobs)
   await api('frame',{frame:n,batch,image:c.toDataURL().split(',')[1]})
  }
  await submit({review:true,batch,uid:p.uid,index:i,rev})
 }
 function stage(){
  if(!p.uid)return
  let item=idea(),review=item.review
  put('stage8','<div class=line>'+p.ideas.map((x,k)=>'<button class="'+(k===i?'sel':'')+'" data-choice="'+k+'">'+esc(x.name)+'</button>').join('')+'</div><div class=viewer8><video id=movie8 preload=auto playsinline></video><canvas id=ink8></canvas></div><input id=seek8 type=range min=0 max="'+p.duration+'" step=".001"><div class=line><button id=play8>Play / pause</button><span id=tc8></span><button id=before8>Original</button><label><input type=checkbox id=guide8> Guides</label><button class=mint id=animate8>'+(p.animated?'Revise motion':'Animate this frame')+'</button></div>')
  put('read8','<h3>'+esc(p.source)+' · '+p.w+' × '+p.h+'</h3><div class=eyebrow>'+esc(review?'Claude • '+review.verdict+' · '+review.rate+' fps proof':'Draft • unreviewed')+'</div><p>'+esc(item.reason)+'</p>'+(review?'<p>'+esc(review.notes)+'</p>':'')+'<details><summary>Editorial assessment</summary><p>'+esc(p.analysis)+'</p></details>')
  for(const el of $('stage8').querySelectorAll('[data-choice]'))el.onclick=safe(async()=>{await save();i=+el.dataset.choice;j=0;undo=[];stage()})
  let v=video(),c=$('ink8');before=false;c.width=p.w;c.height=p.h
  v.src='/'+key+'/director8/'+p.uid+'/plate.mp4'
  v.onloadedmetadata=()=>{v.currentTime=Math.min(p.duration-.01,item.at);render()}
  v.onerror=()=>notify('Preview unavailable. Reopen the saved project.')
  v.onseeked=v.onpause=render
  v.onplay=()=>{function tick(){if(video()===v&&!v.paused&&$('lab').open){render();requestAnimationFrame(tick)}else v.pause()}tick()}
  $('play8').onclick=()=>v.paused?v.play():v.pause()
  $('seek8').oninput=e=>{v.pause();v.currentTime=+e.target.value;render()}
  $('before8').onclick=e=>{before=!before;e.target.textContent=before?'Show design':'Original';render()}
  $('guide8').onchange=render
  $('animate8').onclick=safe(async()=>{await save();await submit({uid:uid(),parent:p.uid,index:i,rev:p.rev})})
  c.onpointerdown=e=>{
   if(!row()||before)return
   v.pause();c.setPointerCapture(e.pointerId)
   drag=[e.clientX,e.clientY];history()
  }
  c.onpointermove=e=>{
   if(!drag||!row())return
   let r=row(),z=Math.max(p.w/c.clientWidth,p.h/c.clientHeight),dx=(e.clientX-drag[0])*z,dy=(e.clientY-drag[1])*z
   r.x+=dx;r.y+=dy;for(let k of r.keys){k[1]+=dx;k[2]+=dy}
   drag=[e.clientX,e.clientY];render()
  }
  c.onlostpointercapture=()=>{drag=null;controls()}
  controls();render()
 }
 async function load(id){
  if(dirty&&!confirm('Discard unsaved edits?'))return
  let next=await api('load',{uid:id})
  if(!next.uid||!$('d8'))return
  i=next.uid===p.uid?i:0;p=next;j=0;dirty=false;undo=[];pending=null;stage()
  notify('Revision '+p.rev+' · '+p.uid)
 }
 async function refresh(){
  if(!$('d8'))return
  const list=await api('list')
  if(!$('d8'))return
  put('saved8','<option value="">Saved projects · '+list.length+'</option>'+list.map(id=>'<option>'+esc(id)+'</option>').join(''))
  if(pending&&list.includes(pending)&&!dirty&&!labData.busy)await load(pending)
  else if(!p.uid&&list.length)await load('')
 }
 function draw(){
  put('lsBody',`<div class=col id=d8><div class=eyebrow>01 / Salma director</div><h1>Design for the shot</h1>
  <select id=saved8></select><div id=msg8 role=status></div><div id=read8></div>
  <h3>New study</h3><label>Source video<input id=path8 placeholder="Local video path"></label>
  <div class=duo8><label>In point · seconds<input type=number min=0 id=offset8 value=0></label><label>Duration · seconds<input type=number min=.3 max=120 id=seconds8 value=8></label></div>
  <label>Brief<textarea id=brief8 dir=auto placeholder="Audience, goal, constraints"></textarea></label>
  <label>Approved copy or timed transcript<textarea id=copy8 dir=auto></textarea></label>
  <label>Optional craft reference · first 12s<input id=reference8 placeholder="Local video path"></label>
  <p>Claude receives frames from the clip, speech timed on this computer, notes and any reference. It cannot hear music or tone of voice. The first assessment uses only the source, brief and copy.</p>
  <button class=mint id=start8>Study and design</button><button id=retry8>Resume last request</button><p id=account6></p><button id=login6 onclick="account6('login6')">Sign in</button><button id=status6 onclick="account6('status6')">Check account</button></div>
  <div class=stage8 id=stage8><div style="margin:auto 12%"><div class=eyebrow>02 / Screening</div><h1>Start with the footage</h1><p>Inspect the shot, compare directions in frame, then animate the strongest idea. Leave the canvas clean when the image says enough.</p></div></div>
  <div class=col id=ins8><div class=eyebrow>03 / Finish</div><h3>Review in motion</h3><p>Drag a selected layer, refine type and keyframes, and ask Claude to critique the composite before Adobe handoff.</p></div>`)
  for(let k of ['path','offset','seconds','brief','copy','reference']){
   const el=$(k+'8');el.value=inputs[k]??el.value;el.oninput=()=>inputs[k]=el.value;el.oninput()
  }
  $('saved8').onchange=safe(e=>load(e.target.value))
  $('retry8').onclick=safe(async()=>{const d=await api('last');if(!dirty&&confirm('Resume last saved Director request with its original clip and settings?'))await submit(d)})
  $('start8').onclick=safe(async()=>{if(!inputs.path.trim())throw Error('Choose a local video');if(p.uid)await save();await submit({...inputs,uid:uid()})})
  if(p.uid)stage()
  safe(refresh)();labStatus()
 }
 return {draw,refresh:safe(refresh),pose,paint}
})()
