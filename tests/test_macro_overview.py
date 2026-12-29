import datetime as dt
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import macro_overview as m
from update_report import strip_html

DAY=dt.date(2026,12,28)
class MacroTests(unittest.TestCase):
    def test_fed_fraction_and_next_meeting(self):
        pages={m.FED_CAL:'2026 FOMC Meetings December 8-9 <a href="/newsevents/pressreleases/monetary20261209a.htm">statement</a> 2027 FOMC Meetings January 26-27 March 16-17*',
        "https://www.federalreserve.gov/newsevents/pressreleases/monetary20261209a.htm":"The Committee decided to raise the target range for the federal funds rate by 1/4 percentage point to 4 to 4-1/4 percent."}
        f=m.fed(DAY,pages.__getitem__,strip_html)
        self.assertEqual((f["low"],f["high"],f["changeBp"]),(4,4.25,25))
        self.assertEqual(f["nextAt"],"2027-01-27T14:00:00-05:00")
    def test_cpi(self):
        pages={m.CPI_CAL:"November 2026 Dec. 10, 2026 08:30 AM December 2026 Jan. 13, 2027 08:30 AM",
        "https://www.bls.gov/news.release/archives/cpi_12102026.htm":"December 10, 2026 CONSUMER PRICE INDEX - NOVEMBER 2026 The Consumer Price Index for All Urban Consumers (CPI-U) decreased 0.1 percent. Over the last 12 months, the all items index increased 3.7 percent. The index for all items less food and energy rose 0.2 percent. The all items less food and energy index rose 2.9 percent."}
        f=m.cpi(DAY,pages.__getitem__,strip_html)
        self.assertEqual((f["headlineMoM"],f["headlineYoY"],f["coreMoM"],f["coreYoY"]),(-.1,3.7,.2,2.9))
        self.assertEqual(f["nextAt"],"2027-01-13T08:30:00-05:00")
    def test_pce(self):
        pages={m.PCE_CAL:"Current release: December 23, 2026 Next release: January 28, 2027",
        "https://www.bea.gov/news/2026/personal-income-and-outlays-november-2026":"Personal Income and Outlays, November 2026 From the preceding month, the PCE price index for November increased 0.1 percent. Excluding food and energy, the PCE price index increased 0.2 percent. From the same month one year ago, the PCE price index for November increased 3.8 percent. Excluding food and energy, the PCE price index increased 3.4 percent."}
        f=m.pce(DAY,pages.__getitem__,strip_html)
        self.assertEqual((f["headlineMoM"],f["headlineYoY"],f["coreMoM"],f["coreYoY"]),(.1,3.8,.2,3.4))
        self.assertEqual(f["nextAt"],"2027-01-28T08:30:00-05:00")
    def test_previous_only_until_due(self):
        old={k:{"nextAt":"2027-01-13T08:30:00-05:00","checkedDate":"2026-12-28"} for k in ("cpi","pce","fed")}
        def broken(url):raise OSError("source unavailable")
        self.assertEqual(m.collect(DAY,old,broken,strip_html),old)
        with self.assertRaises(ValueError):m.collect(dt.date(2027,1,13),old,broken,strip_html)
