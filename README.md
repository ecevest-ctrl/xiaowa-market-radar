# 小蛙投资雷达（GitHub Pages 独立版）

公开美股收盘日报与日期归档。纯静态网页 + Python 标准库采集脚本 + GitHub Actions，独立于 ChatGPT Sites，不含私人持仓、账户信息或 API 密钥。

## 部署

1. 创建一个名为 `xiaowa-market-radar` 的 GitHub 仓库，将本目录的文件推送至默认分支 `main`（包括隐藏的 `.github` 目录）。
2. 仓库 Settings → Pages → Build and deployment → Source 选择 **GitHub Actions**。如果仓库或组织限制 Pages/Actions，请先开启所需权限。GitHub Pages 的公开性/计划资格依账户和仓库设置而定；确认只发布公开市场数据。
3. Actions → **更新并发布市场日报** → Run workflow。在部署作业中核实 GitHub 返回的正式页面链接。
4. 工作流在新加坡时间周二至周六上午 **08:37、10:37、12:07**（UTC 00:37）检查上一美股收盘交易日。GitHub 调度可能延迟。节假日已归档日期不会重复写入。首次 push 只发布附带的已核实历史日报；手动运行或计划触发才抓取新数据。
5. 可选：仓库 Settings → Secrets and variables → Actions → New repository secret，创建 `TWELVE_DATA_API_KEY`。该密钥仅作 GOOG/其他个股第二独立行情源的备用；不必设置；缺少必需数据时阻止发布并等待重试。Stooq 和 Yahoo 可能受到限制或返回复权差异。没有第二来源一致的 GOOG 收盘价时不显示数值。

GitHub 官方说明：[使用自定义工作流部署 Pages](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages)；[计划触发器](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule)。

## 本地预览 / 测试

```sh
python -m http.server 8080 --directory docs
# 打开 http://localhost:8080
python -m unittest discover -s tests -v
python scripts/update_report.py             # 捕获最新已结束交易日
python scripts/update_report.py --date 2026-12-28
python scripts/update_report.py --force-index
```

不需要 Node、pip 依赖或本地数据库。Python 3.12+，包含时区数据库（GitHub Actions Linux runner 已提供）。

## 目录

- `docs/index.html`、`docs/app.js`、`docs/style.css`：手机优先的深色市场雷达。
- `docs/data/YYYY-MM-DD.json`：只新增、不覆写的交易日快照；附来源、独立日期、核验状态。初始附 2026-12-28 和 2026-12-24 的真实历史快照。
- `docs/data/index.json`：日期列表。
- `scripts/update_report.py`：获取已收盘的指数及个股、技术指标、宽度、情绪、美联储数据、FRED 同日净流动性、新闻；按日期保存 JSON。
- `.github/workflows/market-radar.yml`：测试、抓取、提交历史报告、Pages 部署。
- `tests/`：日历、报价交叉核对、复权指标、历史不可覆写、初始归档规则测试。

## 规则与限制

- 不把盘中、盘后、夜盘或 GOOGL 当作 GOOG 正式收盘价。GOOG 需要 Yahoo 与 Stooq、ChartExchange 或 Twelve Data 的同日收盘价一致（容差约1美分）。其他单源数据明确标明；不能核实时拒绝发布新日报。
- 使用普通 NYSE 节假日规则、日期化日线和源收盘时间防止误报。异常临时停市、早收等需根据 NYSE 公告维护日历规则；来源缺失时工作流失败并等待后续重试，而不是生成假报告。
- 真实收盘价为 raw close；技术分析使用可验证的调整后日线，未取得复权数据不计算指标。EMA、RSI、ATR、MACD 均为可复算规则判断，非 AI 预测。
- 读取 WatchTower、Breadth.app 公开详情、CNN、McClellan 官方 NYSE Issues 数据；联邦基金期货概率采用 Kairotick 明确注明的简化 FedWatch 方法（非 CME 官方数据）。Breadth.app 首页无可靠公开读数，不把详情当首页指标。
- 资金流动性优先使用同一日期的 WALCL、WDTGAL、RRPONTSYD，统一单位十亿美元。
- 只在有可靠日期的官方声明或 SEP 数据时更新美联储；未解析到新版可暂沿用有明确发布日期的前一期数据。不要把政策预测当作市场定价。
- 初始历史回填来自人工核实的公开来源，已补录原有缺失数值，但历史复权技术指标及市场风格序列尚未完整回填。自动日报强制检查来源、日期、核心字段与技术指标；缺项时保留上一期已验证日报，重试后才发布。自动日报来自公开 HTTP 接口，可能存在限流或结构变更。未在真实 GitHub runner 上跑通采集前，不视为已验证全天候更新。
- GitHub Pages 是公开静态网页；不能在页面或仓库内保存密钥或个人持仓。规则研判不构成投资建议。

## 首页市场状态总览

首屏按 VIX、CNN 恐慌贪婪指数、标普500高于MA50的成分股比例排序，接着是当前市场节奏、美联储最近决策与下次会议、CPI/PCE同比及环比（含核心）和下一次公布时间。时间同时显示美东与新加坡时区。宏观数据通过 Federal Reserve、BLS、BEA 官方发布及日历取得。每日重新核实；如果官方来源暂不可用，仅在下一次预定公布日前保留上一份有日期的已验证读数，到期后缺值则阻止发布。市场节奏属于规则研判，并非确定趋势。

## 行业趋势与轮动

展示全部11个标普行业 ETF 的最新5日收益、相对 SPY 收益及相对强度变化；使用同一组11个连续交易日复权收盘，以前后两个5日窗口比较。相对强度变化达到 ±0.5pp 判定增强/转弱，相对表现达到 ±0.25pp 区分领先/落后。历史收盘来自 Stock Analysis，日常自动采集从 Yahoo Finance 双接口获取，原始序列及来源随日报归档；缺少任一行业或基准日期即禁止发布。详细宽度和行业原始行情默认折叠，不重复占据页面。

### TOP30 破线拐头扫描（V2，试运行）
市值前30家公司，GOOG代表Alphabet，40个连续交易日复权日线。相互包含的K线按已经形成的方向合并；最初尚无方向时用两日收盘变化初始化。第三根非包含K线收盘确认三K线底分型；中间高低点严格低于两侧，分型低点较形成前10个交易日最高价回撤至少5%，最近3个交易日EMA5至少2日下行，并且中间合并K线结束时收盘低于双线。破线（收盘高于双线）与拐头（MA5与EMA5均较前日上行）分开展示，确认日或随后5个交易日同时满足才触发；触发前出现顶分型、跌破低点、超时，结束观察，不删除历史已触发记录。仅近5个交易日任一天标普500高于MA50的成分股比例≤35%时产生策略信号；历史宽度不足且没有低位证据则不触发。参数为待回测假设，非LEI原规则。逐日归档数据、排名与日线来源。自动采集若日期或30只覆盖不完整则拒绝发布。

### 两个月历史策略回放
固定2026-12-28市值TOP30，回放2026-10-28至12-28的42个交易日。逐日核实5日市场宽度过滤；未开启的日期确定无完整策略触发（不声称缺少40日预热的日期完成了技术扫描）；开启的7个交易日全部按40日滚动日线重算。归档输入及结果位于 `docs/data/replay-2026-12-28.json`，由 `scripts/replay_bottom.py` 重算测试。固定股票池具有选择偏差，不是成交或收益回测。
