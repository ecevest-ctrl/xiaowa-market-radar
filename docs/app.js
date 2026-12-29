"use strict";
const sections=[["overview","市场总览"],["breadth","市场宽度与情绪"],["cycle","人性周期"],["sectors","市场风格与行业强弱"],["liquidity","资金流动性"],["macro","美联储政策"],["news","重要新闻"],["outlook","短中期趋势研判"],["opportunities","潜在机会"],["stocks","重点个股"],["discipline","投资纪律"]];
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
function display(r){const root=$("report");root.replaceChildren();const top=el("section","section");top.id="overview";put(top,renderBrief(r));
const indexTitle=put(el("div","section-head detail-heading"),put(el("div"),el("h2","","指数行情"),el("p","",r.summary)));
const grid=el("div","quotes-grid");for(const reading of r.markets||[])put(grid,tile(reading));put(top,indexTitle,grid);put(root,top);
put(root,section("breadth","市场宽度与情绪",put(el("article","card"),rows(r.breadth)),"成分股占比 · 不混用等权行业B与股票等权指标"));
const stages=el("div","steps");for(const [i,label] of ["恐慌抛售","底部衰竭","快速反弹","二次回踩","趋势确认","情绪过热"].entries()){let step=el("div","step"+(r.phaseIndex===i?" current":""));put(step,el("div","step-circle",String(i+1)),el("span","",label));put(stages,step)}put(root,section("cycle","市场人性周期",put(el("article","card"),stages,el("p","",r.phase||"数据不足，不强制归类。"))));
put(root,section("sectors","市场风格与行业强弱",put(el("article","card"),rows(r.sectors)),r.technicals?.length?"行业ETF · 收盘价、日涨跌及可复算EMA8":"行业ETF · 正式收盘价与日涨跌"),section("liquidity","资金流动性",put(el("article","card"),rows(r.liquidity),el("p","note","净流动性代理 = WALCL − TGA − ON RRP（统一十亿美元），不等于资金流。")),"FRED · 同日口径"),section("macro","美联储政策雷达",put(el("article","card"),rows(r.macro),el("p","note","点阵图为预测，不是政策承诺。")),"政策与预测标注发布日期"));
const news=el("article","card");for(const n of r.news||[]){const item=put(el("div","news-item"),el("div","news-meta",n.at+" · "+(n.source?.name||"")));const a=sourceLink({name:n.title,url:n.source?.url});if(a){a.className="news-title";put(item,a)}else put(item,el("div","news-title",n.title));put(item,el("p","",n.note));put(news,item)}if(!news.children.length)put(news,el("p","note","未取得可靠同期新闻。"));put(root,section("news","重要新闻",news,"本期市场事件；无法核实定价时不作判断"),textSection("outlook","短中期趋势研判",r.outlook),textSection("opportunities","潜在投资机会",r.opportunities));const stocks=el("div","quotes-grid");for(const reading of r.stocks||[])put(stocks,tile(reading));const stockBody=el("div");put(stockBody,stocks);if(r.technicals?.length)put(stockBody,put(el("article","card tech-card"),el("h3","","技术指标（复权日线）"),rows(r.technicals)));put(root,section("stocks","重点个股观察",stockBody,"GOOG 是 Alphabet Class C，与 GOOGL 严格区分"));
const discipline=el("article","card report-prose",r.discipline||"");const notes=put(el("div","inset"),el("b","","数据质量说明"));for(const n of r.notes||[])put(notes,el("p","",n));put(discipline,notes);put(root,section("discipline","投资纪律",discipline))}
function showStatus(text){const n=$("status");n.hidden=!text;n.className="alert";n.textContent=text}
async function json(path){const r=await fetch(path,{cache:"no-store"});if(!r.ok)throw Error("HTTP "+r.status);return r.json()}
async function choose(d,updateUrl=true){if(!dates.includes(d))return;const seq=++requestSerial;selected=d;$("report-day").value=d;const i=dates.indexOf(d);$("prev").disabled=i===dates.length-1;$("next").disabled=i<=0;$("latest").disabled=i===0;if(updateUrl){const u=new URL(location.href);u.searchParams.set("date",d);history.replaceState(null,"",u)}try{const r=await json("./data/"+encodeURIComponent(d)+".json");if(seq!==requestSerial)return;if(r.date!==d)throw Error("日期不匹配");if(!r.macroOverview||!r.marketRhythm)throw Error("本期宏观总览尚未完成");display(r);queueNav();showStatus("")}catch(err){if(seq===requestSerial){$("report").replaceChildren(el("div","card empty-msg","无法读取该交易日，未用其他日期数据替代。"));showStatus(String(err.message))}}}
async function reload(){const btn=$("refresh");btn.disabled=true;btn.textContent="核对中…";try{const idx=await json("./data/index.json");dates=[...new Set(idx.dates.filter(validDate))].sort().reverse();if(!dates.length)throw Error("无历史日期");const select=$("report-day");select.replaceChildren(...dates.map((d,i)=>{const o=el("option","",d+(i===0?" · 最新":""));o.value=d;return o}));select.disabled=false;$("archive-info").replaceChildren(el("b","",dates.length+" 期报告"),el("small","","仅收盘交易日归档"));const requested=new URLSearchParams(location.search).get("date");await choose(dates.includes(requested)?requested:dates[0],false)}catch(err){showStatus("无法读取最新报告列表，保留当前已加载内容。"+err.message)}finally{btn.disabled=false;btn.textContent="检查新报告"}}
makeNav();$("report-day").addEventListener("change",e=>choose(e.target.value));$("prev").addEventListener("click",()=>choose(dates[dates.indexOf(selected)+1]));$("next").addEventListener("click",()=>choose(dates[dates.indexOf(selected)-1]));$("latest").addEventListener("click",()=>choose(dates[0]));$("refresh").addEventListener("click",reload);reload();
