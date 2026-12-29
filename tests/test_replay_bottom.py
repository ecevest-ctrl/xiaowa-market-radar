import json
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import replay_bottom as rb
import update_report as u
class ReplayTests(unittest.TestCase):
    def test_replay_results_from_archived_inputs(self):
        data=json.loads((u.DATA/"replay-2026-12-28.json").read_text())
        result=rb.replay(data,u.is_session)
        self.assertEqual(result["signals"],data["signals"])
        self.assertEqual(result["sessions"],data["sessions"])
        self.assertEqual(len(result["sessions"]),42)
        self.assertEqual(sum(x["gate"]=="active" for x in result["sessions"]),7)
        self.assertEqual(len(result["signals"]),21)
        self.assertTrue(all(x["fullTechnicalScan"] for x in result["sessions"] if x["gate"]=="active"))
        self.assertTrue(any(x["symbol"]=="AMD" and x["date"]=="2026-12-16" for x in result["signals"]))
        self.assertFalse(any(x["symbol"]=="AMD" and x["date"]=="2026-12-28" for x in result["signals"]))
