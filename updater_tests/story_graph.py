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

if __name__=="__main__":unittest.main()
