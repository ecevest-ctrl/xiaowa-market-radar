import datetime as dt
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import update_report as r

class ArchiveTests(unittest.TestCase):
    def test_christmas_weekend_no_fake_session(self):
        self.assertFalse(r.is_session(dt.date(2026,12,25)))
        self.assertFalse(r.is_session(dt.date(2026,12,27)))
        self.assertTrue(r.is_session(dt.date(2026,12,24)))
        self.assertEqual(r.close_hour(dt.date(2026,12,24)),13)
        self.assertEqual(r.latest_completed(dt.datetime(2026,12,28,0,37,tzinfo=r.UTC)),dt.date(2026,12,24))
        self.assertEqual(r.latest_completed(dt.datetime(2026,12,29,0,37,tzinfo=r.UTC)),dt.date(2026,12,28))
    def test_regular_session_rejects_before_close(self):
        self.assertEqual(r.latest_completed(dt.datetime(2026,12,28,20,50,tzinfo=r.UTC)),dt.date(2026,12,24))
        self.assertEqual(r.latest_completed(dt.datetime(2026,12,28,21,30,tzinfo=r.UTC)),dt.date(2026,12,28))
    def test_independent_goog_verification(self):
        day=dt.date(2026,12,28)
        rows=[{"date":day-dt.timedelta(days=4),"close":289.20,"adj":289.20,"open":287.22,"high":289.39,"low":286.97,"volume":1},{"date":day,"close":285.76,"adj":285.76,"open":285.30,"high":287,"low":283.04,"volume":1}]
        with patch.object(r,"verify_second",return_value=None):
            result=r.quote_reading("GOOG","GOOG",day,rows,"USD",required_double=True)
            self.assertIsNone(result["value"])
            self.assertEqual(result["source"],[])
        with patch.object(r,"verify_second",return_value=r.src("Stooq","https://stooq.com/")):
            result=r.quote_reading("GOOG","GOOG",day,rows,"USD",required_double=True)
            self.assertEqual(result["value"],285.76)
            self.assertEqual(len(result["source"]),2)
            self.assertEqual(result["change"],-1.19)
    def test_sources_must_agree_to_cent(self):
        with patch.object(r,"stooq",return_value=(290.16,r.src("Stooq","https://stooq.com"))),patch.object(r,"twelve",return_value=None),patch.object(r,"chartexchange",return_value=None):
            self.assertIsNone(r.verify_second("GOOG",dt.date(2026,12,28),285.76))
    def test_no_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"2026-12-28.json"
            r.immutable_write(p,{"date":"2026-12-28","price":285.76})
            with self.assertRaises(FileExistsError):r.immutable_write(p,{"price":290})
            self.assertEqual(json.loads(p.read_text())["price"],285.76)
    def test_real_seed_index(self):
        data=r.ROOT/"docs"/"data"
        idx=json.loads((data/"index.json").read_text())
        self.assertEqual(idx["dates"],sorted(set(idx["dates"]),reverse=True))
        for day in idx["dates"]:
            report=json.loads((data/(day+".json")).read_text())
            self.assertEqual(report["date"],day)
            r.assert_complete(report)
            for f in ["markets","breadth","stocks","sectors","liquidity","macro","news","phase","outlook","opportunities","discipline"]:self.assertIn(f,report)
            for q in report["stocks"]:
                if q["label"]=="GOOG" and q["value"] is not None:self.assertGreaterEqual(len(q["source"]),2)
    def test_missing_data_blocks_publication(self):
        d=json.loads((r.DATA/"2026-12-28.json").read_text())
        d["breadth"][0]["value"]=None
        with self.assertRaisesRegex(ValueError,"空值"):r.assert_complete(d)
        d=json.loads((r.DATA/"2026-12-28.json").read_text())
        d["stocks"][0]["source"]=[]
        with self.assertRaisesRegex(ValueError,"无有效来源"):r.assert_complete(d)
    def test_new_sources_date_validation(self):
        day=dt.date(2026,12,28)
        with patch.object(r,"read_url",return_value="<h3>NYSE: 12/28/2026</h3><td>McC OSC</td><td>154</td><td>. 031</td>"):
            self.assertEqual(r.mcclellan(day)["value"],154.031)
            with self.assertRaises(ValueError):r.mcclellan(day-dt.timedelta(days=1))
        with patch.object(r,"read_url",return_value="Futures price a 84.0% chance that the Fed raises its rate by 0.25 points to 4.25–4.50% on January 27, 2027. As of 23:31 UTC, December 28, 2026."):
            self.assertEqual(r.fedwatch_proxy(day)["value"],84.0)
            with self.assertRaises(ValueError):r.fedwatch_proxy(day-dt.timedelta(days=1))
    def test_adjustment_required(self):
        rows=[{"adj":None}]
        self.assertEqual(r.metrics(rows),{})
    def test_rsi_and_sma_known_series(self):
        start=dt.date(2025,1,1)
        rows=[{"date":start+dt.timedelta(days=i),"close":100+i,"adj":100+i,"high":101+i,"low":99+i,"volume":100} for i in range(200)]
        m=r.metrics(rows)
        self.assertEqual(m["sma20"],289.5)
        self.assertEqual(m["rsi14"],100)
        self.assertEqual(m["atr14"],2)
        self.assertEqual(m["count"],200)
if __name__=="__main__":unittest.main()
