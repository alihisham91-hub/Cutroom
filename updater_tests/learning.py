import tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import references
from team import ROLES

class Local:
    mode="local"
    def ask(self,prompt,video=None):
        return {"comparison":"Final edit uses a slower opening and cleaner overlays than the references.",
                "lessons":{role:"Apply the editor-approved correction: "+role for role in ROLES}}

class LearningTests(unittest.TestCase):
    def test_final_export_comparison_persists_role_lessons(self):
        with tempfile.TemporaryDirectory() as folder:
            old_db,old_feedback=references.DB,references.FEEDBACK
            references.DB=Path(folder)/"profiles.json"
            references.FEEDBACK=Path(folder)/"editor-learning.json"
            try:
                ids=[]
                for name,interval in [("Reference A",0.7),("Reference B",1.1)]:
                    ids.append(references.add({"name":name,"kind":"social video","notes":"approved",
                      "stats":{"approximateIntervals":{"medianSeconds":interval},"analyzedWindows":4},
                      "roles":{role:"Reference note "+role for role in ROLES},"samples":[]}))
                export=Path(folder)/"final.mp4";export.write_bytes(b"mock video")
                metrics={"duration":20,"sceneChanges":[.7,1.4,2.1],"sceneChangeCount":3,
                         "motionSummary":{"dominant":[["pan right",2]]},"onScreenText":[]}
                with patch("media_intelligence.inspect",return_value=metrics):
                    result=references.learn_feedback({"path":str(export),"references":ids,
                      "rights":True,"permission":True,"correction":"Keep the product hero shot longer."},
                      {},Local(),__import__("threading").Event())
                self.assertEqual(result["references"],ids)
                self.assertTrue(references.FEEDBACK.exists())
                data={"references":ids,"referenceApproval":True,"brief":"New client project"}
                references.attach(data)
                lessons=data["referenceDossier"]["learnedCorrections"]
                self.assertEqual(len(lessons),1)
                self.assertIn("Footage Analyst",lessons[0]["lessons"])
                self.assertIn("editor corrections",data["referenceDossier"]["instruction"])
            finally:
                references.DB, references.FEEDBACK=old_db,old_feedback

    def test_learning_requires_explicit_correction(self):
        with tempfile.TemporaryDirectory() as folder:
            old_db,old_feedback=references.DB,references.FEEDBACK
            references.DB=Path(folder)/"profiles.json";references.FEEDBACK=Path(folder)/"feedback.json"
            try:
                key=references.add({"name":"Reference","kind":"social video","stats":{},"roles":{},"samples":[]})
                p=Path(folder)/"final.mp4";p.write_bytes(b"x")
                with self.assertRaises(ValueError):
                    references.learn_feedback({"path":str(p),"references":[key],"rights":True,
                      "permission":True,"correction":""},{},Local(),__import__("threading").Event())
            finally:references.DB,references.FEEDBACK=old_db,old_feedback

if __name__=="__main__":unittest.main()
