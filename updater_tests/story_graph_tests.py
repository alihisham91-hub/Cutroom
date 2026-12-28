import unittest
from story_graph import build

class StoryGraphTests(unittest.TestCase):
    def test_connects_shots_actions_subject_candidates_and_speech(self):
        rows=[
            {"shotIndex":2,"id":0,"a":10.0,"b":12.0,"source":"camera-a.mov","label":"Product close-up"},
            {"shotIndex":5,"id":1,"a":3.0,"b":5.0,"source":"camera-b.mov","label":"Hero reveal"}
        ]
        temporal=[
            {"shot":2,"start":10.0,"analysis":{"sceneChanges":[11.0],"blackIntervals":[],"opticalFlow":[{"from":10.2,"to":10.7,"direction":"pan right"}],"onScreenText":[]}},
            {"shot":5,"start":3.0,"analysis":{"sceneChanges":[],"blackIntervals":[[4.0,4.2]],"opticalFlow":[],"onScreenText":[{"time":4.5,"text":"NEW FORMULA"}]}}
        ]
        semantic=[
            {"shot":2,"source":"camera-a.mov","objects":[{"class":"bottle","trackId":4,"time":10.5,"confidence":.9}],"actions":[{"label":"pouring","confidence":.8,"start":10.0,"end":11.0}] ,"appearanceSignatures":[{"class":"bottle","trackId":4,"hist":[1.0,0.0]}]},
            {"shot":5,"source":"camera-b.mov","objects":[{"class":"bottle","trackId":8,"time":4.0,"confidence":.88}],"actions":[{"label":"holding","confidence":.7,"start":3.0,"end":5.0}],"appearanceSignatures":[{"class":"bottle","trackId":8,"hist":[.99,.01]}]}
        ]
        speech=[{"source":"camera-a.mov","segments":[[10.2,10.8,"Introducing the new formula"]]}]
        matches=[{"sourceA":"camera-a.mov","shotA":2,"trackA":4,"sourceB":"camera-b.mov","shotB":5,"trackB":8,"class":"bottle","appearanceSimilarity":.99}]
        graph=build(rows,temporal,semantic,speech,matches)
        self.assertEqual(graph["summary"]["shots"],2)
        self.assertEqual(graph["summary"]["trackedObjects"],2)
        self.assertEqual(graph["summary"]["actionPredictions"],2)
        self.assertTrue(any(x["type"]=="possible-same-appearance" for x in graph["edges"]))
        self.assertTrue(any(x["type"]=="speech" and x["text"]=="Introducing the new formula" for x in graph["nodes"]))
        action=next(x for x in graph["nodes"] if x["type"]=="action-prediction" and x["label"]=="holding")
        self.assertEqual(action["sequenceStart"],2.0)
        self.assertEqual(action["sequenceEnd"],4.0)
        self.assertTrue(any(x["technique"]=="internal scene cut" for x in graph["techniqueHypotheses"]))
        self.assertTrue(any(x["technique"]=="black/fade transition candidate" for x in graph["techniqueHypotheses"]))
        # Second shot follows the first in edit time even though its source in-point is earlier.
        self.assertEqual(next(x for x in graph["nodes"] if x["id"]=="shot-6")["sequenceStart"],2.0)

    def test_graph_limits_and_evidence_caveats(self):
        graph=build([{"id":0,"a":0,"b":1,"source":"x"}],[],[])
        self.assertIn("not proof of identity",graph["limits"])
        self.assertEqual(graph["summary"]["shots"],1)


    def test_trim_reorder_and_motion(self):
        from story_graph import visual_logic
        rows=[dict(shotIndex=9,a=5,b=6,sequenceEnd=1.001),dict(shotIndex=3,a=0,b=1)]
        temporal=[dict(shot=k,analysis={"opticalFlow":[{"from":a,"to":a+.5,"direction":"pan right"}]})
                  for k,a in ((9,5),(3,0))]
        objects=[{"class":"bottle","trackId":1,"time":t,"box":box} for t,box in
                 [(4,[0,.5,1,.8]),(5,[.3,.1,.4,.2]),(5.5,[.3,.1,.5,.3])]]
        sem=[dict(shot=9,objects=objects,actions=[dict(start=4,end=5,label="old")])]
        first,last=visual_logic(rows,temporal,sem)
        self.assertEqual(first["lane"],"lower")
        self.assertEqual(first["actions"],[])
        self.assertEqual(first["subjects"][0]["areaRatio"],4)
        self.assertTrue(first["framingHypotheses"])
        self.assertEqual(last["start"],1.001)
        self.assertIn("Image motion carries through",last["cutHypotheses"])

    def test_windows_and_unsampled_gap(self):
        rows=[dict(id=0,a=i,b=i+1) for i in range(14)]
        g=build(rows,[],[],mode="export windows")
        self.assertEqual(g["visualLogic"][-1]["start"],13)
        self.assertEqual(g["visualLogic"][5]["coverage"],"log only")
        self.assertFalse(any(e["type"]=="edit-cut" for e in g["edges"]))
        self.assertNotIn("cutHypotheses",g["visualLogic"][1])

    def test_approved_arabic_and_placement(self):
        import reel
        text="جرّبها بنفسك"
        cut=[dict(a=0,b=2,id=0,shot=1,label="demo")]
        beat=dict(start=0,end=2,occupied=[3,0],coverage="sampled",ocr=["اسم"],speech="",lane="lower")
        book=dict(versions={"V2":cut},selected="V2",visualLogic=[beat])
        def fake(role,prompt):
            cue=dict(copy=text,start=0,end=.65,kind="title",action="reveal",animation="rule",position="upper")
            return dict(plan="test",cues=[cue,dict(cue,copy="wrong",start=1,end=2)] if role.startswith("Motion") else [])
        reel.finish(book,dict(motion=dict(approved=text,animation="auto")),[dict(fps="25")],fake)
        cue,=book["cues"][1]["items"]
        self.assertEqual((cue["copy"],cue["position"],cue["animation"]),(text,"lower","fade"))
        self.assertIn("Short hold for this copy",cue["review"])
        beat["occupied"]=[1,2]
        reel.design_cue(cue,{},dict(animation="plate"),[beat])
        self.assertEqual(cue["animation"],"plate")
        self.assertIn("Both bands intersect detected subjects",cue["review"])

    def test_directional_motion_and_readable_hold(self):
        import reel
        beat=dict(start=0,end=3,flowIn='pan left',occupied=[0,0],coverage='sampled',ocr=[],speech='',lane='review')
        cue=dict(start=0,end=3,copy='Cairo',kind='title',position='upper')
        reel.design_cue(cue,dict(animation='veil'),dict(animation='auto',energy='quiet'),[beat],30)
        self.assertEqual(cue['animation'],'veil')
        self.assertEqual(cue['timing']['direction'],-1)
        self.assertGreater(cue['timing']['hold'],1.8)
        self.assertEqual(cue['timing']['enterFrames'],20)

    def test_director_audition_ranges(self):
        from unittest.mock import patch
        import directors
        pool=[dict(id=i%3,a=i*10,b=i*10+8) for i in range(14)]
        with patch.object(directors,'assembly',return_value=b'video'):
            video,index=directors.audition(pool,[],12,None)
        self.assertEqual(len(index),6)
        self.assertEqual(index[-1]['reelOut'],12)
        self.assertEqual(len({pool[x['shot']]['id'] for x in index}),3)
        for x in index:
            self.assertGreaterEqual(x['sourceIn'],pool[x['shot']]['a'])
            self.assertLessEqual(x['sourceOut'],pool[x['shot']]['b'])

    def test_creative_brief_without_footage(self):
        import directors,threading
        state={}
        data=dict(key='test',model='test',permission=True,target=12,brief='concept')
        directors.direct('/creative',data,state,lambda *args:dict(directions=[dict(title='A',plan='B')]),None,threading.Event())
        self.assertEqual(state['report']['options'][0]['title'],'A')


