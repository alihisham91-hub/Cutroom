import json,tempfile,unittest,subprocess,threading
from pathlib import Path
from unittest.mock import patch
import media_intelligence

class TemporalAnalysisTests(unittest.TestCase):
    def test_motion_summary_is_explicitly_coarse(self):
        summary=media_intelligence._summarize_motion([
            {"direction":"pan right","motionSpread":1.2},
            {"direction":"pan right","motionSpread":1.8},
            {"direction":"mostly static","motionSpread":0.1}
        ])
        self.assertEqual(summary["dominant"][0],("pan right",2))
        self.assertAlmostEqual(summary["medianSpread"],1.2)

    def test_temporal_scene_events_are_timestamped(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"sample.mp4";path.write_bytes(b"mock")
            probe={"streams":[{"width":320,"height":180,"r_frame_rate":"25/1"}],
                   "format":{"duration":"4.0"}}
            outputs=[
                subprocess.CompletedProcess([],0,json.dumps(probe).encode(),b""),
                subprocess.CompletedProcess([],0,b"",b"pts_time:0.500 pts_time:2.000"),
                subprocess.CompletedProcess([],0,b"",b"black_start:2.1 black_end:2.3")
            ]
            with patch.object(media_intelligence,"run",return_value=json.dumps(probe).encode()),\
                 patch.object(media_intelligence,"tool",side_effect=outputs),\
                 patch.object(media_intelligence,"capabilities",return_value={"sceneDetection":"FFmpeg","opticalFlow":False,"ocr":False}):
                result=media_intelligence.inspect(path,0,4,threading.Event(),"deep")
            self.assertEqual(result["sceneChanges"],[0.5,2.0])
            self.assertEqual(result["blackIntervals"],[[2.1,2.3]])
            self.assertGreaterEqual(result["temporalSamples"],2)

    def test_demucs_is_optional_and_never_silently_downloaded(self):
        with patch.object(media_intelligence.shutil,"which",return_value=None):
            with self.assertRaisesRegex(ValueError,"not installed"):
                media_intelligence.audio_separation("unused.wav",0,2,"unused",threading.Event())

if __name__=="__main__":unittest.main()
