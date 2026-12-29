let mi=0,sel='',pins=[],sig='',running=false,clock=0,vids=[],raf=0
const reel=()=>s.reels[mi],versions=()=>reel()?.versions||[],picked=()=>versions().find(x=>x.id===sel),mediaUrl=id=>'/'+key+'/motion/'+mi+'/'+id+'.mp4'
function studio(i){
 if(!s.reels?.[i])return setup()
 cancelAnimationFrame(raf);vids.forEach(v=>v.pause());vids=[];mi=i;sel='';pins=[];sig='';clock=0;running=false
 const box=$('studioBox')
 box.innerHTML='<div class="mrow mhead"><b>❯❯ &nbsp; Motion Studio</b><span>Salma</span><select id="mreel" onchange="studio(+this.value)">'+s.reels.map((r,j)=>'<option value="'+j+'" '+(i===j?'selected':'')+'>'+esc(r.title)+'</option>').join('')+'</select><span class="space"></span><span id="mlink"></span><button onclick="this.closest(\'dialog\').close()">Close ×</button></div>'+
 '<div class="mwork"><div class="mleft"><div class="mrow"><b>Concepts</b><span id="mn"></span><span class="space"></span><button id="starOnly" onclick="this.classList.toggle(\'on\');gallery()">★</button></div><div id="gallery"></div><div class="mrow live"><input id="amount" type="number" min="1" max="20" value="6"><button onclick="generateVersions(\'new\')" class="job">+ New options</button></div></div>'+
 '<div class="mcenter"><div class="mrow"><select id="many" onchange="mountMotion()"><option value="1">Single</option><option value="2">Compare 2</option><option value="4">Compare 4</option></select><select id="layer" onchange="mountMotion()"><option>Composite</option><option>Wipe</option><option>Original</option><option>Alpha</option></select><input id="wipe" type="range" oninput="wipeMotion()" hidden><button id="safe" onclick="this.classList.toggle(\'on\');$(\'mstage\').classList.toggle(\'safe\')">Safe</button><span class="space"></span><button onclick="document.fullscreenElement?document.exitFullscreen():this.closest(\'.mcenter\').requestFullscreen()">⛶</button></div><div id="mstage"></div><input type="range" id="seek" min="0" step=".001" value="0" oninput="seekMotion(+this.value)"><div class="mrow"><button onclick="stepMotion(-1)">◂│</button><button id="play" onclick="playMotion(!running)">▶</button><button onclick="stepMotion(1)">│▸</button><span id="mt">0.00s</span><span class="space"></span><button id="loop" class="on" onclick="this.classList.toggle(\'on\')">Loop</button><button id="sound" onclick="this.classList.toggle(\'on\');soundMotion()">Muted</button><select id="rate" onchange="soundMotion()"><option value=".25">¼×</option><option value=".5">½×</option><option value="1" selected>1×</option><option value="2">2×</option></select></div></div>'+
 '<div class="mright"><b id="mk">Select a concept</b><small id="mmeta"></small><div class="live"><label>Title<input id="mtitle"></label><label>Caption<input id="mcap"></label><label>Placement<select id="pos"><option>Top</option><option>Middle</option><option>Bottom</option></select></label><label>Borrow motion from<select id="mix"></select></label><label>Revision note<textarea id="note" placeholder="faster, top, #FFAA88"></textarea></label><details><summary>Timed text</summary><textarea id="cues" placeholder="0 | 1.5 | Title | Caption"></textarea></details><button class="job" onclick="generateVersions(\'revise\')">Save revision</button><button class="job" onclick="generateVersions(\'similar\')">+ 3 variations</button></div><small id="mnote"></small><small id="mrule"></small></div></div>'+
 '<div class="mrow mfoot"><span id="mstatus"></span><span class="space"></span><button id="mstop" hidden onclick="api(\'stop\')">Stop</button><button class="live" onclick="$(\'studioBox\').close();clipDetail(mi)">Clip details</button><button class="live" onclick="motionAct(\'motionFiles\')">Files</button><button class="live job" onclick="motionAct(\'alpha\')">Export 4444</button><button class="live job" onclick="motionAct(\'openAE\')">Edit in After Effects</button><button class="live job" title="Export a Premiere sequence with graphics on V2" onclick="motionAct(\'motionXml\')">XML + V2</button><button class="live job" id="msend"  onclick="motionAct(\'motionSend\')">Send to Premiere ↗</button></div>'
 box.onclose=()=>{cancelAnimationFrame(raf);running=false;vids=[];box.innerHTML=''}
 box.onkeydown=e=>{if(/INPUT|TEXTAREA|SELECT|BUTTON/.test(e.target.tagName))return
 if(e.code==='Space'){e.preventDefault();playMotion(!running)}
 if(['ArrowRight','ArrowLeft'].includes(e.code))stepMotion(e.code==='ArrowRight'?1:-1)}
 if(!box.open)box.showModal()
 studioUpdate()
}
function studioUpdate(){
 const box=$('studioBox');if(!box?.open)return
 if(!reel()){box.close();return}
 $('mlink').textContent=s.connected?(s.automatic?'● Auto import':'● Manual import'):'Premiere offline'
 $('mstatus').textContent=s.status||''
 $('mstatus').title=s.status||''
 $('mstop').hidden=!s.busy
 const now=JSON.stringify(versions().map(v=>[v.id,v.favorite]))
 if(now!==sig){sig=now;gallery()
 if(!picked())pickMotion(versions()[0]?.id)
 else mixMenu()}
 box.querySelectorAll('.job').forEach(b=>b.disabled=s.busy||(!picked()&&!b.closest('.mleft')))
 $('msend').disabled||=!!s.queued
 $('msend').textContent=s.connected?'Send to Premiere ↗':'Connect Premiere'
}
function gallery(){
 $('mn').textContent=versions().length
 $('gallery').innerHTML=versions().filter(v=>!$('starOnly').classList.contains('on')||v.favorite).map(v=>'<div class="mcard '+(v.id===sel?'active':'')+'"><button onclick="pickMotion(\''+v.id+'\')"><video muted playsinline preload="metadata" src="'+mediaUrl(v.id)+'#t=0.3" onmouseenter="this.play().catch(()=>{})" onmouseleave="this.pause()"></video><span>'+v.num+' · '+esc(v.kind)+'</span></button><button title="Favorite" onclick="motionAct(\'favorite\',\''+v.id+'\')">'+(v.favorite?'★':'☆')+'</button><input type="checkbox" title="Pin for comparison" '+(pins.includes(v.id)?'checked':'')+' onchange="pinMotion(\''+v.id+'\',this.checked)"></div>').join('')||'No options here yet.'
}
function pinMotion(id,on){pins=pins.filter(x=>x!==id);if(on)pins.unshift(id);pins=pins.slice(0,3);if(on&&$('many').value==='1')$('many').value='2';gallery();mountMotion()}
function mixMenu(){let last=$('mix').value;$('mix').innerHTML='<option value="">Keep current</option>'+versions().filter(x=>x.id!==sel).map(x=>'<option value="'+x.id+'">'+x.num+' · '+esc(x.kind)+'</option>').join('');$('mix').value=last}
function pickMotion(id){
 sel=id;gallery();mixMenu()
 let v=picked();if(!v){cancelAnimationFrame(raf);vids=[];running=false;$('mstage').textContent='Generate options to start reviewing';return}
 $('mk').textContent=v.num+' · '+v.kind
 $('mmeta').textContent=[v.opts.profile||v.reference,v.opts.accent,v.parent?'Revision of '+versions().find(x=>x.id===v.parent)?.num:''].filter(Boolean).join('  ·  ')
 $('mrule').textContent=v.rule||''; $('mnote').textContent=v.note?Number(v.at).toFixed(2)+'s · '+v.note:''
 for(let [k,p] of Object.entries({mtitle:'title',mcap:'caption',pos:'position',cues:'cues'}))$(k).value=v.opts[p]||''
 $('note').value=$('mix').value=''
 mountMotion()
}
function mountMotion(){
 if(!picked())return
 cancelAnimationFrame(raf);vids.forEach(x=>x.pause());vids=[]
 let ids=[...new Set([sel,...pins,...versions().map(v=>v.id)])].slice(0,+$('many').value)
 let stage=$('mstage'),layer=$('layer').value
 stage.innerHTML='';stage.style.gridTemplateColumns=ids.length>1?'1fr 1fr':'1fr';stage.style.gridTemplateRows=ids.length>2?'1fr 1fr':'1fr'
 $('wipe').hidden=layer!=='Wipe'
 for(let id of ids){
 let cell=document.createElement('div'),frame=document.createElement('div'),v=versions().find(x=>x.id===id)
 cell.className='mcell';cell.append(frame);stage.append(cell)
 for(let file of [layer==='Original'?'source':id+(layer==='Alpha'?'-alpha':''),...(layer==='Wipe'?['source']:[])]){
 let el=document.createElement('video');el.muted=true;el.playsInline=true;el.preload='auto';el.src=mediaUrl(file);frame.append(el);vids.push(el)
 el.onloadedmetadata=()=>{if(!vids.includes(el))return
 frame.style.aspectRatio=el.videoWidth+'/'+el.videoHeight
 frame.style.width='min(100cqw, '+100*el.videoWidth/el.videoHeight+'cqh)'
 el.currentTime=Math.min(clock,el.duration);if(el===vids[0])$('seek').max=el.duration}
 el.onerror=()=>{$('mstatus').textContent='Playback failed. Check the motion files.'}
 }
 let tag=document.createElement('span');tag.textContent=v.num+' · '+v.kind;cell.append(tag)
 }
 wipeMotion();soundMotion();playMotion(running)
}
function wipeMotion(){document.querySelectorAll('.mcell video+video').forEach(x=>x.style.clipPath='inset(0 '+(100-$('wipe').value)+'% 0 0)')}
function soundMotion(){$('sound').textContent=$('sound').classList.contains('on')?'Sound':'Muted';vids.forEach((v,i)=>{v.muted=i!==0||$('sound').textContent==='Muted';v.playbackRate=+$('rate').value})}
function readMotion(t){clock=t;$('seek').value=t;$('mt').textContent=t.toFixed(2)+' / '+Number($('seek').max).toFixed(2)+'s'}
function seekMotion(t){if(!vids.length)return;readMotion(Math.max(0,Math.min(t,+$('seek').max)));vids.forEach(v=>v.currentTime=clock)}
function stepMotion(d){playMotion(false);let [a,b=1]=String(s.media[reel().rows[0].id].fps||30).split('/');seekMotion(clock+d*b/a)}
function playMotion(on){
 cancelAnimationFrame(raf);if(!vids.length)return
 running=on;$('play').textContent=on?'Ⅱ':'▶'
 if(on&&vids[0].ended)seekMotion(0)
 vids.forEach(v=>on?v.play().catch(e=>{if(e.name!=='AbortError'&&vids.includes(v))playMotion(false)}):v.pause())
 function tick(){
 let first=vids[0];if(!running||!first)return
 if(first.ended){if($('loop').classList.contains('on')){seekMotion(0);playMotion(true)}else playMotion(false);return}
 if(first.readyState>=2){readMotion(first.currentTime);for(let v of vids.slice(1))if(v.readyState>=2&&!v.seeking&&Math.abs(v.currentTime-clock)>.085)v.currentTime=clock}
 raf=requestAnimationFrame(tick)}
 if(on)raf=requestAnimationFrame(tick)
}
function motionAct(op,id=sel){
 if(op==='motionSend'){
 if(!s.connected){$('studioBox').close();bridge();return}
 if(!confirm('Create a new sequence with graphics on V2 in '+s.destination+'?'))return}
 if(id)api(op,{index:mi,id,target:s.destination})
}
function generateVersions(mode){
 let d={index:mi,mode,count:mode==='new'?+$('amount').value:mode==='similar'?3:1}
 if(mode!=='new')Object.assign(d,{parent:sel,title:$('mtitle').value,caption:$('mcap').value,position:$('pos').value,cues:$('cues').value,mix:$('mix').value,note:$('note').value,at:clock})
 api('generate',d)
}
