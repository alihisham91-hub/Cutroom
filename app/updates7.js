let updateInfo,updatePoll,updateBusy=false,rebooting=false
function openUpdates(){
 if(!$('upgradeBox').open)$('upgradeBox').showModal()
 runUpdate('status')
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
 clearTimeout(updatePoll)
 const ctrl=new AbortController(),timeout=setTimeout(()=>ctrl.abort(),6000)
 try{
  const res=await fetch('/updates7',{method:'POST',body:JSON.stringify({key,action,revision:updateInfo?.revision}),signal:ctrl.signal})
  const u=await res.json()
  if(u.error)throw Error(u.error)
  if(rebooting&&u.phase!=='restarting'){location.reload();return}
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
  $('uinfo').textContent=rebooting?'Waiting for Cutroom to restart…':e.message
  if(rebooting||updateInfo?.phase==='downloading')updatePoll=setTimeout(()=>runUpdate('status'),900)
  else $('ucheck').disabled=false
 }finally{clearTimeout(timeout);updateBusy=false}
}
setTimeout(()=>runUpdate('check'),2500)
