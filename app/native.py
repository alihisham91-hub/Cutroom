import ctypes as c,os,json
from pathlib import Path
P=c.c_void_p;I=c.c_int;S=c.c_char_p
class Params(c.Structure):_fields_=[('v',I*256)]
class Batch(c.Structure):_fields_=[('n',I),('data',P*6)]
def load():
 global lib,model,vocab,folder
 base=Path(os.environ['LOCALAPPDATA'])/'Programs/Ollama/lib/ollama'
 folder=os.add_dll_directory(str(base))
 lib=c.CDLL(str(base/'libllama.dll'))
 gg=c.CDLL(str(base/'ggml.dll'))
 gg.ggml_backend_load_all_from_path(S(str(base).encode()))
 fn('backend_init',None)()
 root=Path.home()/'.ollama/models'
 manifest=json.loads((root/'manifests/registry.ollama.ai/library/qwen3-vl/2b-instruct').read_text())
 blob=root/'blobs'/manifest['layers'][0]['digest'].replace(':','-')
 params=fn('model_default_params',Params)()
 model=fn('model_load_from_file',P,S,Params)(str(blob).encode(),params)
 if not model:raise RuntimeError('Model load failed')
 vocab=fn('model_get_vocab',P,P)(model)
def fn(name,ret,*args):
 f=getattr(lib,'llama_'+name);f.restype=ret;f.argtypes=args;return f
def generate(prompt,limit=90,frames=None):
 if 'model' not in globals():load()
 text=('<|im_start|>system\nYou are a professional video editor. Answer in one short sentence, under 22 words. No reasoning or introductions.<|im_end|>\n<|im_start|>user\n'+prompt+'<|im_end|>\n<|im_start|>assistant\n').encode()
 tokens=(I*4096)()
 n=fn('tokenize',I,P,S,I,P,I,c.c_bool,c.c_bool)(vocab,text,len(text),tokens,4096,True,True)
 if n<=0 or n+limit>4096:raise ValueError('Prompt too long')
 params=fn('context_default_params',Params)()
 params.v[0]=4096
 ctx=fn('init_from_model',P,P,Params)(model,params)
 if not ctx:raise RuntimeError('Context failed')
 fn('set_n_threads',None,P,I,I)(ctx,4,4)
 sampler=fn('sampler_init_greedy',P)()
 out=b''
 try:
  if frames:vision(ctx,text,frames)
  for i in range(limit):
   batch=fn('batch_get_one',Batch,P,I)(tokens,n)
   if (i or not frames) and fn('decode',I,P,Batch)(ctx,batch):raise RuntimeError('Decode failed')
   t=fn('sampler_sample',I,P,P,I)(sampler,ctx,-1)
   if fn('vocab_is_eog',c.c_bool,P,I)(vocab,t):break
   buf=c.create_string_buffer(512)
   size=fn('token_to_piece',I,P,I,P,I,I,c.c_bool)(vocab,t,buf,512,0,False)
   out+=buf.raw[:size];tokens[0]=t;n=1
  return out.decode(errors='replace').strip()
 finally:
  fn('sampler_free',None,P)(sampler);fn('free',None,P)(ctx)
if __name__=='__main__':print(generate('Suggest an opening shot for a skincare commercial.'))



def vision(ctx,text,frames):
 global mt,proj
 def f(name,ret,*args):
  x=getattr(mt,'mtmd_'+name);x.restype=ret;x.argtypes=args;return x
 if 'proj' not in globals():
  mt=c.CDLL(str(Path(os.environ['LOCALAPPDATA'])/'Programs/Ollama/lib/ollama/libmtmd.dll'))
  root=Path.home()/'.ollama/models'
  m=json.loads((root/'manifests/registry.ollama.ai/library/qwen3-vl/2b-instruct').read_text())
  path=root/'blobs'/m['layers'][1]['digest'].replace(':','-')
  params=f('context_params_default',Params)()
  params.v[0]=0
  proj=f('init_from_file',P,S,P,Params)(str(path).encode(),model,params)
 if not proj:raise RuntimeError('Missing vision projector')
 class Text(c.Structure):_fields_=[('s',S),('len',c.c_size_t),('add',c.c_bool),('parse',c.c_bool)]
 marker=f('default_marker',S)()
 text=text.replace(b'user\n',b'user\n'+(marker+b'\n')*len(frames),1)
 msg=Text(text,len(text),True,True)
 chunks=f('input_chunks_init',P)()
 bits=(P*len(frames))(*(f('bitmap_init',P,I,I,S)(256,256,x) for x in frames))
 try:
  if f('tokenize',I,P,P,P,P,c.c_size_t)(proj,chunks,c.byref(msg),bits,len(bits)):raise RuntimeError('Frame tokenization failed')
  pos=I()
  if f('helper_eval_chunks',I,P,P,P,I,I,I,c.c_bool,P)(proj,ctx,chunks,0,0,512,True,c.byref(pos)):raise RuntimeError('Vision decode failed')
 finally:
  for bit in bits:f('bitmap_free',None,P)(bit)
  f('input_chunks_free',None,P)(chunks)

