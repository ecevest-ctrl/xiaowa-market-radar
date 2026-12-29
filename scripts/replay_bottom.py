"""Point-in-time strategy replay on a dated, fixed universe.
Inactive market gate proves no combined signal without needing individual stock indicators.
No shorter indicator warm-up is substituted on active sessions.
"""
import datetime as dt
import bottom_scanner as b

def replay(dataset,is_session):
    start=dt.date.fromisoformat(dataset["start"]);end=dt.date.fromisoformat(dataset["end"])
    names=dataset["universe"]
    if len(names)!=30 or len(set(x["symbol"] for x in names))!=30:raise ValueError("固定池非30家公司")
    rows={s["symbol"]:[dict(zip(("date","high","low","close","adj"),bar)) for bar in s["bars"]] for s in names}
    reports=[{"date":d["date"],"breadth":[{"label":"标普500 高于 MA50","at":d["date"],"value":d["value"],"source":[d["source"]]}]} for d in dataset["breadth"]]
    readings={d["date"]:d["value"] for d in dataset["breadth"]}
    dates=[];d=start
    while d<=end:
        if is_session(d):dates.append(d)
        d+=dt.timedelta(days=1)
    signals=[];sessions=[]
    for day in dates:
        key=str(day);g=b.gate(day,reports,is_session)
        if g["state"]=="unconfirmed" or key not in readings:raise ValueError("宽度未完整验证 "+key)
        active=g["state"]=="active"
        complete=all(sum(x["date"]<=key for x in rows[s["symbol"]])>=b.LOOKBACK for s in names)
        if active and not complete:raise ValueError("低位窗口内日线暖机不足 "+key)
        hits=[]
        if complete:
            for s in names:
                x=b.scan(s["symbol"],rows[s["symbol"]],day,s["source"],is_session,active)
                if x["state"]=="trigger":
                    hits.append({**{k:v for k,v in x.items() if k not in ("bars","lastBottom")},"gate":g["state"],"breadth":readings[key],"windowLow":min(g["readings"],key=lambda v:v["value"])})
        signals.extend(x for x in hits if x["signal"])
        sessions.append({"date":key,"breadth":readings[key],"gate":g["state"],"fullTechnicalScan":complete,"signals":sum(x["signal"] for x in hits),"technicalTriggers":len(hits) if complete else None})
    return {"sessions":sessions,"signals":signals}
