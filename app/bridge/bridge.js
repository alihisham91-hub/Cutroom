const pr=require('premierepro'),fs=require('uxp').storage.localFileSystem
const get=id=>document.getElementById(id), pause=ms=>new Promise(r=>setTimeout(r,ms))
let lastProject='',folder,session='',syncId='',busy=false,pulsing=false,auto=false,attempted='',bound=''
const same=(a,b)=>!!a&&!!b&&a.replace(/\//g,'\\').toLowerCase()===b.replace(/\//g,'\\').toLowerCase()
async function read(name,optional=false){
 let file
 try{file=await folder.getEntry(name)}catch(e){if(optional)return null;throw Error('Cannot read '+name+'. Select the PremiereLink folder shown by Studio.')}
 return JSON.parse(await file.read())
}
async function write(name,data){
 const f=await folder.createFile(name,{overwrite:true})
 await f.write(JSON.stringify(data))
}
async function active(){
 const p=await pr.Project.getActiveProject()
 if(!p||!p.path)throw Error('Open a saved Premiere project first.')
 return p
}
async function handshake(){
 if(!folder)throw Error('Choose the PremiereLink folder first.')
 const info=await read('studio.json')
 if(info.protocol!=='cutroom-402')throw Error('Unexpected bridge version. Update Studio and the panel together.')
 if(Math.abs(Date.now()/1000-info.at)>16)throw Error('Launch Cutroom Studio 4.2.0 to reconnect.')
 if(session!==info.session){session=info.session;syncId='';auto=false;bound='';get('auto').textContent='Enable auto import'}
}
async function ping(){
 if(!folder||pulsing)return
 pulsing=true
 try{
  await handshake()
  const p=await pr.Project.getActiveProject(),project=p&&p.path||''
  if(!same(lastProject,project)){syncId='';lastProject=project}
  if(bound&&!same(bound,project)){auto=false;bound='';get('auto').textContent='Enable auto import';syncId=''}
  await write('premiere.json',{project,session,at:Date.now()/1000,sync:syncId,auto,version:'4.2.0'})
  const job=await read('job.json',true)
  get('label').textContent='Connected • '+(project?project.split(/[\\/]/).pop():'Open a saved project')+(job?' • '+job.items.length+' queued':'')
  if(auto&&!busy&&job&&job.id!==attempted&&same(job.target,bound)&&job.approved===true){
   attempted=job.id;busy=true
   try{get('report').textContent=await pull()}catch(error){get('report').textContent=String(error)}finally{busy=false}
  }
 }catch(e){get('label').textContent=String(e)}finally{pulsing=false}
}
async function connect(){
 const next=await fs.getFolder()
 if(!next)return
 if(next.name!=='PremiereLink')throw Error('Select the folder named PremiereLink.')
 folder=next;session='';syncId='';bound='';auto=false;attempted='';get('auto').textContent='Enable auto import'
 await handshake()
 try{localStorage.setItem('studioFolder',await fs.createPersistentToken(folder))}catch(e){return 'Connected for this session. Select the folder again next launch.'}
 return 'Paired. Sync video ranges or import approved reels.'
}
async function sync(){
 await handshake()
 const project=await active(),seq=await project.getActiveSequence(),sources=[]
 if(!seq)throw Error('Open a sequence in the Timeline panel.')
 let skipped=0,reason=''
 for(let i=0;i<await seq.getVideoTrackCount();i++){
  const track=await seq.getVideoTrack(i)
  if(typeof track.isMuted==='function'&&await track.isMuted())continue
  for(const item of await track.getTrackItems((pr.Constants||pr.constants).TrackItemType.CLIP,false)){
   try{
    if(typeof item.isDisabled==='function'&&await item.isDisabled()){skipped++;continue}
    const clip=pr.ClipProjectItem.cast(await item.getProjectItem()),path=await clip.getMediaFilePath()
    const a=(await item.getInPoint()).seconds,b=(await item.getOutPoint()).seconds,start=(await item.getStartTime()).seconds
    if(!path||![a,b,start].every(Number.isFinite)||a<0||a>=b)throw Error('Missing media path or source time')
    sources.push({path,a,b,start,track:i})
   }catch(e){skipped++;reason=String(e)}
  }
 }
 if(!sources.length)throw Error('No readable video ranges. '+reason)
 const id=Date.now().toString()
 await write('ranges.json',{id,sources,target:project.path,project:seq.name,skipped})
 syncId=id
 return sources.length+' ranges sent • '+skipped+' skipped. Choose Use synced timeline in Studio.'
}
async function verify(p,item){
 const seq=(await p.getSequences()).find(x=>x.name===item.name)
 if(!seq)return false
 let count=0,tracks=[]
 for(let i=0;i<await seq.getVideoTrackCount();i++){
  const track=await seq.getVideoTrack(i)
  tracks[i]=(await track.getTrackItems((pr.Constants||pr.constants).TrackItemType.CLIP,false)).length;count+=tracks[i]
 }
 if(item.overlay && (tracks[1]!==1||tracks[0]!==item.clips-1))throw Error('Expected a separate graphics track. Inspect the sequence.')
 if(count!==item.clips)throw Error('Sequence exists with '+count+' of '+item.clips+' clips. Inspect it before retrying.')
 return true
}
async function pull(){
 await handshake()
 const p=await active(),job=await read('job.json',true)
 if(!job)throw Error('No approved handoff waiting.')
 if(!same(p.path,job.target))throw Error('Switch to '+job.target+' before importing.')
 const receipt={id:job.id,target:p.path,attempt:Date.now().toString(),verified:[],ok:false}
 try{
  for(const item of job.items){
   if(!/^[0-9a-f]{16}-[1-9]\d*\.xml$/.test(item.file)||!item.file.startsWith(job.id+'-'))throw Error('Invalid file name')
   if(!same((await active()).path,job.target)||(await read('job.json')).id!==job.id)throw Error('Project or queue changed')
   if(!await verify(p,item)){
    const file=await folder.getEntry(item.file)
    const accepted=await p.importFiles([file.nativePath],false,await p.getRootItem(),false)
    let found=false
    for(let i=0;i<30;i++){
     if(await verify(p,item)){found=true;break}
     await pause(400)
    }
    if(!found)throw Error(accepted?'Import unconfirmed. Check Premiere, then retry.':'Premiere declined the XML. Check media paths and retry.')
   }
   receipt.verified.push(item.name)
   get('report').textContent='Verified '+receipt.verified.length+' of '+job.items.length
  }
  receipt.ok=true;receipt.message='Verified '+receipt.verified.length+' sequences. Save your Premiere project.'
 }catch(e){receipt.message=String(e)}
 await write('receipt.json',receipt)
 return receipt.message
}
for(const [id,fn] of Object.entries({connect,sync,pull,auto:async()=>{
 await handshake()
 const p=await active()
 auto=!auto;bound=auto?p.path:''
 get('auto').textContent=auto?'Disable auto import':'Enable auto import'
 return auto?'Approved sequences import into this project while the panel is open.':'Manual import enabled.'
}})){
 get(id).addEventListener('click',async()=>{
  if(busy)return
  busy=true;get(id).disabled=true;get('report').textContent='Working…'
  try{get('report').textContent=await fn()||''}catch(e){get('report').textContent=String(e)}
  finally{busy=false;get(id).disabled=false;await ping()}
 })
}
async function restore(){
 try{
  const token=localStorage.getItem('studioFolder')
  if(token&&!folder)folder=await fs.getEntryForPersistentToken(token)
 }catch(e){get('label').textContent='Select the bridge folder again.'}
 await ping()
}
restore()
setInterval(ping,3500)

