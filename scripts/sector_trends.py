"""Sector rotation from synchronized adjusted closes, no future observations."""
import math
import datetime as dt

def ret(a,b):
    return (a/b-1)*100

def classify(relative, change):
    if change >= .5:
        return ("strengthening","增强领跑") if relative>=.25 else ("recovering","落后改善") if relative<=-.25 else ("recovering","强度改善")
    if change <= -.5:
        return ("weakening","转弱落后") if relative<=-.25 else ("cooling","领先降温") if relative>=.25 else ("cooling","强度回落")
    return ("stable","相对稳定")

def build(day, quotes, sectors, source_for, is_session):
    day=dt.date.fromisoformat(str(day))
    dates=[];d=day
    while len(dates)<11:
        if is_session(d):dates.append(d.isoformat())
        d-=dt.timedelta(days=1)
    dates.reverse()
    if dates[-1]!=str(day):raise ValueError("非交易日")
    def series(symbol):
        by_date={}
        for r in quotes.get(symbol) or []:
            key=str(r["date"])
            if key in by_date:raise ValueError("重复日期 "+symbol)
            by_date[key]=r["adj"]
        values=[by_date.get(d) for d in dates]
        if not all(isinstance(v,(float,int)) and not isinstance(v,bool) and math.isfinite(v) and v>0 for v in values):raise ValueError("缺少完整复权日线： "+symbol)
        src=source_for(symbol)
        if not src or not src.get("name") or not src.get("url","").startswith("https://"):raise ValueError("无来源 "+symbol)
        return values,src
    bench,benchsrc=series("SPY")
    bench5=ret(bench[-1],bench[-6]);benchprev=ret(bench[-6],bench[0])
    results=[]
    for k,label in sectors.items():
        a,s=series(k)
        recent=ret(a[-1],a[-6]);prior=ret(a[-6],a[0]);relative=recent-bench5;previous_relative=prior-benchprev
        delta=relative-previous_relative
        state,state_label=classify(relative,delta)
        results.append({"symbol":k,"label":label,"adjusted":a,"source":s,"dayReturn":round(ret(a[-1],a[-2]),2),"return5":round(recent,2),"relative5":round(relative,2),"priorRelative5":round(previous_relative,2),"strengthChange":round(delta,2),"state":state,"stateLabel":state_label})
    return {"date":str(day),"dates":dates,"benchmark":{"symbol":"SPY","adjusted":bench,"source":benchsrc,"return5":round(bench5,2),"priorReturn5":round(benchprev,2)},"items":sorted(results,key=lambda r:(-r["relative5"],r["symbol"]))}

def validate(obj,day,sectors,is_session):
    if not isinstance(obj,dict) or obj.get("date")!=str(day):raise ValueError("行业趋势日期无效")
    dates=obj.get("dates") or []
    if len(dates)!=11:raise ValueError("行业趋势日期数量错误")
    items=obj.get("items") or []
    if len(items)!=len(sectors) or set(x.get("symbol") for x in items)!=set(sectors):raise ValueError("行业覆盖不完整")
    benchmark=obj.get("benchmark") or {}
    if benchmark.get("symbol")!="SPY":raise ValueError("行业基准必须为SPY")
    by={x["symbol"]:x for x in [benchmark,*items]}
    if any(len(x.get("adjusted",[]))!=len(dates) for x in by.values()):raise ValueError("行业历史数据不完整")
    quotes={k:[{"date":d,"adj":v} for d,v in zip(dates,x["adjusted"])] for k,x in by.items()}
    rebuilt=build(day,quotes,sectors,lambda k:by[k].get("source"),is_session)
    if obj!=rebuilt:raise ValueError("行业趋势与原始数据复算不一致")
