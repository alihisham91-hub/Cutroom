const fs=require('node:fs'), path=require('node:path'), os=require('node:os');
const {transformSync}=require('esbuild');
const {getQuickJS}=require('quickjs-emscripten');
const {spring,VERSION}=require('remotion');
const {bundle}=require('@remotion/bundler');
const {selectComposition,renderMedia,ensureBrowser}=require('@remotion/renderer');
const dir=path.resolve(process.argv[2]||'.'),mode=process.argv[3]||'render';
const browserExecutable=process.env.CUTROOM_BROWSER||null;
const allowed=new Set('div span p b i strong em svg g path circle ellipse rect line polygon polyline text tspan defs linearGradient radialGradient stop clipPath mask filter feGaussianBlur feColorMatrix feTurbulence feDisplacementMap feMerge feMergeNode feOffset feBlend pattern'.split(' '));
function clean(node,depth=0){
 if(depth>40)throw Error('Too many levels');
 if(node==null||typeof node==='boolean')return null;
 if(typeof node==='number'||typeof node==='string')return node;
 if(Array.isArray(node))return node.map(n=>clean(n,depth+1));
 const {tag,attrs,children}=node;
 if(!allowed.has(tag))throw Error('Unsupported element: '+tag);
 const result=Object.create(null);
 for(const [k,v] of Object.entries(attrs||{})){
  if(!/^[a-zA-Z][a-zA-Z0-9-]*$/.test(k)||/^(on|ref$|dangerously|src|href|xlink|children|constructor|is$|innerHTML|outerHTML)/i.test(k))throw Error('Unsupported attribute '+k);
  if(k==='style'){
   if(!v||typeof v!=='object'||Array.isArray(v))throw Error('Use a style object');
   for(const [a,b] of Object.entries(v))if(!/^[a-zA-Z][a-zA-Z0-9]*$/.test(a)||a==='constructor'||b!=null&&!['string','number'].includes(typeof b))throw Error('Invalid style '+a);
  }else if(typeof v==='object'&&v!==null)throw Error('Invalid attribute '+k);
  const val=JSON.stringify(v);
  if(/url\s*\((?!#[\w-]+\))|@import|image-set|https?:|file:|data:|javascript:/i.test(val))throw Error('External resources disabled');
  result[k]=v;
 }
 return {tag,attrs:result,children:clean(children,depth+1)};
}
async function bake(work,cfg){
 const Q=await getQuickJS(), vm=Q.newContext();let deadline;
 vm.runtime.setMemoryLimit(96*1024*1024);vm.runtime.setMaxStackSize(1024*1024);
 vm.runtime.setInterruptHandler(()=>Date.now()>deadline);
 function run(text){
  deadline=Date.now()+1800;
  const res=vm.evalCode(text);
  if(res.error){const err=vm.dump(res.error);res.error.dispose();throw Error(err.message+' '+(err.stack||''))}
  const v=vm.dump(res.value);res.value.dispose();return v;
 }
 let frame=0;
 try{
  const files=cfg.layers.map((name,i)=>{
   const jsx=fs.readFileSync(path.join(dir,name+'.jsx'),'utf8');
   const compiled=transformSync('const Layer'+i+'=(()=>{'+jsx+'\n; return '+name+';})();',{loader:'jsx',jsxFactory:'h',jsxFragment:'Fragment',target:'es2020',sourcefile:name+'.jsx'});
   return compiled.code
  });
  const curve=Array.from({length:cfg.frames},(_,frame)=>spring({fps:30,frame,config:{damping:16,stiffness:120}}));
  run(`
  const Fragment='fragment', curve=${JSON.stringify(curve)};
  const h=(tag,attrs,...children)=>typeof tag==='function'?tag({...attrs,children}):tag===Fragment?children:{tag,attrs,children};
  const clamp=(x,a=0,b=1)=>Math.max(a,Math.min(b,x)),mix=(a,b,u)=>a+(b-a)*u;
  const spring=(i)=>i<0?0:curve[Math.round(i)]??1;
  const interpolate=(i,keys,vals)=>{if(i<=keys[0])return vals[0];for(let j=1;j<keys.length;j++)if(i<=keys[j])return mix(vals[j-1],vals[j],(i-keys[j-1])/(keys[j]-keys[j-1]));return vals[vals.length-1]};
  const rand=n=>{let a=Math.sin(n*12.9898)*43758.5453;return a-Math.floor(a)};
  const params=${JSON.stringify(cfg.params)};
  ${files.join('\n')}
  function make(frame){const props={frame,t:frame/30,u:frame/${cfg.frames-1},fps:30,width:${cfg.width},height:${cfg.height},durationInFrames:${cfg.frames},params};
  return JSON.stringify([${files.map((_,i)=>'Layer'+i+'(props)').join(',')}])}`);
  const sample=new Set();
  let total=0;
  for(frame=0;frame<cfg.frames;frame++){
   const raw=run('make('+frame+')');
   if(!raw||raw.length>2200000||(total+=raw.length)>320000000)throw Error('Scene too large');
   if(frame===0||frame===Math.floor(cfg.frames/2)||frame===cfg.frames-1)sample.add(raw);
   const scene=clean(JSON.parse(raw));
   fs.writeFileSync(path.join(work,'s'+frame+'.json'),JSON.stringify(scene));
  }
  if(sample.size===1 && !cfg.source)throw Error('No change at first, middle or last frame');
 }catch(e){throw Error('COMPONENT ERROR at frame '+frame+': '+e.message)}
 finally{vm.dispose()}
}
async function main(){
 if(mode==='doctor'){await ensureBrowser({browserExecutable});console.log('Remotion '+VERSION+' ready');return}
 const cfg=JSON.parse(fs.readFileSync(path.join(dir,'project.json'),'utf8'));
 if(!Array.isArray(cfg.layers)||cfg.layers.length>16||!cfg.layers.every(n=>/^[A-Z][A-Za-z0-9]{0,40}$/.test(n))||!Number.isInteger(cfg.frames)||cfg.frames<2||cfg.frames>3600)throw Error('Bad composition');
 const work=fs.mkdtempSync(path.join(os.tmpdir(),'salma6-'));
 let serveUrl;
 try{
  await bake(work,cfg);
  if(mode==='check')return;
  if(cfg.source)fs.copyFileSync(path.join(dir,'plate.mp4'),path.join(work,'plate.mp4'));
  for(const [font,file] of Object.entries({Clean:'montserrat/Montserrat_400Regular',Heavy:'montserrat/Montserrat_700Bold',Display:'bebas-neue/BebasNeue_400Regular',Roman:'playfair-display/PlayfairDisplay_400Regular',Italic:'playfair-display/PlayfairDisplay_400Regular_Italic'})){
   fs.copyFileSync(path.join(__dirname,'../fonts',file+'.ttf'),path.join(work,font+'.ttf'))
  }
  if(mode==='studio'){
    fs.writeFileSync(path.join(work,'settings.json'),JSON.stringify(cfg));
    const r=require('node:child_process').spawnSync(process.execPath,[path.join(__dirname,'node_modules/@remotion/cli/remotion-cli.js'),'studio','entry.jsx','--public-dir='+work,'--props='+path.join(work,'settings.json')],{stdio:'inherit',cwd:__dirname});if(r.status!==0)throw Error('Studio stopped');return
  }
  serveUrl=await bundle({entryPoint:path.join(__dirname,'entry.jsx'),publicDir:work,rootDir:__dirname});
  const props={...cfg,hideSource:false};
  const opts={serveUrl,browserExecutable,inputProps:props,logLevel:'error',timeoutInMilliseconds:30000};
  const composition=await selectComposition({...opts,id:'Salma'});
  let last=0;
  await renderMedia({...opts,composition,codec:'h264',crf:16,concurrency:2,muted:true,outputLocation:path.join(dir,'film.mp4'),onProgress:({progress})=>{if(progress-last>.015){last=progress;fs.writeFileSync(path.join(dir,'progress.txt'),String(Math.round(progress*100)))}}});
  if(cfg.alpha)await renderMedia({...opts,inputProps:{...props,hideSource:true},composition,codec:'prores',proResProfile:'4444',imageFormat:'png',pixelFormat:'yuva444p10le',concurrency:2,muted:true,outputLocation:path.join(dir,'Overlay.mov')});
  fs.writeFileSync(path.join(dir,'render.json'),JSON.stringify({engine:'Remotion',version:VERSION,frames:cfg.frames,layers:cfg.layers}));
 }finally{fs.rmSync(work,{recursive:true,force:true});if(serveUrl&&path.isAbsolute(serveUrl)&&path.relative(os.tmpdir(),serveUrl).startsWith('remotion-'))fs.rmSync(serveUrl,{recursive:true,force:true})}
}
main().catch(e=>{console.error(e.stack);process.exitCode=1});
