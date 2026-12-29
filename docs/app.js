"use strict";
const sections=[["overview","市场总览"],["sectors","行业趋势"],["signals","底分型扫描"],["cycle","人性周期"],["liquidity","资金流动性"],["macro","美联储政策"],["news","重要新闻"],["outlook","短中期趋势研判"],["stocks","重点个股"],["discipline","投资纪律"]];
const $=id=>document.getElementById(id);
const el=(tag,cls="",text)=>{const n=document.createElement(tag);if(cls)n.className=cls;if(text!=null)n.textContent=text;return n};
const put=(parent,...children)=>{for(const child of children)if(child!=null)parent.append(child);return parent};
const fmt=r=>r.value==null||!Number.isFinite(r.value)?"—":r.value.toLocaleString("en-US",{maximumFractionDigits:3,minimumFractionDigits:r.unit==="USD"?2:0})+(r.unit==="USD"?" 美元":r.unit||"");
const change=r=>r.change==null||!Number.isFinite(r.change)?"":(r.change>0?"+":"")+r.change.toFixed(2)+"%";
const tone=r=>r.change==null?"neutral":r.change>=0?"positive":"negative";
const validDate=d=>typeof d==="string"&&/^\d{4}-\d{2}-\d{2}$/.test(d);
let dates=[],selected="",requestSerial=0;
function sourceLink(s){try{const url=new URL(s.url);if(!["https:","http:"].includes(url.protocol))return null;const a=el("a","",s.name);a.href=url.href;a.target="_blank";a.rel="noopener noreferrer";return a}catch{return null}}
function sources(r){const div=el("div","report-source");if(r.source?.length){for(const s of r.source)put(div,sourceLink(s));if(r.at)put(div,el("span","",r.at))}else put(div,el("span","","未获可靠数据"));return div}
function quality(r){const n=r.source?.length||0,tag=el("span","quality "+(r.value==null?"missing":n>1?"double":"single"),r.value==null?"缺失":r.verification==="derived"?"计算值":n>1?"双源":"单源");return tag}
function tile(r){const t=el("article","quote report-tile");put(t,put(el("div","card-top"),el("span","",r.label),quality(r)),el("div","quote-value",fmt(r)));if(change(r))put(t,el("div",tone(r),change(r)));if(r.detail)put(t,el("p","quote-extra",r.detail));put(t,sources(r));return t}
function rows(items){const table=el("div","report-table");for(const r of items||[]){const l=put(el("div"),el("b","",r.label),quality(r));if(r.detail)put(l,el("small","",r.detail));put(l,sources(r));const right=put(el("div","report-val"),el("b","",fmt(r)));if(change(r))put(right,el("small",tone(r),change(r)));put(table,put(el("div","report-row"),l,right))}return table}
function section(id,title,body,subtitle=""){const sec=el("section","section");sec.id=id;const heading=put(el("div"),el("h2","",title));if(subtitle)put(heading,el("p","",subtitle));return put(sec,put(el("div","section-head"),heading),body)}
function textSection(id,title,text){return section(id,title,el("article","card report-prose",text||"数据不足，无法判断。"))}
const reducedMotion=()=>window.matchMedia("(prefers-reduced-motion: reduce)").matches;
function goTo(id){$(id)?.scrollIntoView({behavior:reducedMotion()?"instant":"smooth",block:"start"})}
function makeNav(){for(const [id,label] of sections){for(const nav of [$("navigation"),$("mobile-navigation")]){const a=el("button","nav",label);a.dataset.section=id;a.addEventListener("click",()=>goTo(id));put(nav,a)}}$("mobile-date").addEventListener("click",()=>goTo("archive"))}
let currentSection="",navFrame=0;
function updateActiveNav(){
  navFrame=0;const wrap=document.querySelector(".mobile-nav-wrap");
  const threshold=wrap.getBoundingClientRect().height+36;
  let active=sections[0][0];
  for(const [id] of sections){const sec=$(id);if(sec&&sec.getBoundingClientRect().top<=threshold)active=id;}
  if(window.scrollY>0&&window.innerHeight+window.scrollY>=document.documentElement.scrollHeight-3)active=sections.at(-1)[0];
  if(active===currentSection)return;currentSection=active;
  for(const a of document.querySelectorAll("[data-section]")){
    const on=a.dataset.section===active;a.classList.toggle("selected",on);
    if(on)a.setAttribute("aria-current","location");else a.removeAttribute("aria-current");
  }
  const nav=$("mobile-navigation"),activeChip=nav.querySelector(".selected");
  if(activeChip&&nav.clientWidth){
    const left=activeChip.getBoundingClientRect().left-nav.getBoundingClientRect().left+nav.scrollLeft;
    const target=left-(nav.clientWidth-activeChip.offsetWidth)/2;
    nav.scrollTo({left:Math.max(0,target),behavior:reducedMotion()?"instant":"smooth"});
  }
}
function queueNav(){if(!navFrame)navFrame=requestAnimationFrame(updateActiveNav)}
window.addEventListener("scroll",queueNav,{passive:true});window.addEventListener("resize",queueNav);
function dateTime(value,zone){return new Intl.DateTimeFormat("zh-SG",{timeZone:zone,year:"numeric",month:"2-digit",day:"2-digit",hour:"2-digit",minute:"2-digit",hourCycle:"h23"}).format(new Date(value))}
const percent=v=>Number(v).toFixed(1)+"%";
const signedPercent=v=>(v>0?"+":"")+percent(v);
function indicatorCard(r,label,caption,style,bar=false){
 const card=put(el("article","pulse-metric"),el("div","pulse-label",label),el("div","pulse-number "+style,fmt(r)),el("div","pulse-caption",caption));
 if(bar){const meter=el("div","pulse-meter");const fill=el("i");fill.style.width=Math.min(100,Math.max(0,r.value))+"%";put(meter,fill);put(card,meter)}
 const footer=el("div","pulse-source");if(r.source?.length)put(footer,sourceLink({name:"来源",url:r.source[0].url}));put(footer,el("span","",r.at.slice(5)));return put(card,footer);
}
function upcoming(x,label){return put(el("div","brief-event"),el("span","brief-event-label",label),el("strong","",dateTime(x.nextAt,"Asia/Singapore")+" SGT"),el("small","",dateTime(x.nextAt,"America/New_York")+" 美东"),sourceLink(x.scheduleSource))}
function inflation(x,label){const box=put(el("article","inflation-card"),el("div","inflation-title",label+" · "+x.period),put(el("div","inflation-values"),put(el("div"),el("small","","同比"),el("b","",percent(x.headlineYoY))),put(el("div"),el("small","","核心同比"),el("b","",percent(x.coreYoY)))),el("div","inflation-month","环比 "+signedPercent(x.headlineMoM)+" · 核心 "+signedPercent(x.coreMoM)),put(el("div","brief-source"),el("span","","公布 "+x.releaseDate),sourceLink(x.source)),upcoming(x,"下次公布 · "+x.nextPeriod));return box}
function renderBrief(r){
 const v=r.markets.find(x=>x.label==="VIX"),f=r.breadth.find(x=>x.label==="CNN 恐慌贪婪指数"),b=r.breadth.find(x=>x.label==="标普500 高于 MA50");
 const fear=f.value<=24?"极度恐惧":f.value<=44?"恐惧":f.value<=55?"中性":f.value<=75?"贪婪":"极度贪婪";
 const vol=v.value<20?"低波动":v.value<30?"波动偏高":"高波动";
 const width=b.value>=65?"多数走强":b.value<35?"多数走弱":"强弱分化";
 const pulse=put(el("div","pulse-grid"),indicatorCard(v,"VIX 恐慌指数",vol+" · "+change(v),v.value<20?"positive":v.value>=30?"negative":"warning"),indicatorCard(f,"CNN 贪婪指数",fear,f.value<45?"negative":f.value>55?"positive":"warning",true),indicatorCard(b,"市场宽度","标普500 > MA50 · "+width,b.value>=65?"positive":b.value<35?"negative":"warning",true));
 const rhythm=r.marketRhythm,macro=r.macroOverview, fed=macro.fed;
 const headline=put(el("div","brief-heading"),el("h2","","市场状态总览"),el("span","brief-date",r.date+" 美股收盘"));
 const state=put(el("div","rhythm-card"),el("div","rhythm-label","当前市场节奏"),el("h3","",rhythm.title),el("p","",rhythm.detail));
 const fedProb=r.macro.find(x=>x.label.includes("FOMC")&&Number.isFinite(x.value));
 const policy=put(el("article","policy-brief"),el("h3","","美联储 · "+fed.stance),el("p","policy-summary","目标利率 "+fed.low.toFixed(2)+"%–"+fed.high.toFixed(2)+"%"),put(el("div","policy-detail"),el("div","","上次会议 "+fed.lastDate),el("strong","",fed.result)),put(el("div","brief-source"),sourceLink(fed.source)),upcoming(fed,"下次议息 · "+fed.nextStart+" 至 "+fed.nextDate));
 if(fedProb)put(policy,put(el("div","policy-probability"),el("span","",fedProb.label),el("b","",percent(fedProb.value)),...fedProb.source.map(sourceLink)));
 const macroGrid=put(el("div","macro-brief-grid"),policy,put(el("div","inflation-grid"),inflation(macro.cpi,"CPI"),inflation(macro.pce,"PCE")));
 return put(el("div","market-brief"),headline,pulse,state,macroGrid,el("p","brief-footnote","VIX、贪婪指数、宽度采用本期收盘数据；宏观数据采用本期已公布的最近读数。会议与数据日程为官方计划，可能调整。"));
}
const pp=v=>(v>0?"+":"")+Number(v).toFixed(2)+"个百分点";
const signed2=v=>(v>0?"+":"")+Number(v).toFixed(2)+"%";
function more(label,...body){return put(el("details","folded-detail"),el("summary","",label),...body)}
function sectorRotation(r){
 const data=r.sectorTrends,list=data.items;
 const max=Math.max(.5,...list.map(x=>Math.abs(x.relative5)));
 const lead=list[0],trail=list.at(-1),improved=[...list].sort((a,b)=>b.strengthChange-a.strengthChange)[0];
 const weakening=[...list].sort((a,b)=>a.strengthChange-b.strengthChange)[0];
 const sentence=(lead.relative5>0?lead.label+"领跑大盘":"所有板块均落后大盘")+"；"+(improved.strengthChange>0?improved.label+"相对强度改善最多":"各行业相对强度均未改善")+"；"+(weakening.strengthChange<0?weakening.label+"相对强度回落最多":trail.label+"相对表现最弱")+"。";
 const summary=put(el("article","rotation-summary"),el("p","",sentence),put(el("div","rotation-key"),el("span","", "标普500 ETF 近5日 "+signed2(data.benchmark.return5)),el("span","", "绿：跑赢 · 红：跑输")));
 const grid=el("div","rotation-grid");
 for(const x of list){
  const pos=x.relative5>=0;
  const stateColor=x.state==="strengthening"?"strengthening":x.state==="recovering"?"recovering":x.state==="weakening"?"weakening":x.state==="cooling"?"cooling":"stable";
  const tile=el("article","rotation-tile "+stateColor);
  const bar=el("div","rotation-bar");const fill=el("i",pos?"bar-positive":"bar-negative");fill.style.width=Math.abs(x.relative5)/max*50+"%";if(!pos)fill.style.right="50%";else fill.style.left="50%";put(bar,fill);
  const state=el("span","rotation-state",x.stateLabel);const header=put(el("div","rotation-title"),put(el("div"),el("strong","",x.label),el("small","",x.symbol)),state);
  const outcome=put(el("div","rotation-outcome"),put(el("div"),el("small","","近5日"),el("b",x.return5>=0?"positive":"negative",signed2(x.return5))),put(el("div"),el("small","","相对大盘"),el("b",pos?"positive":"negative",pp(x.relative5).replace("个百分点","pp"))));
  const tip=put(el("div","rotation-mini"),el("span","","较前5日相对强度"),el("b",x.strengthChange>=.5?"positive":x.strengthChange<=-.5?"negative":"muted",pp(x.strengthChange).replace("个百分点","pp")));
  put(tile,header,outcome,bar,tip);put(grid,tile);
 }
 const details=el("div","rotation-data");
 put(details,el("p","note","使用行业 ETF 与 SPY 的复权收盘数据。近5日相对表现 = 行业近5日收益 − SPY近5日收益；相对强度变化 = 最近5日相对表现 − 前5日相对表现。变化≥0.5个百分点记为增强，≤−0.5记为转弱；相对表现±0.25个百分点区分领先与落后。pp = 百分点。不是资金净流入或买卖信号。"));
 put(details,el("p","note",data.dates[0]+" 至 "+data.date+" · 11个交易日收盘点"));
 const links=el("div","rotation-source-links");for(const x of [data.benchmark,...list])put(links,sourceLink({name:x.symbol+" 历史复权行情",url:x.source.url}));put(details,links);
 const sectorQuotes=more("查看行业ETF原始行情",rows(r.sectors));
 const breadthDetails=more("查看市场宽度和情绪明细",rows(r.breadth));
 return section("sectors","行业趋势与轮动",put(el("div","rotation-body"),summary,grid,more("计算口径与数据来源",details),sectorQuotes,breadthDetails),"11 大行业 · 按近5日相对大盘表现排序");
}
function signalReplay(data){
 const signalDates=[...new Set(data.signals.map(x=>x.date))].sort().reverse();
 const count=data.sessions.filter(x=>x.gate==="active").length;
 const summary=put(el("article","rotation-summary"),el("p","","近两个月 · "+data.signals.length+" 次策略触发"),el("div","rotation-key",data.start+" 至 "+data.end+" · "+data.sessions.length+" 个交易日 · "+count+" 日低位窗口"));
 const groups=el("div","rotation-body");
 for(const date of signalDates){
  const hits=data.signals.filter(x=>x.date===date);
  const grid=el("div","scan-grid");
  for(const x of hits){
   const p=x.pattern;
   const item=put(el("article","scan-card"),put(el("div","scan-title"),el("strong","",x.symbol),el("span","positive","历史触发")),put(el("div","scan-values"),...[[ "触发收盘",x.close],["MA5",x.ma5],["EMA5",x.ema5]].map(([k,v])=>put(el("div"),el("small","",k),el("b","",v.toFixed(2))))),el("small","scan-note","底分型 "+p.bottomDate+" · 前高回撤 "+p.drawdown.toFixed(2)+"%"),el("small","scan-note","破线 "+p.breakDate+" · 拐头确认 "+p.triggerDate),el("small","scan-note","当日市场宽度 "+percent(x.breadth)+" · 窗口最低 "+percent(x.windowLow.value)),sourceLink(x.source));
   put(grid,item);
  }
  put(groups,more(date+" · "+hits.length+" 个策略触发",grid,...hits[0].windowLow.source.map(sourceLink)));
 }
 const detail=put(el("div","rotation-data"),el("p","note","固定2026-12-28市值前30家公司，非每日历史市值池。低位窗口内全部使用40日连续历史复权日线且仅使用截至当日的数据。窗口关闭时无需个股形态即可排除完整策略触发；12月11日以后另有完整技术扫描，此前不冒充技术形态回测。宽度使用有日期的MarketGrep记录，12月22日使用Investing.com S5FI。不同来源可能有小幅口径差异。历史触发收盘价不等于可实现成交价，不是回报模拟。"),sourceLink(data.rankSource),...data.breadth.filter(x=>x.value<=35).map(x=>put(el("div","report-source"),el("span","",x.date+" · "+percent(x.value)),sourceLink(x.source))));
 return put(el("div","rotation-body"),summary,groups,more("回放口径与大盘低位证据",detail));
}
function bottomSignals(r){
 const d=r.bottomScanner,g=d.gate,items=d.items,active=g.state==="active";
 const today=g.readings.find(x=>x.date===r.date),watch=items.filter(x=>x.state==="watch"),turn=items.filter(x=>x.state==="turn"),cancelled=items.filter(x=>x.state==="invalidated"),trigger=items.filter(x=>x.state==="trigger"),prior=items.filter(x=>x.state==="confirmed");
 const label=x=>x.signal?"策略触发":x.state==="watch"?"底分型 · 等待破线":x.state==="turn"?"已破线 · 等待拐头":x.state==="invalidated"?(x.pattern?.cancelReason==="expired"?"观察期结束":"形态失效"):x.state==="trigger"?"今日技术确认":x.state==="confirmed"?"此前技术确认":"无有效形态";
 const price=x=>Number(x).toFixed(2);
 const card=x=>{
  const title=put(el("div","scan-title"),el("strong","",x.symbol),el("span",x.signal?"positive":["watch","turn"].includes(x.state)?"warning":"muted",label(x)));
  const values=put(el("div","scan-values"),...[[ "收盘",x.close],["MA5",x.ma5],["EMA5",x.ema5]].map(([k,v])=>put(el("div"),el("small","",k),el("b","",price(v)))));
  const e=put(el("article","scan-card"),title,values,el("small","scan-note","MA5 "+(x.maRising?"↑":"未向上")+" · EMA5 "+(x.emaRising?"↑":"未向上")+" · 市值第 "+x.rank));
  if(x.lastBottom&&!x.lastBottom.qualified)put(e,el("small","scan-note","最新局部底分型 "+x.lastBottom.bottomDate+" 未通过：10日前高回撤 "+price(x.lastBottom.drawdown)+"% · EMA5下行 "+x.lastBottom.emaDownDays+"/3 日"+(x.lastBottom.belowBoth?"":" · 未低于双均线")));
  if(x.pattern){
   put(e,el("small","scan-note","有效底分型 "+x.pattern.bottomDate+" · 确认 "+x.pattern.confirmDate),el("small","scan-note","前高回撤 "+price(x.pattern.drawdown)+"% · 失效低点 "+price(x.pattern.low)));
   if(x.pattern.breakDate)put(e,el("small","scan-note","破线 "+x.pattern.breakDate+(x.pattern.triggerDate?" · 拐头确认 "+x.pattern.triggerDate:"")));
   if(x.pattern.cancelDate)put(e,el("small","scan-note",x.pattern.cancelDate+" · "+({expired:"超过5日观察期限",lower_low:"跌破分型低点",opposite_top:"破线拐头确认前出现顶分型"}[x.pattern.cancelReason]||"观察取消")));
  }
  return put(e,sourceLink(x.source));
 };
 const group=(name,list,empty)=>put(el("div","scan-group"),el("h3","",name+" · "+list.length),list.length?put(el("div","scan-grid"),...list.map(card)):el("p","note",empty));
 const state=active?"低位过滤已开启":g.state==="inactive"?"低位过滤未满足":"低位过滤尚未确认";
 const heading=put(el("div","rotation-summary"),el("p","",state+" · "+items.filter(x=>x.signal).length+" 个策略触发"),el("div","rotation-key","当日宽度 "+percent(today.value)+" · 近5个交易日门槛 ≤ "+g.threshold+"% · 已取得 "+g.readings.length+"/5 日宽度"));
 const rule=put(el("div","rotation-data"),el("p","note","V2 独立试行：先按方向合并相互包含的日K线，第三根非包含K线收盘确认底分型。中间高低点均低于两侧；分型低点较形成前10个交易日最高价回撤至少5%，中间K线结束时最近3日EMA5至少2日下行，且收盘低于MA5及EMA5。"),el("p","note","破线＝收盘严格高于MA5和EMA5；拐头＝当天两条均线均高于前日。确认后5个交易日内同时满足才产生技术触发；尚未拐头单独提示。触发前出现有效顶分型、跌破分型低点、超时，结束观察；此前已触发记录不追溯删除。只有近5日任一已核实市场宽度≤35%才产生策略触发。参数未回测，非LEI原版。"),sourceLink(d.rankSource),el("p","note","日线采用复权价格计算，再换算至本期收盘价口径；各股票保留40日原始高低收及复权收盘。"),...g.readings.map(x=>put(el("div","report-source"),el("span","",x.date+" · "+percent(x.value)),...x.source.map(sourceLink))));
 return section("signals","TOP30 · 破线拐头扫描",put(el("div","rotation-body"),heading,group("底分型 · 等待破线",watch,"目前没有符合下跌趋势及底分型条件的待破线股票。"),group("已破线 · 等待拐头",turn,"目前没有待拐头股票。"),group(active?"今日策略触发":"今日技术确认（市场过滤未通过）",trigger,"今日没有新技术触发。"),more("此前技术确认（"+prior.length+"）",put(el("div","scan-grid"),...prior.map(card))),more("已结束观察（"+cancelled.length+"）",put(el("div","scan-grid"),...cancelled.map(card))),more("查看全部30家公司",put(el("div","scan-grid"),...items.map(card))),more("规则与数据来源",rule),r.signalReplay?signalReplay(r.signalReplay):null),"日线 · 收盘确认 · V2 试运行");
}
function display(r){const root=$("report");root.replaceChildren();const top=el("section","section");top.id="overview";put(top,renderBrief(r));
const indexTitle=put(el("div","section-head detail-heading"),put(el("div"),el("h2","","指数行情"),el("p","",r.summary)));
const grid=el("div","quotes-grid");for(const reading of r.markets||[])put(grid,tile(reading));put(top,indexTitle,grid);put(root,top);
put(root,sectorRotation(r),bottomSignals(r));
const stages=el("div","steps");for(const [i,label] of ["恐慌抛售","底部衰竭","快速反弹","二次回踩","趋势确认","情绪过热"].entries()){let step=el("div","step"+(r.phaseIndex===i?" current":""));put(step,el("div","step-circle",String(i+1)),el("span","",label));put(stages,step)}put(root,section("cycle","市场人性周期",put(el("article","card"),stages,el("p","",r.phase||"数据不足，不强制归类。"))));
put(root,section("liquidity","资金流动性",put(el("article","card"),rows(r.liquidity),el("p","note","净流动性代理 = WALCL − TGA − ON RRP（统一十亿美元），不等于资金流。")),"FRED · 同日口径"),section("macro","美联储政策雷达",put(el("article","card"),rows(r.macro),el("p","note","点阵图为预测，不是政策承诺。")),"政策与预测标注发布日期"));
const news=el("article","card");for(const n of r.news||[]){const item=put(el("div","news-item"),el("div","news-meta",n.at+" · "+(n.source?.name||"")));const a=sourceLink({name:n.title,url:n.source?.url});if(a){a.className="news-title";put(item,a)}else put(item,el("div","news-title",n.title));put(item,el("p","",n.note));put(news,item)}if(!news.children.length)put(news,el("p","note","未取得可靠同期新闻。"));put(root,section("news","重要新闻",news,"本期市场事件；无法核实定价时不作判断"),textSection("outlook","短中期趋势研判",r.outlook));const stocks=el("div","quotes-grid");for(const reading of r.stocks||[])put(stocks,tile(reading));const stockBody=el("div");put(stockBody,stocks);if(r.technicals?.length)put(stockBody,put(el("article","card tech-card"),el("h3","","技术指标（复权日线）"),rows(r.technicals)));put(root,section("stocks","重点个股观察",stockBody,"GOOG 是 Alphabet Class C，与 GOOGL 严格区分"));
const discipline=el("article","card report-prose",r.discipline||"");const notes=put(el("div","inset"),el("b","","数据质量说明"));for(const n of r.notes||[])put(notes,el("p","",n));put(discipline,notes);put(root,section("discipline","投资纪律",discipline))}
function showStatus(text){const n=$("status");n.hidden=!text;n.className="alert";n.textContent=text}
async function json(path){const r=await fetch(path,{cache:"no-store"});if(!r.ok)throw Error("HTTP "+r.status);return r.json()}
async function choose(d,updateUrl=true){if(!dates.includes(d))return;const seq=++requestSerial;selected=d;$("report-day").value=d;const i=dates.indexOf(d);$("prev").disabled=i===dates.length-1;$("next").disabled=i<=0;$("latest").disabled=i===0;if(updateUrl){const u=new URL(location.href);u.searchParams.set("date",d);history.replaceState(null,"",u)}try{const r=await json("./data/"+encodeURIComponent(d)+".json");if(seq!==requestSerial)return;if(r.date!==d)throw Error("日期不匹配");if(!r.macroOverview||!r.marketRhythm||r.sectorTrends?.items?.length!==11||r.bottomScanner?.items?.length!==30||r.bottomScanner?.version!==2)throw Error("本期报告总览尚未完成");if(d>="2026-12-28"){try{const history=await json("./data/replay-2026-12-28.json");if(history.end<=d&&history.version===2)r.signalReplay=history}catch(err){console.warn("Historical replay unavailable",err)}}if(seq!==requestSerial)return;display(r);queueNav();showStatus("")}catch(err){if(seq===requestSerial){$("report").replaceChildren(el("div","card empty-msg","无法读取该交易日，未用其他日期数据替代。"));showStatus(String(err.message))}}}
async function reload(){const btn=$("refresh");btn.disabled=true;btn.textContent="核对中…";try{const idx=await json("./data/index.json");dates=[...new Set(idx.dates.filter(validDate))].sort().reverse();if(!dates.length)throw Error("无历史日期");const select=$("report-day");select.replaceChildren(...dates.map((d,i)=>{const o=el("option","",d+(i===0?" · 最新":""));o.value=d;return o}));select.disabled=false;$("archive-info").replaceChildren(el("b","",dates.length+" 期报告"),el("small","","仅收盘交易日归档"));const requested=new URLSearchParams(location.search).get("date");await choose(dates.includes(requested)?requested:dates[0],false)}catch(err){showStatus("无法读取最新报告列表，保留当前已加载内容。"+err.message)}finally{btn.disabled=false;btn.textContent="检查新报告"}}
makeNav();$("report-day").addEventListener("change",e=>choose(e.target.value));$("prev").addEventListener("click",()=>choose(dates[dates.indexOf(selected)+1]));$("next").addEventListener("click",()=>choose(dates[dates.indexOf(selected)-1]));$("latest").addEventListener("click",()=>choose(dates[0]));$("refresh").addEventListener("click",reload);reload();
