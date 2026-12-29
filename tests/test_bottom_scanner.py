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
        values=[100]*37+[85,80,86]
        self.assertEqual(self.scan(values)["state"],"watch")
        values=[100]*36+[85,80,86,100]
        self.assertEqual(self.scan(values)["state"],"trigger")
        self.assertTrue(self.scan(values)["signal"])
        self.assertFalse(self.scan(values,False)["signal"])
        self.assertEqual(self.scan([100]*35+[85,80,86,100,101])["state"],"confirmed")
    def test_breach_invalidates(self):
        self.assertEqual(self.scan([100]*35+[85,80,86,100,75])["state"],"none")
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
