"""Dated official macro releases and upcoming events, as known at report close."""
import datetime as dt
import re
from zoneinfo import ZoneInfo
from urllib.parse import urljoin

FED_CAL="https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm"
CPI_CAL="https://www.bls.gov/schedule/news_release/cpi.htm"
PCE_CAL="https://www.bea.gov/data/personal-consumption-expenditures-price-index"
NY=ZoneInfo("America/New_York")
MONTHS="January February March April May June July August September October November December".split()
MON="|".join(MONTHS)
DATE=r"([A-Za-z]+\.?\s+\d{1,2},\s+\d{4})"

def date(s):
    s=s.replace(".","").replace(",","").strip()
    for form in ("%B %d %Y","%b %d %Y"):
        try:return dt.datetime.strptime(s,form).date()
        except ValueError:pass
    raise ValueError("无法解析日期 "+s)

def source(name,url):return {"name":name,"url":url}
def stamp(d,h,m=0):return dt.datetime.combine(d,dt.time(h,m),NY).isoformat()
def month_before(d):
    return (d.replace(day=1)-dt.timedelta(days=1)).replace(day=1)
def number(s):
    s=s.strip().replace("−","-").replace("¼"," 1/4").replace("½"," 1/2").replace("¾"," 3/4").replace("-1/"," 1/").replace("-3/"," 3/").replace("-2/"," 2/")
    return sum(float(a.split("/")[0])/float(a.split("/")[1]) if "/" in a else float(a) for a in s.split())

def fed(day,read,strip):
    raw=read(FED_CAL); text=strip(raw)
    sections=re.split(r"\b(20\d{2}) FOMC Meetings\b",text)
    meetings=[]
    for year,body in zip(sections[1::2],sections[2::2]):
        for x in re.finditer(r"\b("+MON+r")(?:/("+MON+r"))?\s+(\d{1,2})\s*[-–]\s*(\d{1,2})(\*)?",body):
            tail=body[x.end():x.end()+60]
            if re.match(r"\s*Monetary Policy Strategy Meeting",tail,re.I):continue
            a=dt.date(int(year),MONTHS.index(x[1])+1,int(x[3]))
            b=dt.date(int(year),MONTHS.index(x[2] or x[1])+1,int(x[4]))
            meetings.append((a,b))
    upcoming=min((z for z in meetings if z[1]>day),default=None)
    if not upcoming:raise ValueError("未读到下次 FOMC 会议")
    links=sorted(set(re.findall(r"(?:https://www\.federalreserve\.gov)?(/newsevents/pressreleases/monetary(20\d{6})a\.htm)",raw)),key=lambda z:z[1],reverse=True)
    last=next((z for z in links if dt.datetime.strptime(z[1],"%Y%m%d").date()<=day),None)
    if not last:raise ValueError("无最近 FOMC 声明")
    d=dt.datetime.strptime(last[1],"%Y%m%d").date()
    if any(d<z[1]<=day for z in meetings):raise ValueError("最新会议声明尚未读到")
    url=urljoin(FED_CAL,last[0]); s=strip(read(url))
    # Official statements use both decimals and mixed fractions, including 4-1/4.
    part=re.search(r"decided to (raise|lower|maintain|keep) the target range for the federal funds rate(.{0,180}?)\bpercent\b",s,re.I)
    if not part:raise ValueError("无法确认联储决策")
    num=r"(?:\d+(?:\.\d+)?(?:[- ]\d+/\d+|[¼½¾])?)"
    rate=re.search(r"(?:to|at)\s+("+num+r")\s*(?:to|[–—])\s*("+num+r")\s*$",part[2])
    if not rate:raise ValueError("无法确认联邦基金目标区间")
    lo,hi=map(number,rate.groups()); action=part[1].lower()
    change=0
    if action in ("raise","lower"):
        c=re.search(r"by\s+("+r"(?:\d+/\d+|\d+(?:\.\d+)?|[¼½¾])"+r")\s*(?:percentage point|percent)",part[2],re.I)
        if not c:raise ValueError("无法确认调整幅度")
        change=round(number(c[1])*100)*(1 if action=="raise" else -1)
    stance="加息阶段" if change>0 else "降息阶段" if change<0 else "维持利率阶段"
    result=("加息" if change>0 else "降息")+f" {abs(change)}bp" if change else "维持利率不变"
    return {"stance":stance,"result":result,"low":lo,"high":hi,"changeBp":change,"lastDate":str(d),"source":source("Federal Reserve · FOMC 声明",url),"nextStart":str(upcoming[0]),"nextDate":str(upcoming[1]),"nextAt":stamp(upcoming[1],14),"scheduleSource":source("Federal Reserve · 会议日历",FED_CAL)}

def signed(m):
    a,x=m.groups()
    if a.lower() in ("unchanged","was unchanged","remained unchanged"):return 0.
    v=float(x)
    return -abs(v) if a.lower() in ("decreased","declined","fell","dropped","edged down") else v

