#!/usr/bin/env python3
"""Collect US closing data, save immutable daily JSON reports, and rebuild index."""
from __future__ import annotations
import argparse, calendar, csv, datetime as dt, html, io, json, math, os, re, statistics, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlencode, quote
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from zoneinfo import ZoneInfo
import xml.etree.ElementTree as ET
import macro_overview
import sector_trends
import bottom_scanner

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/"docs"/"data"
NY=ZoneInfo("America/New_York")
UTC=dt.timezone.utc
UA="Mozilla/5.0 (compatible; MarketRadar/1.0; public daily closing report)"
MARKETS={"^GSPC":"标普500","^IXIC":"纳斯达克综合","^NDX":"纳指100","^DJI":"道琼斯","^RUT":"罗素2000","^VIX":"VIX","^TNX":"10年美债","^SOX":"费城半导体指数"}
STOCKS=["GOOG","MSFT","AMZN","NVDA","AVGO","META","AAPL"]
SECTORS={"XLC":"通信服务","XLE":"能源","XLI":"工业","XLK":"信息技术","XLF":"金融","XLY":"可选消费","XLP":"必需消费","XLV":"医疗","XLB":"原材料","XLU":"公用事业","XLRE":"房地产"}
STYLE={"IWF":"成长","IWD":"价值","RSP":"等权","SPY":"市值加权","IWM":"小盘"}
BREADTH=["标普500 高于 MA50","标普500 高于 MA200","标普500 高于 MA20","纳指100 高于 MA50","纳指100 高于 MA20","McClellan Oscillator","CNN 恐慌贪婪指数"]
WARNINGS=[]
def warn(label,err):
    message=f"{label}: {str(err)[:180]}"; WARNINGS.append(message); print(message,file=sys.stderr)
def valid(n): return isinstance(n,(int,float)) and not isinstance(n,bool) and math.isfinite(n)
def rounded(n,places=4): return round(n,places) if valid(n) else None
def src(name,url): return {"name":name,"url":url}
def reading(label,value,day,sources=(),change=None,unit="",detail=""):
    return {"label":label,"value":rounded(value),"unit":unit,"change":rounded(change,2),"at":str(day),"source":list(sources),"detail":detail}
def missing(label,day,note="未取得可核实数据"): return reading(label,None,day,detail=note)
def read_url(url,timeout=16,headers=None):
    req=Request(url,headers={"User-Agent":UA,"Accept":"application/json,text/html,text/csv,application/xml,*/*",**(headers or {})})
    for i in range(2):
        try:
            with urlopen(req,timeout=timeout) as r:
                content=r.read(8_000_001)
                if len(content)>8_000_000: raise ValueError("源响应过大")
                return content.decode("utf-8","replace")
        except (URLError,TimeoutError) as exc:
            if i or (isinstance(exc,HTTPError) and exc.code not in (408,429,500,502,503,504)):raise
            time.sleep(1.5)
def fetch_json(url): return json.loads(read_url(url))
def attempt(name,fn,default=None):
    try:return fn()
    except Exception as exc:warn(name,exc);return default
def pct(a,b):return (a/b-1)*100 if valid(a) and valid(b) and b else None
def nth_weekday(y,m,weekday,n):
    first=dt.date(y,m,1); return first+dt.timedelta(days=(weekday-first.weekday())%7+(n-1)*7)
def last_weekday(y,m,weekday):
    last=dt.date(y,m,calendar.monthrange(y,m)[1]);return last-dt.timedelta(days=(last.weekday()-weekday)%7)
def observed(day):
    if day.weekday()==5:return day-dt.timedelta(days=1)
    if day.weekday()==6:return day+dt.timedelta(days=1)
    return day
