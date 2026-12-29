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
 if(confirm('Install Cutroom '+updateInfo.latest+' from your GitHub branch and restart? Save any unsaved edits first.'))runUpdate('install')
}
async function runUpdate(action){
 if(updateBusy)return
 updateBusy=true
 if(action==='install')installPending=true
 clearTimeout(updatePoll)
 const ctrl=new AbortController(),timeout=setTimeout(()=>ctrl.abort(),10000)
 try{
  const body=JSON.stringify({key,action,revision:updateInfo?.revision})
  let res,raw
  try{
   res=await fetch('/updates7',{method:'POST',body,signal:ctrl.signal,cache:'no-store'})
   raw=await res.text()
  }catch(cause){throw Object.assign(Error('Local connection lost'),{offline:true,cause})}
  if(res.status===403)throw Error('Session changed. Open Cutroom again using Start Cutroom.cmd.')
  if(res.status>=500)throw Object.assign(Error('Local service unavailable'),{offline:true})
  const u=JSON.parse(raw)
  failedChecks=0
  loadedVersion??=u.current
  if(u.error)throw Error(u.error)
  if((rebooting&&u.phase!=='restarting')||u.current!==loadedVersion){location.reload();return}
  if(!['downloading','restarting'].includes(u.phase))installPending=false
  updateInfo=u
  const available=newer(u.latest,u.current)
  const busy=['checking','downloading','restarting'].includes(u.phase)
  $('uversion').textContent='Cutroom '+u.current
  $('uinfo').textContent=({idle:u.message||'Check GitHub for a new Studio version.',checking:'Checking GitHub…',checked:available?'Version '+u.latest+' available':'You’re up to date.',downloading:'Downloading and verifying files…',restarting:'Restarting Cutroom…',error:u.message})[u.phase]
  $('unotes').textContent=available?u.notes:''
  $('ucheck').disabled=busy
  $('uinstall').hidden=busy||!available
  for(const b of document.querySelectorAll('.upgrade7'))b.textContent=available?'Update '+u.latest:'Updates'
  if(['downloading','restarting'].includes(u.phase)&&!$('upgradeBox').open)$('upgradeBox').showModal()
  if(u.phase==='restarting')rebooting=true
  if(busy)updatePoll=setTimeout(()=>runUpdate('status'),450)
 }catch(e){
  $('uinstall').hidden=true
  $('ucheck').disabled=false
  if(!e.offline){$('uinfo').textContent=e.message;return}
  failedChecks++
  $('uinfo').textContent=(rebooting?'Waiting for Cutroom to restart…':'Local Cutroom service unavailable. Retrying…')+
    (failedChecks>=4?' If the launcher is closed, run Start Cutroom.cmd.':'')
  const next=installPending||rebooting||action!=='check'?'status':'check'
  updatePoll=setTimeout(()=>runUpdate(next),Math.min(5000,800*failedChecks))
 }finally{clearTimeout(timeout);updateBusy=false}
}
setTimeout(()=>runUpdate('check'),2500)
