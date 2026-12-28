import tempfile,unittest
from pathlib import Path
import references
from team import ROLES

class ReferenceDossierTests(unittest.TestCase):
    def test_multi_reference_comparison_is_role_specific_and_bounded(self):
        with tempfile.TemporaryDirectory() as folder:
            old=references.DB
            references.DB=Path(folder)/"profiles.json"
            try:
                ids=[]
                for name,interval,hook in [("Fast social edit",0.8,0.6),("Product film",1.6,1.2)]:
                    ids.append(references.add({
                        "name":name,"kind":"social video","notes":"Reviewed by editor",
                        "stats":{"duration":30,"analyzedWindows":6,"plannedWindows":6,"coverage":"consecutive windows",
                                 "firstTransition":hook,"changesInFirst3":2,
                                 "approximateIntervals":{"medianSeconds":interval}},
                        "roles":{role:(role+" observation for "+name) for role in ROLES},
                        "samples":[[i,"visible evidence "+str(i)] for i in range(12)]
                    }))
                data={"references":ids,"referenceApproval":True,"brief":"Create a product film"}
                references.attach(data)
                dossier=data["referenceDossier"]
                self.assertEqual(dossier["count"],2)
                self.assertEqual(dossier["timing"]["intervalRange"],[0.8,1.6])
                self.assertEqual(len(dossier["roleGuidance"]["Colorist"]),2)
                self.assertLessEqual(len(dossier["profiles"][0]["samples"]),4)
                self.assertIn("recurring patterns",dossier["instruction"])
                self.assertIn("median shot interval",data["brief"])
            finally:
                references.DB=old

    def test_expired_reference_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            old=references.DB
            references.DB=Path(folder)/"profiles.json"
            try:
                key=references.add({"name":"Expired","kind":"social video","expires":1,"stats":{},"roles":{},"samples":[]})
                with self.assertRaises(ValueError):
                    references.attach({"references":[key],"referenceApproval":True,"brief":"Test"})
            finally:
                references.DB=old

if __name__=="__main__":unittest.main()