class OriginalDrawingTests(unittest.TestCase):
    def setUp(self):
        self.part=dict(color='#ABC789',width=4,path=[[0,0],[20,12],[44,4]],
                       endPath=[[0,0],[20,-12],[44,4]],
                       keys=[[0,20,55,100,0,100,0],[100,50,56,110,5,100,100]])
        self.art=dict(start=.1,event=.7,end=1.8,evidence='Steam above cup',name='Steam',
                      purpose='Follow the steam',layers=[self.part])
        self.points=[dict(start=20,end=21,shot=4,description='pour'),dict(start=21,end=22,shot=7,description='reaction')]

    def test_frames_and_cut_boundary(self):
        import reel
        c=reel.vector_cue(self.art,20,2,self.points,30)
        self.assertEqual((c['start'],c['event'],c['end'],c['shot']),(20.1,20.7,21,4))
        self.assertEqual(c['layers'][0]['keys'][-1][0],630)
        self.assertEqual(c['layers'][0]['endPath'][1][1],-12)
        self.assertEqual(c['copy'],'')

    def test_reject_invalid_art(self):
        import reel
        for change in [dict(color='alert()'),dict(width=float('nan')),dict(path=[[0,0]]),
                       dict(endPath=[]),dict(keys=self.part['keys'][::-1]),dict(width=-1)]:
            with self.assertRaises(ValueError):
                reel.vector_cue(dict(self.art,layers=[dict(self.part,**change)]),20,2,self.points,30)

    def test_selected_video_to_native_handoff(self):
        import reel,threading,io,zipfile
        from unittest.mock import patch
        from types import SimpleNamespace
        cut=[dict(id=0,a=10,b=12,shot=7,label='pour')]
        book=dict(versions={'V1':[],'V2':cut},selected='V2',brief='Demo')
        media=[dict(fps='30',w=1080,h=1920,rotation=0)]
        data=dict(key=SimpleNamespace(review=15,mode='local'),model='test',
                  motion=dict(icons='custom',animation='auto',approved='Only this'))
        def vision(key,model,prompt,video):
            self.assertEqual(video,b'chosen footage')
            return dict(drawings=[self.art,dict(self.art,layers=[])])
        def text(*args):return dict(plan='test',cues=[])
        with patch('directors.assembly',return_value=b'chosen footage') as assembly:
            reel.finish(book,data,media,text,lambda:reel.scene_art(book,data,media,vision,threading.Event(),{}))
            self.assertIs(assembly.call_args.args[1],cut)
        self.assertEqual(len(book['warnings']),1)
        self.assertEqual(book['cues'][1]['items'][0]['kind'],'drawing')
        with zipfile.ZipFile(io.BytesIO(),'w') as z:
            reel.export_files(z,book,media)
            self.assertIn(b'"kind": "drawing"',z.read('Cutroom-Graphics.jsx'))


    def test_depth_and_occlusion(self):
        import reel
        self.part.update(spring=[9,4,8,2],follow=False)
        self.art.update(anchor=[30,41],foreground=[[10,20],[10,70],[50,50]],light=[-40,3,60])
        c=reel.vector_cue(self.art,20,2,self.points,30)
        self.assertEqual(c['light'],[-40,3,60])
        self.assertEqual(c['layers'][0]['spring'],[9,4,8,2])
        self.assertFalse(c['layers'][0]['follow'])
        for bad in [dict(light=[0,30,90]),dict(anchor=[10,float('nan')]),dict(foreground=[[0,0],[1,1],[2,2]])]:
            with self.assertRaises(ValueError):
                reel.vector_cue(dict(self.art,**bad),20,2,self.points,30)

    def test_patch_tracking(self):
        import reel,threading
        from unittest.mock import patch
        try:import numpy as np
        except ImportError:self.skipTest('Optional NumPy unavailable')
        frames=np.zeros((8,100,120),dtype=np.uint8)
        detail=np.random.default_rng(7).integers(0,255,(9,9),dtype=np.uint8)
        for i,frame in enumerate(frames):
            frame[46:55,50+i*2:59+i*2]=detail
        frames[-1]=0
        c=dict(start=0,end=8/24,event=3/24,anchor=[50,50])
        with patch.object(reel,'run',side_effect=[b'{"streams":[{"width":120,"height":100}]}',frames.tobytes()]):
            result=reel.track_detail(b'test',c,0,24,threading.Event())
        self.assertEqual(result['held'],1)
        self.assertEqual(result['keys'][0][1],-5)
        self.assertEqual(result['keys'][-1][1],5)

if __name__=="__main__":unittest.main()
