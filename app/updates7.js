let failedChecks=0,installPending=false,loadedVersion
let updateInfo,updatePoll,updateBusy=false,rebooting=false
function openUpdates(){
 if(!$('upgradeBox').open)$('upgradeBox').showModal()
 runUpdate(updateInfo?'status':'check')
}
function newer(a,b){
 if(!a)return false
 const x=a.split('.').map(Number),y=b.split('.').map(Number)
 for(let i=0;i<3;i++)if(x[i]!==y[i])return x[i]>y[i]
 return false
}
function installRelease(){
 if(!updateInfo||!newer(updateInfo.latest,updateInfo.current))return
 if(confirm('Install Cutroom '+updateInfo.latest+' from your GitHub branch and restart automatically once idle? Save your edits first.'))runUpdate('install')
}
async function updateCredential(){
 const bytes=await crypto.subtle.digest('SHA-256',new TextEncoder().encode('Cutroom updates/'+key))
 return Array.from(new Uint8Array(bytes),n=>n.toString(16).padStart(2,'0')).join('')
}
async function runUpdate(action){
 if(updateBusy)return
 updateBusy=true
 if(action==='install')installPending=true
 clearTimeout(updatePoll)
 const ctrl=new AbortController(),timeout=setTimeout(()=>ctrl.abort(),10000)
 try{
  const body=JSON.stringify({key:await updateCredential(),action,revision:updateInfo?.revision})
  let res,raw
  try{
   res=await fetch('http://127.0.0.1:47845/updates7',{method:'POST',body,signal:ctrl.signal,cache:'no-store'})
   raw=await res.text()
  }catch(cause){throw Object.assign(Error('Local connection lost'),{offline:true,cause})}
  if(res.status===403)throw Error('Session changed. Open Cutroom again using Start Cutroom.cmd.')
  if(res.status>=500)throw Object.assign(Error('Local service unavailable'),{offline:true})
  const u=JSON.parse(raw)
  failedChecks=0
  loadedVersion??=u.current
  if(u.error)throw Error(u.error)
  if(u.current!==loadedVersion||rebooting){
   rebooting=true
   $('uinfo').textContent='Update installed · waiting for Studio to start…'
   try{
    const health=await (await fetch('/health',{cache:'no-store',signal:ctrl.signal})).json()
    if(health.version===u.current&&health.worker?.ready){location.reload();return}
   }catch{}
   updatePoll=setTimeout(()=>runUpdate('status'),1000)
   return
  }
  if(!['downloading','staged','restarting'].includes(u.phase))installPending=false
  updateInfo=u
  const available=newer(u.latest,u.current)
  const busy=['checking','downloading','staged','restarting'].includes(u.phase)
  $('uversion').textContent='Cutroom '+u.current
  $('uinfo').textContent=({idle:u.message||'Check GitHub for a new Studio version.',checking:'Checking GitHub…',checked:available?'Version '+u.latest+' available':'You’re up to date.',downloading:'Downloading and verifying files…',staged:'Verified · Cutroom will restart when jobs, account checks and handoffs finish.',restarting:'Restarting Cutroom…',error:u.message})[u.phase]
  $('unotes').textContent=available?u.notes:''
  $('ucheck').disabled=busy
  $('uinstall').hidden=busy||!available
  for(const b of document.querySelectorAll('.upgrade7'))b.textContent=available?'Update '+u.latest:'Updates'
  if(['downloading','staged','restarting'].includes(u.phase)&&!$('upgradeBox').open)$('upgradeBox').showModal()
  if(u.phase==='restarting')rebooting=true
  if(busy)updatePoll=setTimeout(()=>runUpdate('status'),u.phase==='staged'?1500:550)
 }catch(e){
  $('uinstall').hidden=true
  $('ucheck').disabled=false
  if(!e.offline){$('uinfo').textContent=e.message;return}
  failedChecks++
  $('uinfo').textContent=(rebooting?'Waiting for Cutroom to restart…':'Independent updater reconnecting…')+
    (failedChecks>=4?' When Cutroom is closed, run Update Cutroom.cmd.':'')
  const next=installPending||rebooting||action!=='check'?'status':'check'
  updatePoll=setTimeout(()=>runUpdate(next),Math.min(5000,800*failedChecks))
 }finally{clearTimeout(timeout);updateBusy=false}
}
setTimeout(()=>runUpdate('check'),2500)
