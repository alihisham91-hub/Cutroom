import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"cutroom"))
import companion

class BrowserCompanionTests(unittest.TestCase):
    def test_pair_queue_ingest_and_revoke(self):
        code=companion.pair()["code"]
        session=companion.connect({"code":code})["token"]
        self.assertTrue(companion.authorized(session))
        queued=companion.enqueue({"topic":"product videography","platforms":["instagram","tiktok","youtube"],"days":30})
        self.assertEqual(queued["queued"],3)
        self.assertEqual(companion.next_command()["platform"],"instagram")
        result=companion.ingest({"platform":"instagram","items":[
            {"url":"https://www.instagram.com/reel/ABC123/","title":"Example reel"},
            {"url":"https://evil.example/reel/ABC123/","title":"Rejected"}
        ]})
        self.assertEqual(result["accepted"],1)
        item_id=companion.status()["items"][0]["id"]
        companion.ingest({"platform":"instagram","items":[
            {"url":"https://www.instagram.com/reel/ABC123/","frames":[{"time":1.0,"image":"data:image/jpeg;base64,ZmFrZQ=="}]}
        ]})
        rows=companion.selected_rows([item_id])
        self.assertEqual(len(rows),1)
        self.assertEqual(len(rows[0]["frames"]),1)
        self.assertTrue(companion.revoke(session))
        self.assertFalse(companion.authorized(session))

    def test_pair_code_expires_or_is_single_use(self):
        code=companion.pair()["code"]
        companion.connect({"code":code})
        with self.assertRaises(ValueError):companion.connect({"code":code})

if __name__=="__main__":unittest.main()