def easter(y):
    a=y%19;b=y//100;c=y%100;d=b//4;e=b%4;f=(b+8)//25;g=(b-f+1)//3;h=(19*a+b-d-g+15)%30;i=c//4;k=c%4;l=(32+2*e+2*i-h-k)%7;m=(a+11*h+22*l)//451
    x=h+l-7*m+114;return dt.date(y,x//31,x%31+1)
def holidays(y):
    jan=dt.date(y,1,1);new_year=jan+dt.timedelta(days=1) if jan.weekday()==6 else jan
    return {new_year,nth_weekday(y,1,0,3),nth_weekday(y,2,0,3),easter(y)-dt.timedelta(days=2),last_weekday(y,5,0),observed(dt.date(y,6,19)),observed(dt.date(y,7,4)),nth_weekday(y,9,0,1),nth_weekday(y,11,3,4),observed(dt.date(y,12,25))}
def is_session(day): return day.weekday()<5 and day not in holidays(day.year)
def close_hour(day):
    # These ordinary shortened sessions are supported; unexpected changes fail closed.
    if day==nth_weekday(day.year,11,3,4)+dt.timedelta(days=1) or (day.month,day.day) in [(12,24),(7,3)]:return 13
    return 16
def latest_completed(now):
    local=now.astimezone(NY);d=local.date()
    if local.time()<dt.time(16,20):d-=dt.timedelta(days=1)
    while not is_session(d):d-=dt.timedelta(days=1)
    return d
def yahoo(symbol,day):
    for host in ("query1","query2"):
        try:return yahoo_host(symbol,day,host)
        except Exception as exc:
            if host=="query2":raise
            warn("Yahoo 第一接口 "+symbol,exc)
def yahoo_host(symbol,day,host):
    # Raw OHLC close is the displayed quote. Adjusted series is for indicators only.
    query=urlencode({"interval":"1d","range":"2y","includePrePost":"false"})
    url="https://"+host+".finance.yahoo.com/v8/finance/chart/"+quote(symbol,safe="")+"?"+query
    result=fetch_json(url)["chart"]["result"][0]
    meta=result["meta"];timestamps=result["timestamp"];q=result["indicators"]["quote"][0]
    adj=result["indicators"].get("adjclose",[{}])[0].get("adjclose",[])
    market_ts=meta.get("regularMarketTime")
    if not valid(market_ts):raise ValueError("无最近常规交易时间")
    market_dt=dt.datetime.fromtimestamp(market_ts,UTC).astimezone(NY)
    if market_dt.date()<day:raise ValueError("源行情仍停留在 "+str(market_dt.date()))
    if market_dt.date()==day and market_dt.time()<dt.time(close_hour(day),0):raise ValueError("同日行情时间早于收盘")
    rows=[]
    for i,ts in enumerate(timestamps):
        # Yahoo equity bars are exchange-opening timestamps. UTC midnight bars may represent dates directly.
        stamp=dt.datetime.fromtimestamp(ts,UTC)
        d=stamp.date() if stamp.hour==stamp.minute==0 else stamp.astimezone(NY).date()
        if d>day:continue
        c=q["close"][i];h=q["high"][i];l=q["low"][i];o=q["open"][i]
        if not all(valid(x) for x in (c,h,l,o)) or c<=0 or h<l or not l<=c<=h:continue
        a=adj[i] if i<len(adj) and valid(adj[i]) and adj[i]>0 else None
        volume=q.get("volume",[]);v=volume[i] if i<len(volume) and valid(volume[i]) else None
        rows.append({"date":d,"close":c,"high":h,"low":l,"open":o,"adj":a,"volume":v})
    rows.sort(key=lambda x:x["date"])
    if len(rows)<2 or rows[-1]["date"]!=day:raise ValueError("没有目标日期的有效收盘日线")
    if market_dt.date()==day and valid(meta.get("regularMarketPrice")) and abs(meta["regularMarketPrice"]-rows[-1]["close"])>max(.035,rows[-1]["close"]*.00003):raise ValueError("最新报价与日线收盘不一致")
    return rows
def ema_series(vals,n):
    if len(vals)<n:return []
    e=statistics.mean(vals[:n]);result=[e];k=2/(n+1)
    for x in vals[n:]:e+=k*(x-e);result.append(e)
    return result
def mean_tail(vals,n):return statistics.mean(vals[-n:]) if len(vals)>=n else None
def ema(vals,n):
    s=ema_series(vals,n);return s[-1] if s else None
def metrics(rows):
    if not all(valid(r["adj"]) for r in rows):return {}
    v=[r["adj"] for r in rows];n=len(v);delta=[b-a for a,b in zip(v,v[1:])]
    m={"sma20":mean_tail(v,20),"sma50":mean_tail(v,50),"sma200":mean_tail(v,200),"ema8":ema(v,8),"ema144":ema(v,144),"ema169":ema(v,169),"week":pct(v[-1],v[-6]) if n>=6 else None,"month":pct(v[-1],v[-22]) if n>=22 else None,"count":n,"asof":str(rows[-1]["date"]),"adjusted":True}
    streak=0;sign=1 if delta[-1]>0 else -1 if delta[-1]<0 else 0
    for x in reversed(delta):
        if (1 if x>0 else -1 if x<0 else 0)!=sign or not sign:break
        streak+=sign
    m["streak"]=streak
    if len(delta)>=14:
        u=statistics.mean(max(x,0) for x in delta[:14]);d=statistics.mean(max(-x,0) for x in delta[:14])
        for x in delta[14:]:u=(u*13+max(x,0))/14;d=(d*13+max(-x,0))/14
        m["rsi14"]=100 if d==0 and u>0 else 50 if d==0 else 100-100/(1+u/d)
    adjusted_high=[r["high"]*r["adj"]/r["close"] for r in rows];adjusted_low=[r["low"]*r["adj"]/r["close"] for r in rows]
    tr=[max(adjusted_high[i]-adjusted_low[i],abs(adjusted_high[i]-v[i-1]),abs(adjusted_low[i]-v[i-1])) for i in range(1,n)]
    if len(tr)>=14:
        atr=statistics.mean(tr[:14])
        for x in tr[14:]:atr=(atr*13+x)/14
        m["atr14"]=atr
    s12=ema_series(v,12);s26=ema_series(v,26)
    if s26:
        mac=[s12[i+14]-z for i,z in enumerate(s26)];m["macd"]=mac[-1];m["signal"]=ema(mac,9)
    if n>=21:m["support"]=min(adjusted_low[-21:-1]);m["resistance"]=max(adjusted_high[-21:-1])
    if n>=60:m["drawdown"]=pct(v[-1],max(v[-60:]))
    return m
def ysource(symbol):return src("Yahoo Finance","https://finance.yahoo.com/quote/"+quote(symbol,safe="")+"/history/")
def stooq(symbol,day):
    value={"^GSPC":"^spx","^IXIC":"^ndq","^DJI":"^dji"}.get(symbol,symbol.lower()+".us")
    d=day.strftime("%Y%m%d")
    url="https://stooq.com/q/d/l/?"+urlencode({"s":value,"i":"d","d1":d,"d2":d})
    parsed=list(csv.DictReader(io.StringIO(read_url(url))))
    row=next((r for r in parsed if r.get("Date")==str(day)),None)
    if row is None:raise ValueError("没有目标日期")
    close=float(row["Close"])
    return close,src("Stooq","https://stooq.com/q/?s="+quote(value,safe=""))
def twelve(symbol,day):
    key=os.environ.get("TWELVE_DATA_API_KEY")
    if not key:return None
    url="https://api.twelvedata.com/time_series?"+urlencode({"symbol":symbol,"interval":"1day","outputsize":8,"apikey":key})
    try:
        result=fetch_json(url)
        row=next((z for z in result.get("values",[]) if z.get("datetime")==str(day)),None)
        if row is None:return None
        return float(row["close"]),src("Twelve Data","https://twelvedata.com/markets")
    except Exception:
        # URL may contain secrets; never log it.
        return None
def chartexchange(symbol,day):
    url="https://chartexchange.com/symbol/nasdaq-"+symbol.lower()+"/historical/"
    for tr in re.findall(r"<tr\b[^>]*>(.*?)</tr>",read_url(url),re.I|re.S):
        cells=[strip_html(x) for x in re.findall(r"<td\b[^>]*>(.*?)</td>",tr,re.I|re.S)]
        if len(cells)>=5 and cells[0]==str(day):
            return float(cells[4].replace(",","")),src("ChartExchange",url)
    raise ValueError("无目标交易日收盘")
def verify_second(symbol,day,value):
    secondary=attempt("独立价格核对 "+symbol,lambda:stooq(symbol,day))
    if secondary and abs(secondary[0]-value)<=.011:return secondary[1]
    if symbol in STOCKS:
        secondary=attempt("ChartExchange "+symbol,lambda:chartexchange(symbol,day))
        if secondary and abs(secondary[0]-value)<=.011:return secondary[1]
        secondary=twelve(symbol,day)
        if secondary and abs(secondary[0]-value)<=.011:return secondary[1]
    return None
def quote_reading(symbol,label,day,rows,unit="",required_double=False,check=False):
    if not rows:return missing(label,day)
    last,prior=rows[-1],rows[-2];price=last["close"];sources=[ysource(symbol)]
    if required_double or check:
        verified=verify_second(symbol,day,price)
        if verified:sources.append(verified)
        elif required_double:return missing(label,day,"未通过第二独立来源的同日收盘价核对，不展示该价格")
    met=metrics(rows);details=[]
    if len(sources)==1:details.append("未完成双源核对")
    if met.get("week") is not None:details.append(f"5日 {met['week']:+.2f}%")
    if symbol in SECTORS and met.get("ema8") is not None:details.append("站上EMA8" if last["adj"]>met["ema8"] else "低于EMA8")
    if symbol in STOCKS:details.append(f"开盘 {last['open']:.2f} · 最高 {last['high']:.2f} · 最低 {last['low']:.2f}")
    return reading(label,price,day,sources,pct(price,prior["close"]),unit,"；".join(details))
def strip_html(s):
    s=re.sub(r"<(script|style)\b[^>]*>.*?</\1>"," ",s,flags=re.I|re.S);s=re.sub(r"<[^>]+>"," ",s);return re.sub(r"\s+"," ",html.unescape(s)).strip()
def watchtower(day):
    url="https://watchtowerterminal.com/market-breadth/";text=strip_html(read_url(url))
    raw=re.search(r"At the close of (\d{1,2} [A-Za-z]+ \d{4})",text,re.I)
    if not raw or dt.datetime.strptime(raw[1],"%d %B %Y").date()!=day:raise ValueError("没有与目标交易日一致的宽度日期")
    a=re.search(r"S&P 500\s*(\d+) members\s*([\d.]+)%\s*([\d.]+)%\s*([\d.]+)%\s*(\d+)\s*/\s*(\d+)",text,re.I)
    b=re.search(r"Nasdaq 100\s*\d+ members\s*([\d.]+)%\s*([\d.]+)%",text,re.I)
    if not a:raise ValueError("没有S&P成分股表")
    total,s20,s50,s200,adv,dec=map(float,a.groups())
    if not 490<=total<=510 or adv+dec>total or any(not 0<=x<=100 for x in [s20,s50,s200]):raise ValueError("宽度数值不合理")
    source=[src("WatchTower · 收盘宽度",url)]
    results=[reading(BREADTH[0],s50,day,source,unit="%"),reading(BREADTH[1],s200,day,source,unit="%"),reading(BREADTH[2],s20,day,source,unit="%")]
    if b:
        nd20,nd50=map(float,b.groups())
        results.extend([reading(BREADTH[3],nd50,day,source,unit="%"),reading(BREADTH[4],nd20,day,source,unit="%")])
    else:results.extend(missing(x,day) for x in BREADTH[3:5])
    results.extend([reading("标普500上涨家数",adv,day,source),reading("标普500下跌家数",dec,day,source)])
    return results
def mcclellan(day):
    url="https://www.mcoscillator.com/market_breadth_data/"
    text=strip_html(read_url(url))
    date=re.search(r"NYSE:\s*(\d{1,2}/\d{1,2}/\d{4})",text,re.I)
    value=re.search(r"(?<!PRIOR )\bMcC\s+OSC\s+(-?[\d,]+)\s*\.\s*(\d{1,3})",text,re.I)
    if not date or dt.datetime.strptime(date[1],"%m/%d/%Y").date()!=day or not value:raise ValueError("NYSE 宽度日期或读数不匹配")
    return reading(BREADTH[5],float(value[1].replace(",","")+"."+value[2]),day,[src("McClellan Financial Publications · NYSE Issues",url)])
def fedwatch_proxy(day):
    url="https://kairotick.com/markets/fed-rate-probability.html"
    text=strip_html(read_url(url))
    stamp=re.search(r"As of (\d{1,2}:\d{2}) UTC, ([A-Za-z]+ \d{1,2}, \d{4})",text)
    odds=re.search(r"Futures price a ([\d.]+)% chance that the Fed (.+?)(?<=\d{4})\.",text)
    if not stamp or not odds:raise ValueError("未取得带日期的期货概率")
    at=dt.datetime.strptime(stamp[2]+" "+stamp[1],"%B %d, %Y %H:%M").replace(tzinfo=UTC)
    v=float(odds[1])
    if at.astimezone(NY).date()!=day or not 0<=v<=100:raise ValueError("概率日期或读数不匹配")
    return reading("下次 FOMC 最可能决策概率（联邦基金期货）",v,day,[src("Kairotick · 30日联邦基金期货",url)],unit="%",detail=odds[2]+"；"+at.isoformat()+"；简化 FedWatch 方法，非 CME 官方概率")
def breadth_app(day):
    url="https://breadth.app/breadth/sp500";text=strip_html(read_url(url))
    md=re.search(r"Delayed\s*[—–-]\s*([A-Za-z]+\s+\d+)(?:,?\s+(\d{4}))?\s+close",text,re.I)
    val=re.search(r"([\d.]+)%\s*above\s*20-SMA",text,re.I)
    if not md or not val:raise ValueError("未读取到有日期的详情指标")
    observed_day=dt.datetime.strptime(md[1]+" "+(md[2] or str(day.year)),"%b %d %Y").date() if len(md[1].split()[0])==3 else dt.datetime.strptime(md[1]+" "+(md[2] or str(day.year)),"%B %d %Y").date()
    if observed_day!=day:raise ValueError("日期不匹配")
    number=float(val[1])
    if not 0<=number<=100:raise ValueError("宽度超出范围")
    return reading("Breadth.app 详情 MA20（替代口径）",number,day,[src("Breadth.app 公开详情",url)],unit="%",detail="股票等权；不等于首页原始仪表盘，也不是11行业等权B")
def fear(day):
    data=fetch_json("https://production.dataviz.cnn.io/index/fearandgreed/graphdata")
    for x in reversed(data.get("fear_and_greed_historical",{}).get("data",[])):
        stamp=x.get("x");value=x.get("y")
        if valid(stamp) and valid(value) and dt.datetime.fromtimestamp(stamp/1000,UTC).date()==day and 0<=value<=100:
            return reading(BREADTH[6],value,day,[src("CNN Fear & Greed","https://www.cnn.com/markets/fear-and-greed")],unit="/100")
    f=data.get("fear_and_greed",{});stamp=f.get("timestamp")
    if stamp and dt.datetime.fromisoformat(stamp.replace("Z","+00:00")).astimezone(NY).date()==day and valid(f.get("score")):
        return reading(BREADTH[6],f["score"],day,[src("CNN Fear & Greed","https://www.cnn.com/markets/fear-and-greed")],unit="/100")
    raise ValueError("未取得同期读数")
def fred(series,day):
    url="https://fred.stlouisfed.org/graph/fredgraph.csv?"+urlencode({"id":series,"cosd":str(day-dt.timedelta(days=100)),"coed":str(day)})
    vals={}
    for r in csv.DictReader(io.StringIO(read_url(url))):
        d=r.get("observation_date") or r.get("DATE");v=r.get(series)
        if d and v and v!=".":
            try:
                n=float(v)
                if math.isfinite(n) and dt.date.fromisoformat(d)<=day:vals[dt.date.fromisoformat(d)]=n
            except ValueError:pass
    if not vals:raise ValueError("无有效观察值")
    return vals
def liquidity(day):
    with ThreadPoolExecutor(max_workers=3) as pool:
        a,t,r=pool.map(lambda k:attempt("FRED "+k,lambda:fred(k,day),{}),["WALCL","WDTGAL","RRPONTSYD"])
    dates=sorted(set(a)&set(t)&set(r),reverse=True)
    names=["美联储总资产","财政部TGA","隔夜逆回购","净流动性代理"]
    if not dates:return [missing(n,day) for n in names]
    d=dates[0];net=lambda z:a[z]/1000-t[z]/1000-r[z];values=[a[d]/1000,t[d]/1000,r[d],net(d)]
    fsource=[src("FRED "+s,"https://fred.stlouisfed.org/series/"+s) for s in ["WALCL","WDTGAL","RRPONTSYD"]]
    out=[reading(n,v,d,[fsource[i]] if i<3 else fsource,unit=" 十亿美元",detail="周三同日口径") for i,(n,v) in enumerate(zip(names,values))]
    out[-1]["verification"]="derived"
    if len(dates)>1:out[-1]["detail"]+=f"；较 {dates[1]} {net(d)-net(dates[1]):+.3f} 十亿美元"
    return out
def rss(url,name):
    root=ET.fromstring(read_url(url));result=[]
    from email.utils import parsedate_to_datetime
    for item in root.findall(".//item"):
        title=item.findtext("title","").strip();link=item.findtext("link","").strip();date=item.findtext("pubDate","").strip()
        if not title or not link.startswith("https://") or not date:continue
        try:stamp=parsedate_to_datetime(date).astimezone(UTC)
        except Exception:continue
        result.append((stamp,title,link,name))
    return result
FED_RSS="https://www.federalreserve.gov/feeds/press_monetary.xml"
def macro(day,previous,fed_items):
    out=[]
    statement=next((z for z in fed_items if z[0].astimezone(NY).date()<=day and "fomc statement" in z[1].lower() and "federalreserve.gov/newsevents/pressreleases/monetary" in z[2]),None)
    if statement:
        stamp,title,url,_=statement
        text=attempt("FOMC声明",lambda:strip_html(read_url(url)),"")
        rate=re.search(r"target range for the federal funds rate[^.]{0,160}?(?:at|to)\s+([\d.]+)\s*(?:to|[–-])\s*([\d.]+)\s*percent",text,re.I)
        if rate:
            lower,upper=map(float,rate.groups())
            if 0<=lower<upper<=20:
                action="加息" if "decided to raise" in text.lower() else "降息" if "decided to lower" in text.lower() else "维持/见声明"
                out=[reading("联邦基金目标利率下限",lower,stamp.date(),[src("Federal Reserve · 声明",url)],unit="%",detail=action),reading("联邦基金目标利率上限",upper,stamp.date(),[src("Federal Reserve · 声明",url)],unit="%")]
    if not out:
        out=[dict(r,detail=(r.get("detail","")+"；沿用上一期已知政策日期，本期未重新核实").strip("；")) for r in previous.get("macro",[]) if r["label"].startswith("联邦基金") and r.get("value") is not None and r.get("at","9999")<=str(day)]
    if not out:out=[missing("联邦基金目标利率",day)]
    # SEP is updated only if official release can be parsed; otherwise dated previous values.
    def sep():
        cal=read_url("https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm")
        candidates=sorted({x for x in re.findall(r"fomcprojtabl(\d{8})\.htm",cal) if x<=day.strftime("%Y%m%d")},reverse=True)
        if not candidates:raise ValueError("无日期化SEP")
        rel=candidates[0];url="https://www.federalreserve.gov/monetarypolicy/fomcprojtabl"+rel+".htm";text=read_url(url)
        rows=[list(map(strip_html,re.findall(r"<t[dh]\b[^>]*>(.*?)</t[dh]>",tr,flags=re.I|re.S))) for tr in re.findall(r"<tr\b[^>]*>(.*?)</tr>",text,flags=re.I|re.S)]
        for i,r in enumerate(rows):
            if r and r[0].lower().startswith("federal funds rate") and len(r)>=6 and all(re.fullmatch(r"\d+(?:\.\d+)?",x) for x in r[1:6]):
                vals=list(map(float,r[1:6]));date=dt.datetime.strptime(rel,"%Y%m%d").date();labels=[str(date.year+k) for k in range(4)]+["长期"];prev=rows[i+1][1:6] if i+1<len(rows) else []
                return [reading(y+"年末利率预期中位数" if y!="长期" else "长期利率预期中位数",v,date,[src("Federal Reserve · SEP",url)],unit="%",detail="与上版相比 "+prev[j]+"%" if len(prev)==5 and re.fullmatch(r"\d+(?:\.\d+)?",prev[j]) else "SEP预测，非承诺") for j,(y,v) in enumerate(zip(labels,vals))]
        raise ValueError("SEP表1解析失败")
    dots=attempt("SEP点阵图",sep)
    if not dots:dots=[dict(r,detail=(r.get("detail","")+"；沿用已知SEP，未取得新版").strip("；")) for r in previous.get("macro",[]) if "利率预期中位数" in r["label"] and r.get("value") is not None and r.get("at","9999")<=str(day)]
    out+=dots or [missing("SEP点阵图",day)]
    for k,label in [("DGS2","2年美债"),("DGS10","10年美债")]:
        v=attempt("FRED "+k,lambda:fred(k,day),{})
        if v:
            d=max(v);prior=sorted(v)[-2] if len(v)>1 else None;out.append(reading(label,v[d],d,[src("FRED "+k,"https://fred.stlouisfed.org/series/"+k)],unit="%",detail=f"较 {prior} {v[d]-v[prior]:+.3f} 个百分点" if prior else "最近观察日"))
        else:out.append(missing(label,day))
    out.append(attempt("联邦基金期货市场定价",lambda:fedwatch_proxy(day),missing("下次 FOMC 市场定价概率",day)))
    return out
def phase(m,breadth,vix,price):
    if not m or not all(valid(m.get(k)) for k in ("sma20","sma50","rsi14")) or not valid(price):return -1,"数据不足，无法确定市场阶段。"
    b=breadth;up=price>m["sma20"];above=price>m["sma50"];rsi=m["rsi14"];week=m.get("week");streak=m.get("streak",0)
    if rsi>=75 and above and (b is None or b>=65):return 5,"RSI较高且价格高于MA50，情绪过热观察。"
    if above and up and valid(m.get("macd")) and valid(m.get("signal")) and m["macd"]>m["signal"] and valid(b) and b>=55:return 4,"价格站上MA20/50、MACD为正向结构、宽度≥55%，趋势确认观察。"
    if streak<0 and valid(week) and week>0 and up:return 3,"短线回落但近5日上涨且价格在MA20之上，二次回踩观察。"
    if streak>=2 and valid(week) and week>0:return 2,"连续上涨且近5日收益为正，快速反弹观察。"
    if rsi<=30 and valid(b) and b<35 and valid(vix) and vix>=24:return 0,"RSI、宽度及VIX共同提示恐慌抛售。"
    if rsi<45 or (not up and not above):return 1,"均线结构偏弱，底部衰竭仅为待确认假设。"
    return -1,"指标混合，不强制归类。"
def immutable_write(path,obj):
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.exists():raise FileExistsError(str(path))
    temp=path.with_suffix(".tmp");temp.write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+"\n",encoding="utf-8");temp.replace(path)
