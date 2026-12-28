import unittest
from semantic_video import cross_shot_matches

class SemanticVideoTests(unittest.TestCase):
    def test_cross_shot_product_candidates_match_only_same_classes(self):
        left={"source":"shot-a","appearanceSignatures":[
            {"class":"bottle","trackId":1,"hist":[1.0,0.0]},
            {"class":"person","trackId":2,"hist":[0.0,1.0]}]}
        right={"source":"shot-b","appearanceSignatures":[
            {"class":"bottle","trackId":8,"hist":[.99,.01]},
            {"class":"cup","trackId":9,"hist":[1.0,0.0]}]}
        matches=cross_shot_matches([left,right],threshold=.9)
        self.assertEqual(len(matches),1)
        self.assertEqual(matches[0]["class"],"bottle")
        self.assertIn("candidate",matches[0]["status"])

    def test_cross_shot_match_rejects_weak_similarity(self):
        left={"source":"a","appearanceSignatures":[{"class":"person","trackId":1,"hist":[1.0,0.0]}]}
        right={"source":"b","appearanceSignatures":[{"class":"person","trackId":2,"hist":[0.0,1.0]}]}
        self.assertEqual(cross_shot_matches([left,right],threshold=.86),[])

if __name__=="__main__":unittest.main()
