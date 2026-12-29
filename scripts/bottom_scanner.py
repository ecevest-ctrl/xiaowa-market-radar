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
VERSION=2
DECLINE_LOOKBACK=10
MIN_DRAWDOWN=5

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

def append_candle(candles,i,high,low,close):
    """Merge containing/included daily ranges in the established direction.
    The first overlap uses the observed change in close to initialize.
    Returns True only when a new independent processed candle is appended.
    """
    bar={"start":i,"end":i,"high":high[i],"low":low[i],"lowIndex":i}
    if not candles:
        candles.append(bar);return True
    last=candles[-1]
    included=(bar["high"]<=last["high"] and bar["low"]>=last["low"]) or (bar["high"]>=last["high"] and bar["low"]<=last["low"])
    if not included:
        candles.append(bar);return True
    up=last["high"]>candles[-2]["high"] if len(candles)>1 else close[i]>=close[last["end"]]
    merge=max if up else min
    new_low=merge(last["low"],bar["low"])
    if new_low!=last["low"]:last["lowIndex"]=i
    last.update(high=merge(last["high"],bar["high"]),low=new_low,end=i)
    return False

def fractal(candles):
    if len(candles)<3:return None
    a,b,z=candles[-3:]
    if b["high"]<min(a["high"],z["high"]) and b["low"]<min(a["low"],z["low"]):return "bottom"
    if b["high"]>max(a["high"],z["high"]) and b["low"]>max(a["low"],z["low"]):return "top"
    return None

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
    scale=rows[-1]["close"]/rows[-1]["adj"]
    c=[r["adj"]*scale for r in rows]
    h=[r["high"]*r["adj"]/r["close"]*scale for r in rows]
    l=[r["low"]*r["adj"]/r["close"]*scale for r in rows]
    ma=[None]*4;ema=[None]*4
    for i in range(4,len(c)):
        ma.append(statistics.mean(c[i-4:i+1]))
        ema.append(ma[-1] if i==4 else ema[-1]+(c[i]-ema[-1])/3)
    date=lambda i:str(rows[i]["date"])
    setup=None;cancelled=None;checked=None;candles=[]
    for i in range(len(c)):
        # A processed candle can only be used when its third independent candle closes.
        new=append_candle(candles,i,h,l,c)
        event=fractal(candles) if new else None
        if setup:
            reason=None
            if i-setup["confirmIndex"]>WINDOW:reason="expired"
            elif l[i]<setup["low"]:reason="lower_low"
            elif event=="top" and not setup["triggerDate"]:reason="opposite_top"
            if reason:
                cancelled={**setup,"cancelDate":date(i),"cancelIndex":i,"cancelReason":reason}
                setup=None
        if event=="bottom":
            mid=candles[-2];m=mid["end"]
            if mid["start"]>=DECLINE_LOOKBACK and m>=7:
                peak=max(h[mid["start"]-DECLINE_LOOKBACK:mid["start"]])
                drawdown=(1-mid["low"]/peak)*100
                falling=sum(ema[j]<ema[j-1] for j in range(m-2,m+1))
                below=c[m]<min(ma[m],ema[m])
                qualifies=drawdown>=MIN_DRAWDOWN and falling>=2 and below
                checked={"date":date(i),"bottomDate":date(mid["lowIndex"]),"drawdown":round(drawdown,2),"emaDownDays":falling,"belowBoth":below,"qualified":qualifies}
                if qualifies:
                    setup={"bottomDate":date(mid["lowIndex"]),"confirmDate":date(i),"confirmIndex":i,"low":mid["low"],"drawdown":round(drawdown,2),"emaDownDays":falling,"breakDate":None,"triggerDate":None}
                    cancelled=None
        if setup and not setup["triggerDate"]:
            above=c[i]>max(ma[i],ema[i])
            if above and not setup["breakDate"]:setup["breakDate"]=date(i)
            # Price crossing EMA implies positive EMA slope on that day; also require
            # MA5 to rise, so a short rebound against a still-falling MA5 stays pending.
            if above and ma[i]>ma[i-1] and ema[i]>ema[i-1]:
                setup["triggerDate"]=date(i)
    above=c[-1]>max(ma[-1],ema[-1])
    ma_up=ma[-1]>ma[-2];ema_up=ema[-1]>ema[-2]
    state="none";pattern=None
    if setup:
        state=("turn" if above else "watch") if not setup["triggerDate"] else "trigger" if setup["triggerDate"]==str(day) else "confirmed"
        pattern={k:v for k,v in setup.items() if k!="confirmIndex"}
    elif cancelled and len(c)-1-cancelled["cancelIndex"]<=WINDOW:
        state="invalidated";pattern={k:v for k,v in cancelled.items() if k not in ("confirmIndex","cancelIndex")}
    if pattern:pattern["low"]=round(pattern["low"],4)
    return {"symbol":symbol,"date":str(day),"close":round(c[-1],4),"ma5":round(ma[-1],4),"ema5":round(ema[-1],4),"maRising":ma_up,"emaRising":ema_up,"aboveBoth":above,"state":state,"signal":state=="trigger" and active,"pattern":pattern,"lastBottom":checked,"source":source,
            "bars":[[str(r["date"]),r["high"],r["low"],r["close"],r["adj"]] for r in rows]}

def build(day,universe,rank_source,rows,sources,reports,is_session):
    if len(universe)!=30 or len(set(universe))!=30:raise ValueError("须覆盖30家不同公司")
    g=gate(day,reports,is_session)
    return {"date":str(day),"rankSource":rank_source,"gate":g,"items":[dict(scan(s,rows[s],day,sources[s],is_session,g["state"]=="active"),rank=i+1) for i,s in enumerate(universe)],"version":VERSION}

def validate(data,day,is_session):
    if not data or data.get("version")!=VERSION or data["date"]!=str(day) or len(data["items"])!=30 or len({x["symbol"] for x in data["items"]})!=30:raise ValueError("筛选非完整30只")
    if data["rankSource"]["date"]!=str(day) or not data["rankSource"]["url"].startswith("https://"):raise ValueError("排行源日期不符")
    for x in data["items"]:
        if x["date"]!=str(day) or not x["source"]["url"].startswith("https://"):raise ValueError("个股来源无效")
        rows=[dict(zip(("date","high","low","close","adj"),b)) for b in x["bars"]]
        check=scan(x["symbol"],rows,day,x["source"],is_session,data["gate"]["state"]=="active")
        if any(check[k]!=x[k] for k in ("state","signal","pattern","lastBottom","close","ma5","ema5","maRising","emaRising","aboveBoth")):raise ValueError(x["symbol"]+" 计算不一致")