def extract(s,p):
    verbs=r"(increased|rose|decreased|declined|fell|dropped|edged up|edged down)"
    m=re.search(p+verbs+r"\s+(-?\d+(?:\.\d+)?)\s*percent",s,re.I)
    if m:return signed(m)
    if re.search(p+r"(?:was |remained )?unchanged\b",s,re.I):return 0.
    raise ValueError("缺少官方发布数值: "+p)

def cpi(day,read,strip):
    cal=strip(read(CPI_CAL))
    entries=[]
    for x in re.finditer(r"\b("+MON+r")\s+(20\d{2})\s+"+DATE+r"\s+\d{1,2}:\d{2}\s*[AP]M",cal,re.I):
        entries.append((date(x[3]),dt.date(int(x[2]),MONTHS.index(x[1].title())+1,1)))
    last=max((z for z in entries if z[0]<=day),default=None)
    nxt=min((z for z in entries if z[0]>day),default=None)
    if not last or not nxt:raise ValueError("CPI 发布日历不完整")
    d,period=last
    url="https://www.bls.gov/news.release/archives/cpi_"+d.strftime("%m%d%Y")+".htm"
    try:s=strip(read(url))
    except Exception:
        url="https://www.bls.gov/news.release/cpi.nr0.htm";s=strip(read(url))
    if not re.search(r"CONSUMER PRICE INDEX\s*[-–—]\s*"+period.strftime("%B %Y"),s,re.I) or not re.search(d.strftime("%B")+r"\s+0?"+str(d.day)+r",\s*"+str(d.year),s,re.I):raise ValueError("CPI 发布期不匹配")
    s=s.split("Table A.")[0]
    mo=extract(s,r"Consumer Price Index for All Urban Consumers \(CPI-U\)\s+")
    coremo=extract(s,r"(?:The )?(?:index for )?all items less food and energy (?:index )?")
    yoy=extract(s,r"Over the last 12 months, the all items index\s+")
    coreyoy=extract(s,r"all items less food and energy index\s+")
    return {"period":period.strftime("%Y-%m"),"releaseDate":str(d),"headlineYoY":yoy,"coreYoY":coreyoy,"headlineMoM":mo,"coreMoM":coremo,"source":source("BLS · CPI 原始发布",url),"nextAt":stamp(nxt[0],8,30),"nextPeriod":nxt[1].strftime("%Y-%m"),"scheduleSource":source("BLS · 发布日历",CPI_CAL)}

def pce(day,read,strip):
    text=strip(read(PCE_CAL))
    a=re.search(r"Current release:\s*"+DATE,text,re.I)
    b=re.search(r"Next release:\s*"+DATE,text,re.I)
    if not a or not b:raise ValueError("PCE 发布日历不完整")
    d,nxt=date(a[1]),date(b[1])
    if not d<=day<nxt:raise ValueError("PCE 发布日与报告日期不匹配")
    # Current release normally references prior month; verify release title and date.
    period=month_before(d)
    url=f"https://www.bea.gov/news/{d.year}/personal-income-and-outlays-{period.strftime('%B-%Y').lower()}"
    s=strip(read(url))
    if not re.search(r"Personal Income and Outlays,\s*"+period.strftime("%B %Y"),s,re.I):raise ValueError("PCE 发布期不匹配")
    mo=extract(s,r"From the preceding month, the PCE price index(?: for [A-Za-z]+)?\s+")
    yoy=extract(s,r"From the same month one year ago, the PCE price index(?: for [A-Za-z]+)?\s+")
    m=re.split(r"From the same month one year ago,",s,1,flags=re.I)
    if len(m)!=2:raise ValueError("PCE 年同比段落缺失")
    coremo=extract(m[0],r"Excluding food and energy, the PCE price index\s+")
    coreyoy=extract(m[1],r"Excluding food and energy, the PCE price index\s+")
    return {"period":period.strftime("%Y-%m"),"releaseDate":str(d),"headlineYoY":yoy,"coreYoY":coreyoy,"headlineMoM":mo,"coreMoM":coremo,"source":source("BEA · PCE 原始发布",url),"nextAt":stamp(nxt,8,30),"nextPeriod":month_before(nxt).strftime("%Y-%m"),"scheduleSource":source("BEA · 发布日历",PCE_CAL)}

def collect(day,previous,read,strip):
    out={}
    for k,fn in (("fed",fed),("cpi",cpi),("pce",pce)):
        try:
            out[k]=fn(day,read,strip);out[k]["checkedDate"]=str(day)
        except Exception as exc:
            prior=previous.get(k,{})
            # A previously verified release is valid only until its next due date.
            nxt=prior.get("nextAt","")[:10]
            if not prior or not str(day)<nxt:raise ValueError(k+" 更新失败，拒绝发布："+str(exc)) from exc
            out[k]=dict(prior)
    return out
