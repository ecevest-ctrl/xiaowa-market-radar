"""Original daily bottom-fractal scanner. No intraday or future bars."""
import datetime as dt
import math
import re
import statistics
from html.parser import HTMLParser

RANK_URL="https://altstation.io/sp-500-stocks-ranked-by-market-cap/"
THRESHOLD=35
WINDOW=5
LOOKBACK=40

class RankTable(HTMLParser):
    def __init__(self):
        super().__init__(); self.rows=[]; self.row=None; self.cell=None; self.words=[]
    def handle_starttag(self,tag,attrs):
        if tag=="tr": self.row=[]
        if tag=="td" and self.row is not None: self.cell=[]
    def handle_data(self,data):
        self.words.append(data)
        if self.cell is not None:self.cell.append(data)
    def handle_endtag(self,tag):
        if tag=="td" and self.cell is not None:
            self.row.append("".join(self.cell).strip()); self.cell=None
        if tag=="tr" and self.row is not None:
            self.rows.append(self.row); self.row=None

def rank_table(raw,day):
    p=RankTable();p.feed(raw)
    text=" ".join(p.words)
    stamp=f"{day.strftime('%B')} {day.day}, {day.year}"
    if stamp not in text: raise ValueError("排名来源未标明目标日期")
    out=[]; seen=set(); last=0
    for row in p.rows:
        if len(row)<3 or not re.fullmatch(r"\d+",row[0]):continue
        rank=int(row[0]);symbol=row[1].strip().upper()
        if not re.fullmatch(r"[A-Z]{1,5}(?:[.-][A-Z])?",symbol):continue
        if rank!=last+1:raise ValueError("市值排名不连续")
        last=rank
        symbol={"GOOGL":"GOOG","BRK-B":"BRK.B","FOXA":"FOX","NWSA":"NWS"}.get(symbol,symbol)
        if symbol not in seen:
            seen.add(symbol);out.append(symbol)
        if len(out)==30:break
    if len(out)!=30:raise ValueError("无法确认完整市值前30")
    return out

def gate(day,reports,is_session):
    dates=[];d=day
    while len(dates)<WINDOW:
        if is_session(d):dates.append(str(d))
        d-=dt.timedelta(days=1)
    readings=[]
    for r in reports:
        if r.get("date") not in dates:continue
        for x in r.get("breadth",[]):
            if x.get("label")=="标普500 高于 MA50" and x.get("at")==r["date"] and isinstance(x.get("value"),(float,int)) and 0<=x["value"]<=100 and x.get("source"):
                readings.append({"date":r["date"],"value":x["value"],"source":x["source"]});break
    readings=sorted({r["date"]:r for r in readings}.values(),key=lambda r:r["date"],reverse=True)
    active=any(x["value"]<=THRESHOLD for x in readings)
    state="active" if active else "inactive" if len(readings)==WINDOW else "unconfirmed"
    return {"state":state,"threshold":THRESHOLD,"window":WINDOW,"readings":readings,"expectedDates":dates}

def scan(symbol,rows,day,source,is_session,active):
    rows=[r for r in rows if str(r["date"])<=str(day)][-LOOKBACK:]
    expected=[];d=day
    while len(expected)<LOOKBACK:
        if is_session(d):expected.append(str(d))
        d-=dt.timedelta(days=1)
    if [str(r["date"]) for r in rows]!=expected[::-1]:raise ValueError(symbol+" 日线不连续")
    for r in rows:
        if not all(isinstance(r.get(k),(int,float)) and math.isfinite(r[k]) and r[k]>0 for k in ("close","adj","high","low")) or not r["low"]<=r["close"]<=r["high"]:
            raise ValueError(symbol+" 日线异常")
    # Express all prior adjusted values on the report day's raw close scale.
    scale=rows[-1]["close"]/rows[-1]["adj"]
    c=[r["adj"]*scale for r in rows]
    h=[r["high"]*r["adj"]/r["close"]*scale for r in rows]
    l=[r["low"]*r["adj"]/r["close"]*scale for r in rows]
    ma=[None]*4;ema=[None]*4
    for i in range(4,len(c)):
        ma.append(statistics.mean(c[i-4:i+1]))
        ema.append(ma[-1] if i==4 else ema[-1]+(c[i]-ema[-1])/3)
    setup=None
    for i in range(6,len(c)):
        if setup:
            if i-setup["confirmIndex"]>WINDOW or l[i]<setup["low"]:
                setup=None
        m=i-1
        # Strict three consecutive bars; middle below at least one short average.
        if h[m]<min(h[m-1],h[i]) and l[m]<min(l[m-1],l[i]) and c[m]<=max(ma[m],ema[m]):
            setup={"bottomDate":str(rows[m]["date"]),"confirmDate":str(rows[i]["date"]),"confirmIndex":i,"low":l[m],"triggerDate":None}
        if setup and not setup["triggerDate"] and c[i]>max(ma[i],ema[i]):
            setup["triggerDate"]=str(rows[i]["date"])
    state="none";pattern=None
    if setup:
        state="watch" if not setup["triggerDate"] else "trigger" if setup["triggerDate"]==str(day) else "confirmed"
        pattern={k:v for k,v in setup.items() if k!="confirmIndex"};pattern["low"]=round(pattern["low"],4)
    return {"symbol":symbol,"date":str(day),"close":round(c[-1],4),"ma5":round(ma[-1],4),"ema5":round(ema[-1],4),"emaRising":ema[-1]>ema[-2],"state":state,"signal":state=="trigger" and active,"pattern":pattern,"source":source,
            "bars":[[str(r["date"]),r["high"],r["low"],r["close"],r["adj"]] for r in rows]}

def build(day,universe,rank_source,rows,sources,reports,is_session):
    if len(universe)!=30 or len(set(universe))!=30:raise ValueError("须覆盖30家不同公司")
    g=gate(day,reports,is_session)
    return {"date":str(day),"rankSource":rank_source,"gate":g,"items":[dict(scan(s,rows[s],day,sources[s],is_session,g["state"]=="active"),rank=i+1) for i,s in enumerate(universe)],"version":1}

def validate(data,day,is_session):
    if not data or data["date"]!=str(day) or len(data["items"])!=30 or len({x["symbol"] for x in data["items"]})!=30:raise ValueError("筛选非完整30只")
    if data["rankSource"]["date"]!=str(day) or not data["rankSource"]["url"].startswith("https://"):raise ValueError("排行源日期不符")
    for x in data["items"]:
        if x["date"]!=str(day) or not x["source"]["url"].startswith("https://"):raise ValueError("个股来源无效")
        rows=[dict(zip(("date","high","low","close","adj"),b)) for b in x["bars"]]
        check=scan(x["symbol"],rows,day,x["source"],is_session,data["gate"]["state"]=="active")
        if any(check[k]!=x[k] for k in ("state","signal","pattern","close","ma5","ema5","emaRising")):raise ValueError(x["symbol"]+" 计算不一致")