def index_data():
    dates=sorted([p.stem for p in DATA.glob("????-??-??.json") if re.fullmatch(r"\d{4}-\d{2}-\d{2}",p.stem)],reverse=True)
    old=DATA/"index.json";existing=json.loads(old.read_text()) if old.exists() else {}
    if existing.get("dates")==dates:return
    tmp=old.with_suffix(".tmp");tmp.write_text(json.dumps({"dates":dates,"updatedAt":dt.datetime.now(UTC).isoformat()},indent=2)+"\n",encoding="utf-8");tmp.replace(old)
def prior_report(day):
    p=next(iter(sorted((x for x in DATA.glob("????-??-??.json") if x.stem<str(day)),reverse=True)),None)
    return json.loads(p.read_text()) if p else {}
def create_report(day):
    # A validated SPX close is mandatory; without it, do not create a fake daily file.
    sp=yahoo("^GSPC",day)
    keys=[k for k in [*MARKETS,*STOCKS,*SECTORS,*STYLE] if k!="^GSPC"]
    with ThreadPoolExecutor(max_workers=5) as pool:
        values=list(pool.map(lambda k:attempt(k,lambda:yahoo(k,day)),keys))
    quotes={"^GSPC":sp,**dict(zip(keys,values))}
    markets=[quote_reading(k,n,day,quotes[k],unit="%" if k=="^TNX" else "",check=k in ("^GSPC","^IXIC","^DJI")) for k,n in MARKETS.items()]
    stocks=[quote_reading(k,k,day,quotes[k],unit="USD",required_double=k=="GOOG",check=k!="GOOG") for k in STOCKS]
    sectors=[quote_reading(k,k+" "+label,day,quotes[k]) for k,label in SECTORS.items()]+[quote_reading(k,k+" "+label,day,quotes[k]) for k,label in STYLE.items()]
    trends=sector_trends.build(day,quotes,SECTORS,ysource,is_session)
    breadth=attempt("WatchTower",lambda:watchtower(day),[missing(x,day) for x in BREADTH[:5]])
    breadth.append(attempt("McClellan",lambda:mcclellan(day),missing(BREADTH[5],day)))
    detail=attempt("Breadth.app",lambda:breadth_app(day))
    if detail:breadth.append(detail)
    breadth.append(attempt("CNN Fear & Greed",lambda:fear(day),missing(BREADTH[6],day)))
    b=next((r["value"] for r in breadth if r["label"]==BREADTH[0]),None)
    spm=metrics(sp);vix=next((x["value"] for x in markets if x["label"]=="VIX"),None);phase_idx,phase_text=phase(spm,b,vix,sp[-1]["adj"])
    previous=prior_report(day)
    universe=bottom_scanner.rank_table(read_url(bottom_scanner.RANK_URL),day)
    ticker=lambda s:s.replace(".","-")
    with ThreadPoolExecutor(max_workers=5) as pool:
        scan_rows=dict(zip(universe,pool.map(lambda s:quotes.get(ticker(s)) or yahoo(ticker(s),day),universe)))
    prior=[json.loads(p.read_text()) for p in sorted(DATA.glob("????-??-??.json"),reverse=True) if p.stem<str(day)][:4]
    scanner=bottom_scanner.build(day,universe,{"name":"Altstation 市值排名","url":bottom_scanner.RANK_URL,"date":str(day)},scan_rows,{s:ysource(ticker(s)) for s in universe},[{"date":str(day),"breadth":breadth},*prior],is_session)
    fed_items=attempt("Federal Reserve资讯",lambda:rss(FED_RSS,"Federal Reserve"),[])
    feeds=fed_items+attempt("Yahoo Finance 新闻",lambda:rss("https://finance.yahoo.com/rss/headline?s=GOOG,MSFT,NVDA,AVGO,META,AMZN,SPY","Yahoo Finance"),[])
    news=[];seen=set();cutoff=dt.datetime.combine(day,dt.time(close_hour(day),0),NY)
    for stamp,title,link,name in sorted(feeds,reverse=True):
        if not cutoff-dt.timedelta(hours=24)<=stamp<=cutoff or title in seen:continue
        seen.add(title);news.append({"title":title,"note":"仅为已检索到的标题；具体影响及是否已定价需读原文确认。","at":stamp.isoformat(),"source":src(name,link)})
        if len(news)>=10:break
    go=next(r for r in stocks if r["label"]=="GOOG");tech=[]
    if go["value"] is not None and quotes["GOOG"]:
        g=metrics(quotes["GOOG"]);names={"sma20":"MA20","sma50":"MA50","sma200":"MA200","ema144":"Vegas EMA144","ema169":"Vegas EMA169","rsi14":"RSI14","macd":"MACD（12,26,9）","signal":"MACD 信号","atr14":"ATR14","support":"前20日低点参考","resistance":"前20日高点参考","week":"GOOG 5日收益","month":"GOOG 21日收益"}
        for k,label in names.items():tech.append(reading("GOOG · "+label,g.get(k),day,[ysource("GOOG")] if g.get(k) is not None else [],unit="%" if k in ("week","month") else "",detail="复权日线"))
    liquid=liquidity(day);policy=macro(day,previous,fed_items)
    overview=macro_overview.collect(day,previous.get("macroOverview",{}),read_url,strip_html)
    f=overview["fed"]
    policy=[x for x in policy if not x["label"].startswith("联邦基金目标利率")]
    policy[:0]=[reading("联邦基金目标利率下限",f["low"],f["lastDate"],[f["source"]],unit="%",detail=f["result"]),reading("联邦基金目标利率上限",f["high"],f["lastDate"],[f["source"]],unit="%",detail=f["result"])]
    rhythm_names=["恐慌抛售","底部衰竭观察","快速反弹观察","二次回踩观察","趋势确认观察","情绪过热观察"]
    rhythm={"title":rhythm_names[phase_idx] if phase_idx>=0 else "指标分化 · 节奏待确认","detail":phase_text}
    high=sp[-1]["close"];daily=pct(high,sp[-2]["close"]);summary=f"标普500收盘 {high:,.2f}（{daily:+.2f}%）。"+("GOOG 同日正式收盘价通过双源核对。" if go["value"] is not None else "GOOG 未完成双源核对，暂不展示价格。")
    note=[f"本期成功取得 {sum(bool(x) for x in quotes.values())}/{len(quotes)} 个日线序列。","关键GOOG必须两独立来源一致；单源数据明确标记，日期不符或未收盘不归档。","阶段规则未回测；技术指标只基于复权历史，不能等同买卖信号。","未自动读取Breadth.app首页渲染仪表盘；替代指标不等于行业等权B。"]
    if WARNINGS:note.append(f"有 {len(WARNINGS)} 项来源未取得或校验失败；见 GitHub Actions 日志，不使用假值。")
    return {"date":str(day),"createdAt":dt.datetime.now(UTC).isoformat(),"session":f"美东常规交易时段 · {close_hour(day)}:00 收盘","summary":summary,"markets":markets,"breadth":breadth,"stocks":stocks,"sectors":sectors,"sectorTrends":trends,"bottomScanner":scanner,"liquidity":liquid,"macro":policy,"news":news,"phase":phase_text,"phaseIndex":phase_idx,"marketRhythm":rhythm,"macroOverview":overview,"technicals":tech,"outlook":"短期条件：回踩时MA20及宽度能否保持，VIX是否抬升；中期条件：MA200、宽度与长端收益率是否共振。未回测规则不产生确定概率。","opportunities":"当前仅覆盖指定观察池；缺少最新估值财报及全市场筛选，不生成入场价、止损或目标。","discipline":"只以完成常规交易时段的数据为准；不以单日涨跌确认趋势，不把缺失数据当信号。","notes":note}
