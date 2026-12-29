import bpy,json,sys,math
from pathlib import Path
p=Path(sys.argv[-1]);d=json.loads((p/'timing.json').read_text())
s=bpy.context.scene
s.render.resolution_x=d['width'];s.render.resolution_y=d['height'];s.render.resolution_percentage=100
s.render.fps=d['fps'];s.frame_start=1;s.frame_end=d['frames'];s.view_settings.view_transform='Standard'
e=s.sequence_editor_create()
tracks=e.strips if hasattr(e,'strips') else e.sequences
tracks.new_movie('01 / Source',str(p/'plate.mp4'),1,1)
for i,a in enumerate(d['layers']):
 v=tracks.new_image(str(i+2)+' / '+a.get('text',a['type']),str(p/(str(i)+'.png')),i+2,1)
 v.frame_final_duration=s.frame_end;v.blend_type='ALPHA_OVER'
 for u,x,y,sc,op,r in a['keys']:
    k=1+round(u*(s.frame_end-1));v.blend_alpha=op;v.keyframe_insert(data_path='blend_alpha',frame=k)
    for name,value in zip(('offset_x','offset_y','scale_x','scale_y','rotation'),((x-.5)*d['width'],(.5-y)*d['height'],sc,sc,-math.radians(r))):
        setattr(v.transform,name,value);v.transform.keyframe_insert(data_path=name,frame=k)
s.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=str(p/'Edit.blend'))
bpy.ops.file.make_paths_relative()
bpy.ops.wm.save_as_mainfile(filepath=str(p/'Edit.blend'))
(p/'Edit.blend1').unlink(missing_ok=True)
