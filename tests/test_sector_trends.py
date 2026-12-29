import datetime as dt
import json
import copy
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import update_report as r
import sector_trends as t

class SectorTests(unittest.TestCase):
    def test_seed_rotation_and_no_lookahead(self):
        for day in ("2026-12-24","2026-12-28"):
            x=json.loads((r.DATA/(day+".json")).read_text())["sectorTrends"]
            t.validate(x,day,r.SECTORS,r.is_session)
            self.assertEqual(x["dates"][-1],day)
            self.assertEqual(len(x["items"]),11)
        self.assertEqual(x["items"][0]["symbol"],"XLE")
        self.assertEqual(x["items"][-1]["symbol"],"XLK")
        self.assertEqual(x["items"][-1]["state"],"weakening")
    def test_reject_missing_and_tampered_data(self):
        d=json.loads((r.DATA/"2026-12-28.json").read_text())
        x=copy.deepcopy(d["sectorTrends"]);x["items"].pop()
        with self.assertRaises(ValueError):t.validate(x,d["date"],r.SECTORS,r.is_session)
        x=copy.deepcopy(d["sectorTrends"]);x["items"][0]["relative5"]+=1
        with self.assertRaises(ValueError):t.validate(x,d["date"],r.SECTORS,r.is_session)
        x=copy.deepcopy(d["sectorTrends"]);x["items"][0]["adjusted"][1]=None
        with self.assertRaises(ValueError):t.validate(x,d["date"],r.SECTORS,r.is_session)
        d.pop("sectorTrends")
        with self.assertRaisesRegex(ValueError,"行业趋势不完整"):r.assert_complete(d)
    def test_relative_classification(self):
        self.assertEqual(t.classify(2,1),("strengthening","增强领跑"))
        self.assertEqual(t.classify(-2,1),("recovering","落后改善"))
        self.assertEqual(t.classify(1,-1),("cooling","领先降温"))
        self.assertEqual(t.classify(-2,-1),("weakening","转弱落后"))