def assert_complete(report, automated=False):
    """Fail closed for any missing mandatory series, source, or dated numeric reading."""
    day=dt.date.fromisoformat(report["date"]); errors=[]
    required={"markets":set(MARKETS.values()),"breadth":set(BREADTH),"stocks":set(STOCKS),
              "sectors":{k+" "+v for k,v in SECTORS.items()},
              "liquidity":{"美联储总资产","财政部TGA","隔夜逆回购","净流动性代理"},
              "macro":{"联邦基金目标利率下限","联邦基金目标利率上限","2年美债"}}
    def has_source(s):return isinstance(s,dict) and bool(s.get("name")) and str(s.get("url","")).startswith("https://")
    for group,labels in required.items():
        rows=report.get(group,[])
        present={x.get("label","").split("（十亿美元）")[0] for x in rows}
        errors.extend(group+" 缺少 "+x for x in sorted(labels-present))
        for row in rows:
            label=row.get("label","?")
            if not valid(row.get("value")):errors.append(group+" 空值 "+label)
            if not row.get("source") or not all(has_source(z) for z in row["source"]):errors.append(group+" 无有效来源 "+label)
            try:
                observed=dt.date.fromisoformat(row["at"])
                if observed>day or (group in ("markets","stocks","sectors","breadth") and observed!=day) or (group=="liquidity" and (day-observed).days>14):raise ValueError()
            except (ValueError,KeyError,TypeError):errors.append(group+" 日期无效 "+label)
            if group in ("markets","stocks","sectors") and row.get("unit")!="%" and not valid(row.get("change")):errors.append(group+" 缺涨跌 "+label)
            if group=="stocks" and label=="GOOG" and len({z.get("url","").split("/")[2] for z in row.get("source",[]) if has_source(z)})<2:errors.append("GOOG 未通过双源校验")
    macro_rows=report.get("macro",[])
    if not any("FOMC" in x.get("label","") and x.get("at")==str(day) for x in macro_rows):errors.append("缺少当日 FOMC 市场定价")
    if sum("利率预期中位数" in x.get("label","") for x in macro_rows)<2:errors.append("缺少 SEP 点阵图")
    if not report.get("news") or not all(has_source(n.get("source")) and n.get("title") and n.get("at") for n in report["news"]):errors.append("同期新闻缺来源")
    tech=report.get("technicals",[])
    if automated:
        if len(tech)<13:errors.append("GOOG 技术指标不完整")
        if not {k+" "+v for k,v in STYLE.items()}<={x.get("label") for x in report.get("sectors",[])}:errors.append("市场风格不完整")
        if any("EMA8" not in x.get("detail","") for x in report.get("sectors",[]) if x.get("label","").split(" ")[0] in SECTORS):errors.append("行业 EMA8 不完整")
    for row in tech:
        if not valid(row.get("value")) or not row.get("source") or not all(has_source(z) for z in row["source"]) or row.get("at")!=str(day):errors.append("技术指标无有效数据 "+row.get("label",""))
    overview=report.get("macroOverview",{})
    for k in ("fed","cpi","pce"):
        x=overview.get(k,{})
        if not x or not all(has_source(x.get(z)) for z in ("source","scheduleSource")):errors.append("顶部宏观缺来源 "+k);continue
        try:
            date_key="lastDate" if k=="fed" else "releaseDate"
            if dt.date.fromisoformat(x[date_key])>day or dt.date.fromisoformat(x["nextAt"][:10])<=day:raise ValueError()
            if k=="fed":
                if not all(valid(x.get(y)) for y in ("low","high","changeBp")) or not x.get("result") or not x.get("stance") or not x.get("nextStart"):raise ValueError()
            elif not all(valid(x.get(y)) for y in ("headlineYoY","coreYoY","headlineMoM","coreMoM")) or not x.get("period") or not x.get("nextPeriod"):raise ValueError()
        except (KeyError,ValueError,TypeError):errors.append("顶部宏观数值或日期不合法 "+k)
    if not report.get("marketRhythm",{}).get("title") or not report.get("marketRhythm",{}).get("detail"):errors.append("缺少市场节奏")
    try:sector_trends.validate(report.get("sectorTrends"),day,SECTORS,is_session)
    except (ValueError,KeyError,TypeError) as exc:errors.append("行业趋势不完整："+str(exc))
    try:bottom_scanner.validate(report.get("bottomScanner"),day,is_session)
    except (ValueError,KeyError,TypeError) as exc:errors.append("TOP30 扫描不完整："+str(exc))
    if errors:raise ValueError("日报不完整，拒绝发布：\n"+"\n".join(errors))
def main():
    args=argparse.ArgumentParser();args.add_argument("--date",help="指定已结束的美国交易日 YYYY-MM-DD");args.add_argument("--force-index",action="store_true",help="只重建已有历史日期索引");x=args.parse_args()
    if x.force_index:index_data();return
    now=dt.datetime.now(UTC);latest=latest_completed(now);day=dt.date.fromisoformat(x.date) if x.date else latest
    if day>latest or not is_session(day):raise SystemExit("拒绝非交易日或尚未收盘的日期")
    p=DATA/(str(day)+".json")
    if p.exists():assert_complete(json.loads(p.read_text()));print(f"{day} 已归档，保留原始版本。");index_data();return
    r=create_report(day);assert_complete(r,automated=True);immutable_write(p,r);index_data();print(f"{day}: verified-session report saved; {len(WARNINGS)} source warnings")
if __name__=="__main__":main()
