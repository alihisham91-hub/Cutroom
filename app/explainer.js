const explainer=(()=>{
 let book,p,pending='',inputs={paths:'',target:'',brief:'',cuts:true,tighten:false},picked='',dirty=false
 const ICONS=['scales','watch','gavel','book','list','hands','shield','person','court','bag']
 const NAMES={line:'Big line',head:'Headline',slip:'Slip',card:'Card',stamp:'Stamp'}
 const LAYOUTS={Title:['line'],'Two-line title':['line','line'],Point:['head','slip'],Pair:['head','card','card']}
 const clock=t=>Math.floor(t/60)+':'+(t%60).toFixed(1).padStart(4,'0')
 const say=s=>{if($('msg81'))$('msg81').textContent=s}
 const hex=()=>Array.from(crypto.getRandomValues(new Uint8Array(6)),n=>n.toString(16).padStart(2,'0')).join('')
 const copy=x=>JSON.parse(JSON.stringify(x))
 async function call(op,args={}){
  const r=await fetch('/explainer',{method:'POST',body:JSON.stringify({key,op,...args})}),data=await r.json()
  if(data.error)throw Error(data.error);return data
 }
 const safe=fn=>async(...a)=>{try{return await fn(...a)}catch(e){say(e.message);console.error(e)}}
 const node=(parent,tag,text,cls)=>{const x=document.createElement(tag);if(text!=null)x.textContent=text;if(cls)x.className=cls;parent.append(x);return x}
 const button=(parent,text,fn,cls)=>{const x=node(parent,'button',text,cls);x.onclick=safe(fn);return x}
 function field(parent,label,obj,k,opt={}){
  const l=node(parent,'label',label),x=node(l,opt.rows?'textarea':'input');if(opt.rows)x.rows=opt.rows;if(opt.type)x.type=opt.type
  x.dir='auto';x.placeholder=opt.hint||'';x.value=obj[k]??''
  x.oninput=()=>{obj[k]=x.value;opt.edit?.()};return x
 }
 function tick(parent,label,obj,k,edit){const l=node(parent,'label',null,'tick81'),x=node(l,'input');x.type='checkbox';x.checked=!!obj[k];l.append(' '+label);x.onchange=()=>{obj[k]=x.checked;edit?.()};return x}
 function pick(parent,label,obj,k,rows,edit){const l=node(parent,'label',label),x=node(l,'select');for(const [v,t] of rows){const o=node(x,'option',t);o.value=v}x.value=obj[k];x.onchange=()=>{obj[k]=x.value;edit?.()};return x}
 const edited=()=>{dirty=true;say('Unsaved changes. Rebuild to update the files.')}

 function form(){
  const box=$('new81');box.textContent=''
  field(box,'Clips · one path per line, up to 12',inputs,'paths',{rows:3,hint:'D:\\Shoot\\C0132.MP4'})
  const row=node(box,'div',null,'line');const sel=node(row,'select')
  for(const c of book.clients){const o=node(sel,'option',c.name);o.value=c.name}
  if(!book.clients.length)node(sel,'option','No clients yet').value=''
  if(!book.clients.some(c=>c.name===picked))picked=book.clients[0]?.name||'';sel.value=picked;sel.onchange=()=>picked=sel.value
  button(row,'Edit client',()=>profile(book.clients.find(c=>c.name===picked)));button(row,'New client',()=>profile())
  node(box,'div').id='client81'
  field(box,'Brief for this video · optional',inputs,'brief',{rows:2,hint:'Audience, what matters most, what to leave out'})
  field(box,'Target length in seconds · optional',inputs,'target',{type:'number'})
  tick(box,'Let Claude cut false starts, repeats and filler',inputs,'cuts')
  tick(box,'Tighten pauses longer than a second',inputs,'tighten')
  button(box,'Edit with Claude',start,'mint');button(box,'Resume last job',async()=>{const d=JSON.parse(localStorage.last81||'null');if(!d)throw Error('No earlier job on this computer.');await send(d)})
  node(box,'p','Speech is timed on this computer. Claude gets still frames and the transcript through your Claude plan. The video file and its sound stay here.')
 }
 async function start(){
  if(!inputs.paths.trim())throw Error('Add at least one clip.')
  const c=book.clients.find(c=>c.name===picked);if(!c)throw Error('Create a client first.')
  await send({batch:hex(),...inputs,client:c})
 }
 async function send(d){
  if(labData.busy||labData.checking)throw Error('Wait for the current job.')
  if(labData.uncertain){if(!confirm('The last reply from Claude could not be verified. Send a new request?'))return;d={...d,confirmRetry:true}}
  await labCall('edit81',{...d,model:$('lsModel').value})
  delete d.confirmRetry;localStorage.last81=JSON.stringify(d);pending=d.batch
  say('Started. Your edits open here when they are ready.');await labPoll()
 }
 function profile(c){
  const box=$('client81');box.textContent='';box.className='card81'
  const d=copy(c||book.default);d.look={...book.default.look,...d.look}
  field(box,'Client name',d,'name')
  pick(box,'Spoken language',d,'lang',[['ar','Arabic'],['en','English'],['auto','Detect']])
  const colors=node(box,'div',null,'colors81')
  for(const [k,t] of [['paper','Paper'],['dark','Dark paper'],['accent','Accent'],['text','Text'],['edge','Torn edge']])field(colors,t,d.look,k,{type:'color'})
  field(box,'Headline font · PostScript name',d.look,'fontBig');field(box,'Small text font · PostScript name',d.look,'fontSmall')
  pick(box,'Paper edges',d.look,'edges',[['torn','Torn'],['clean','Clean']]);pick(box,'Position',d.look,'position',[['lower','Lower third'],['middle','Middle'],['upper','Upper']])
  tick(box,'Paper stop-motion look (off = smooth motion)',d.look,'stepped')
  field(box,'Corrections · heard = correct',d,'fixes',{rows:4});field(box,'What Claude should know about this client',d,'notes',{rows:3})
  const row=node(box,'div',null,'line')
  button(row,'Save client',async()=>{book=await call('clients',{do:'save',client:d});picked=book.saved;form();say('Saved '+picked)},'mint')
  button(row,'Import file',async()=>{const path=prompt('Path of the client .json file');if(!path)return;book=await call('clients',{do:'import',path});picked=book.saved;form();say('Imported '+picked)})
  if(c)button(row,'Delete',async()=>{if(!confirm('Delete '+c.name+'?'))return;book=await call('clients',{do:'delete',name:c.name});form()})
  button(row,'Close',()=>form())
 }

 function review(){
  const mid=$('mid81'),side=$('side81');mid.textContent=side.textContent='';if(!p)return
  node(mid,'div','02 / '+p.client.name,'eyebrow');node(mid,'h1',p.name)
  node(mid,'p',clock(p.result.seconds)+' from '+clock(p.media.seconds)+' · '+p.result.clips+(p.result.clips===1?' continuous piece · ':' pieces · ')+p.graphics.length+' graphics')
  if(p.summary){const s=node(mid,'p',p.summary);s.dir='auto'}
  if(p.notes?.length){const w=node(mid,'div',null,'warn81');node(w,'b','Check these');for(const n of p.notes){const x=node(w,'div',n);x.dir='auto'}}
  if(p.dropped?.length){const w=node(mid,'details');node(w,'summary',p.dropped.length+' suggestion(s) left out');for(const n of p.dropped)node(w,'div',n).dir='auto'}
  const bar=node(mid,'div',null,'line')
  button(bar,'Send cut to Premiere',async()=>{await clean();await api('state');if(!s.connected||!s.destination)throw Error('Connect the Premiere bridge first, or import Cut.xml from the folder.');if(confirm('Import the cut into '+s.destination+'?')){await call('premiere',{uid:p.uid,target:s.destination});say('Sent. Finish the import in Premiere.')}},'mint')
  button(bar,'Graphics in After Effects',async()=>{await clean();await call('ae',{uid:p.uid});say('Opening After Effects.')},'mint')
  button(bar,'Open folder',async()=>{await clean();await call('folder',{uid:p.uid})})
  node(mid,'h3','Transcript');node(mid,'p','Untick a line to cut it. Fix any wrong word and its timing stays.')
  p.lines.forEach((x,i)=>{const r=node(mid,'div',null,'row81'+(x.keep?'':' cut81'));const k=node(r,'input');k.type='checkbox';k.checked=x.keep;k.setAttribute('aria-label','Keep line '+(i+1));k.onchange=()=>{x.keep=k.checked;r.classList.toggle('cut81',!x.keep);edited()}
   node(r,'small',(i+1)+' · '+clock(x.a));const t=node(r,'input');t.dir='auto';t.value=x.text;t.oninput=()=>{x.text=t.value;edited()}})
  node(side,'div','03 / Graphics','eyebrow');const list=node(side,'div');graphics(list)
  const add=node(side,'div',null,'line');for(const [n,kinds] of Object.entries(LAYOUTS))button(add,'+ '+n,()=>{p.graphics.push({until:0,items:kinds.map(type=>({type,text:'',small:'',icon:'list',say:'',line:0}))});edited();graphics(list)})
  node(side,'div',null,'divider');field(side,'Sequence name',p,'name',{edit:edited});tick(side,'Tighten pauses longer than a second',p,'tighten',edited);tick(side,'Trim the footage before and after the speech',p,'trim',edited)
  button(side,'Rebuild files',async()=>{await build();say('Files updated.')},'mint')
 }
 function graphics(list){
  list.textContent='';if(!p.graphics.length)node(list,'p','No graphics yet.')
  const starts=p.result.starts||[]
  p.graphics.forEach((g,i)=>{
   const c=node(list,'div',null,'card81');node(c,'b','Graphic '+(i+1)+(!dirty&&starts[i]?' · '+clock(starts[i][0]):''))
   const number=(label,o,k)=>{const view={v:o[k]+1};field(c,label,view,'v',{type:'number',edit:()=>{o[k]=Math.round(+view.v)-1;edited()}})}
   for(const e of g.items){
    field(c,NAMES[e.type],e,'text',{edit:edited}).className='big81'
    if(['slip','card'].includes(e.type)){field(c,'Second line · optional',e,'small',{edit:edited});pick(c,'Icon',e,'icon',ICONS.map(x=>[x,x]),edited)}
    field(c,'Lands on these spoken words',e,'say',{edit:edited});number('Transcript line',e,'line')
   }
   number('Stays until the end of line',g,'until')
   const row=node(c,'div',null,'line'),has=g.items.some(e=>e.type==='stamp')
   button(row,has?'Remove stamp':'Add stamp',()=>{if(has)g.items=g.items.filter(e=>e.type!=='stamp');else g.items.push({type:'stamp',text:'',small:'',icon:'',say:'',line:g.items[0].line});edited();graphics(list)})
   button(row,'Remove',()=>{p.graphics.splice(i,1);edited();graphics(list)})
  })
 }
 async function build(){
  p=await call('build',{uid:p.uid,rev:p.rev,name:p.name,tighten:p.tighten,trim:p.trim,client:book.clients.find(c=>c.name===p.client.name),lines:p.lines.map(x=>({keep:x.keep,text:x.text})),graphics:p.graphics});dirty=false;review()
 }
 async function clean(){if(dirty)await build()}
 async function load(uid){if(dirty&&!confirm('Discard unsaved changes?'))return;p=await call('load',{uid});dirty=false;pending='';review()}
 async function refresh(){
  if(!$('saved81'))return
  const list=await call('list'),sel=$('saved81');if(!sel)return
  sel.textContent='';node(sel,'option','Finished videos · '+list.length).value='';for(const x of list){const o=node(sel,'option',x.name+' · '+clock(x.seconds));o.value=x.uid}
  if(p)sel.value=p.uid
  const ready=pending&&list.filter(x=>x.uid.startsWith(pending)).sort((a,b)=>a.uid<b.uid?-1:1)
  if(ready?.length&&!labData.busy&&!dirty){await load(ready[0].uid);if($('saved81'))$('saved81').value=p.uid;say(ready.length>1?ready.length+' videos are ready.':'Your edit is ready.')}
 }
 async function draw(){
  put('lsBody','<div class=col id=d81><div class=eyebrow>01 / Explainer</div><h1>Claude edits the take</h1><select id=saved81 aria-label="Finished videos"></select><div id=msg81 role=status></div><div id=new81></div><p id=account6></p><button id=login6 onclick="account6(\'login6\')">Sign in to Claude ↗</button><button id=status6 onclick="account6(\'status6\')">Check account</button></div><div class="area mid81" id=mid81><div style="margin:auto 12%"><div class=eyebrow>02 / Your edit</div><h1>Drop in a raw take</h1><p>Claude picks the best attempts, cuts the filler, fixes misheard words and designs the graphics. You get a Premiere cut, an After Effects script and captions.</p></div></div><div class=col id=side81></div>')
  labStatus()
  $('saved81').onchange=safe(e=>e.target.value&&load(e.target.value))
  await safe(async()=>{book=await call('clients');if(!$('new81'))return;form();if(p)review();await refresh()})()
 }
 return {draw,refresh:safe(refresh)}
})()
