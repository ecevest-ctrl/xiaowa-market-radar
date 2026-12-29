import datetime as dt
import json
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import bottom_scanner as b
import update_report as u

class ScannerTests(unittest.TestCase):
    def setUp(self):
        self.day=dt.date(2026,12,28)
        dates=[]; d=self.day
        while len(dates)<40:
            if u.is_session(d):dates.append(d)
            d-=dt.timedelta(days=1)
        self.dates=dates[::-1]
        self.source={"name":"test","url":"https://example.com/"}
    def scan(self,values,active=True,offset=0):
        rows=[{"date":d,"high":v+1,"low":v-1,"close":v,"adj":v} for d,v in zip(self.dates,values)]
        return b.scan("TEST",rows,self.dates[-1-offset],self.source,u.is_session,active)
    def test_watch_and_trigger(self):
        self.assertEqual(self.scan([100]*37+[85,80,86])["state"],"watch")
        turn=self.scan([100]*36+[85,80,86,100])
        self.assertEqual(turn["state"],"turn")
        self.assertTrue(turn["aboveBoth"])
        self.assertFalse(turn["maRising"])
        self.assertFalse(turn["signal"])
        values=[100]*35+[85,80,86,100,101]
        self.assertEqual(self.scan(values)["state"],"trigger")
        self.assertTrue(self.scan(values)["signal"])
        self.assertFalse(self.scan(values,False)["signal"])
        self.assertEqual(self.scan([100]*34+[85,80,86,100,101,102])["state"],"confirmed")
    def test_breach_invalidates(self):
        x=self.scan([100]*35+[85,80,86,100,75])
        self.assertEqual(x["state"],"invalidated")
        self.assertEqual(x["pattern"]["cancelReason"],"lower_low")
        self.assertFalse(x["signal"])
    def test_opposite_top_invalidates_before_trigger(self):
        x=self.scan([100]*35+[85,80,86,89,87])
        self.assertEqual(x["state"],"invalidated")
        self.assertEqual(x["pattern"]["cancelReason"],"opposite_top")
        self.assertFalse(x["signal"])
    def test_shallow_pullback_rejected(self):
        x=self.scan([100]*37+[99,98,99.5])
        self.assertEqual(x["state"],"none")
        self.assertFalse(x["lastBottom"]["qualified"])
        self.assertLess(x["lastBottom"]["drawdown"],5)
    def test_inclusion_merged_in_direction(self):
        bars=[];high=[110,105,104,107];low=[100,90,92,95];close=[105,95,100,105]
        self.assertTrue(b.append_candle(bars,0,high,low,close))
        self.assertTrue(b.append_candle(bars,1,high,low,close))
        self.assertFalse(b.append_candle(bars,2,high,low,close))
        self.assertEqual((bars[-1]["high"],bars[-1]["low"]),(104,90))
        self.assertTrue(b.append_candle(bars,3,high,low,close))
        self.assertEqual(b.fractal(bars),"bottom")
    def test_single_day_selloff_rejected_for_amd(self):
        report=json.loads((u.DATA/"2026-12-28.json").read_text())
        amd=next(x for x in report["bottomScanner"]["items"] if x["symbol"]=="AMD")
        self.assertEqual(amd["lastBottom"]["bottomDate"],"2026-12-22")
        self.assertEqual(amd["lastBottom"]["emaDownDays"],1)
        self.assertFalse(amd["lastBottom"]["qualified"])
        self.assertNotIn(amd["state"],("watch","turn","trigger"))
    def test_gate_no_lookahead(self):
        def r(day,value):return {"date":day,"breadth":[{"label":"标普500 高于 MA50","at":day,"value":value,"source":[self.source]}]}
        self.assertEqual(b.gate(self.day,[r("2026-12-28",51.5),r("2026-12-29",20)],u.is_session)["state"],"unconfirmed")
        self.assertEqual(b.gate(self.day,[r("2026-12-24",35)],u.is_session)["state"],"active")
    def test_seed_scans(self):
        for p in u.DATA.glob("????-??-??.json"):
            r=json.loads(p.read_text());b.validate(r["bottomScanner"],dt.date.fromisoformat(r["date"]),u.is_session)
            self.assertEqual(len(r["bottomScanner"]["items"]),30)
    def test_rank_deduplicates_and_rejects_stale(self):
        symbols=["GOOGL","GOOG"]+["A"+chr(65+i) for i in range(26)]+["BA","BB","BC"]
        raw="<p>Updated December 28, 2026</p><table>"+"".join(f"<tr><td>{i}</td><td>{s}</td><td>Name</td></tr>" for i,s in enumerate(symbols,1))+"</table>"
        ranked=b.rank_table(raw,self.day)
        self.assertEqual((len(ranked),ranked[0]),(30,"GOOG"))
        with self.assertRaises(ValueError):b.rank_table(raw,dt.date(2026,12,24))
