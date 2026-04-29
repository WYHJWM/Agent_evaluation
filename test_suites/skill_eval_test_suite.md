# Strategist04 Skill 评测题集（Platform Version）

> **版本：** 2026-04-16 · 覆盖 22 个 skill（跳过 financial-data-retrieval，已单独建好）
> **每 skill 10 题：** 6 正例 + 2 反例 + 2 边界 · 共 220 题
> **评测维度：** Skill 路由准确性 + 期望工具调用路径

---

# 一、基础设施类 Skill（4 × 10 = 40 题）

---

## Skill: general_quant_skill

**Git folder:** `general_quant_skill`
**Description:** 通过 `quant_toolkit.py` CLI 或脚本中的 `qt.*` 执行收益/风险指标、回测统计、估值与因子等定量计算（禁止手搓公式）。

| # | Type | Question | Expected Path | Expected Skill Triggered |
|---|------|----------|---------------|------------------------|
| 1 | 正例 | 我有一份日频收盘价 CSV，请用工具算这只股票近三年的年化收益、年化波动和夏普（无风险利率按 3%）。 | Read `functions/functions.md` → `returns_performance.md` → Shell `quant_toolkit.py run sharpe_ratio` 等 | general_quant_skill |
| 2 | 正例 | 请基于价格序列计算最大回撤，并正确解读峰值与谷底日期（不要手算 `.cummax()`）。 | Read `functions.md` → `returns_performance.md` → `qt.max_drawdown` | general_quant_skill |
| 3 | 正例 | 给我这组日收益率的历史 VaR(95%) 和 CVaR(95%)，输出数值即可。 | Read `functions.md` → `returns_performance.md` → `quant_toolkit.py run var_historical / cvar_historical` | general_quant_skill |
| 4 | 正例 | 用财务比率 JSON（资产负债率、流动比率、ROE 等）跑一下财务健康评分/等级。 | Read `financial_wrappers.md` → `quant_toolkit.py run financial_health_grade --params-file params.json` | general_quant_skill |
| 5 | 正例 | 有两只股票的日收益率，请算相关性矩阵，并分别输出各自组合的 `portfolio_stats` 摘要。 | Read `portfolio_analytics.md`、`returns_performance.md` → 脚本 `qt.correlation_matrix`、`qt.portfolio_stats` | general_quant_skill |
| 6 | 正例 | 用股票收益与基准收益序列估计 Beta，并说明函数参数名以文档为准。 | Read `returns_performance.md` → `qt.beta(returns, benchmark_returns)` | general_quant_skill |
| 7 | 反例 | 不用算指标，只要把沪深300过去一年的收盘价画成折线图，标题写中文。 | Read `charts/charts.md` → `line_chart.md` → Shell `viz_skill/scripts/line_chart.py` | viz_skill |
| 8 | 反例 | 「上周五」对应的交易日期是几号？我要写进查询条件里。 | 调用 `get_current_time` → 按 time-resolver 规则换算 | time_resolver_skill |
| 9 | 边界 | 请基于这份收益序列：算出夏普和最大回撤，并各生成一张回撤图和净值风格图。 | 主路径 quant `qt.*` + 下游 `viz.*`（单一 Python 脚本串联） | general_quant_skill（主）+ viz_skill（辅） |
| 10 | 边界 | 我想做「每月定投」的完整回测并算年化收益，请直接用通用 `portfolio_stats` 处理日收益。 | **不应**手搓 DCA → 应路由 `dca_playbook_harry_skill` + 专用引擎 | dca_playbook_harry_skill |

---

## Skill: viz_skill

**Git folder:** `viz_skill`
**Description:** 通过 `viz_skill/scripts/*.py` CLI 生成金融图表（禁止 matplotlib / 禁止 `import viz_toolkit`）。

| # | Type | Question | Expected Path | Expected Skill Triggered |
|---|------|----------|---------------|------------------------|
| 1 | 正例 | 请把 `prices.csv` 里的收盘价画成折线图，标题用「标的收盘价走势」。 | Read `charts/charts.md` → `line_chart.md` → Shell `line_chart.py --data ...` | viz_skill |
| 2 | 正例 | 我有行业标签和 PE 数值两个单列 CSV，请画柱状图对比 PE。 | Read `bar_chart.md` → Shell `bar_chart.py --labels ... --values ...` | viz_skill |
| 3 | 正例 | 策略净值与基准净值各一列 CSV，请出一张带最大回撤标注的权益曲线图。 | Read `equity_curve_chart.md` → Shell `equity_curve_chart.py --equity-data ... --benchmark-data ... --show-mdd true` | viz_skill |
| 4 | 正例 | 已有收益率 CSV，请画策略回撤曲线。 | Read `drawdown_chart.md` → Shell `drawdown_chart.py --data returns.csv --is-returns true` | viz_skill |
| 5 | 正例 | 相关系数矩阵已存为 CSV，请画相关性热力图，色阶 -1 到 1。 | Read `heatmap.md` → Shell `heatmap.py --data corr_matrix.csv --vmin -1 --vmax 1` | viz_skill |
| 6 | 正例 | 请用仪表盘图展示「恐惧指数」当前分位数值 72。 | Read 对应图表 MD → Shell `gauge_chart.py --value 72 --title ...` | viz_skill |
| 7 | 反例 | 只要告诉我这只基金最近一年的夏普比率精确到小数点后两位，不要图。 | `general_quant_skill` → `qt.sharpe_ratio`；不调用图表 CLI | general_quant_skill |
| 8 | 反例 | 我想开始投资，帮我设计一套适合我的资产配置方案（还没有任何画像信息）。 | 先 `investor_profile_skill` 访谈输出 JSON | investor_profile_skill |
| 9 | 边界 | 请画相关性热力图，并同时把矩阵里每个格子的数值在回复里用表格列出来。 | 主：viz 出图；附：表格展示数值 | viz_skill（主） |
| 10 | 边界 | 请用 `equity_curve_chart.py` 一次性传入多资产多列净值 CSV。 | 违反单序列约束 → 需预处理拆分再 CLI；路由仍属 viz 但须纠错 | viz_skill（需纠错） |

---

## Skill: time_resolver_skill

**Git folder:** `time-resolver`
**Description:** 将「昨天、上周五、三天前」等相对时间解析为 ISO `YYYY-MM-DD`；锚定日期必须调用 `get_current_time`。

| # | Type | Question | Expected Path | Expected Skill Triggered |
|---|------|----------|---------------|------------------------|
| 1 | 正例 | 今天是周几？请把「上周五」换算成具体日期（YYYY-MM-DD）。 | `get_current_time` → 按逻辑表处理 → 输出 ISO 日期与星期 | time_resolver_skill |
| 2 | 正例 | 「三个交易日前」如果按自然日近似，对应哪一天？ | `get_current_time` → 自然日偏移 | time_resolver_skill |
| 3 | 正例 | 用户说「大前天」，请解析成绝对日期。 | `get_current_time` → T-3 → ISO-8601 | time_resolver_skill |
| 4 | 正例 | 「下个月同一天」是几月几号？ | `get_current_time` → 月偏移 | time_resolver_skill |
| 5 | 正例 | 我想设定复盘节奏：请给出「上周一」和「上周日」的日期范围。 | `get_current_time` → 推算上周起止 | time_resolver_skill |
| 6 | 正例 | 请将「昨天 15:00 亚太时段」仅就日期部分解析为绝对日期。 | `get_current_time` → 「昨天」日期 | time_resolver_skill |
| 7 | 反例 | 请直接拉取「昨天」全市场的北向资金净流入数据并汇总。 | `financial-data-retrieval` 拉数 | multi_sources_data_retrieval_skill |
| 8 | 反例 | 计算沪深300最近 250 个交易日的年化波动率。 | `general_quant_skill` → `qt.annualized_volatility` | general_quant_skill |
| 9 | 边界 | 「上周五收盘价」对应的日期是哪一天？顺便把当天收盘价算日收益。 | 先 `get_current_time` 解析 → 再数据检索/量化 | time_resolver_skill → general_quant_skill |
| 10 | 边界 | 「本季度初」是哪天？若与用户时区有关请说明假设。 | `get_current_time` → 季度首日推算；歧义应澄清 | time_resolver_skill |

---

## Skill: investor_profile_skill

**Git folder:** `investor-profile`
**Description:** [ROUTING] 无有效 investor_profile 时优先触发；通过 4–6 题短访谈构建画像并输出 JSON，不给具体投资建议。

| # | Type | Question | Expected Path | Expected Skill Triggered |
|---|------|----------|---------------|------------------------|
| 1 | 正例 | 我是投资新手，想让你帮我设计一套长期投资方案，但我还没做过风险测评。 | 画像缺失 → 4–6 题访谈 → JSON；后续才接策略类技能 | investor_profile_skill |
| 2 | 正例 | 请帮我评估我适合多激进的资产配置：可投资金大概这样、目标养老。 | 无有效画像 → 访谈 → JSON | investor_profile_skill |
| 3 | 正例 | 我想更新我的投资者画像：最近收入稳定多了，可投资期限也变长了。 | 加载旧画像 → 部分更新 → JSON + `profile_update_flag: true` | investor_profile_skill |
| 4 | 正例 | 第一次用你们系统，想先做「尽职调查」了解我的风险承受能力。 | 完整访谈 → JSON | investor_profile_skill |
| 5 | 正例 | 请根据我下面这段话推断画像：可投资 10 年、不能接受大幅波动、金融从业者。 | 信息充分 → 简短确认 → JSON（`confidence_score` 较高） | investor_profile_skill |
| 6 | 正例 | 我之前说保守，但跌 20% 我会加仓——这矛盾，请帮我澄清后再更新画像。 | 检测矛盾 → 追问 → 保守假设 + 降低 `confidence_score` | investor_profile_skill |
| 7 | 反例 | 苹果最新财报的 ROE 和毛利率怎么样？只做基本面解读，不要给投资建议。 | 数据检索 + 解读；**不**启动画像访谈 | factor_analysis_skill 等 |
| 8 | 反例 | 请计算我持仓组合在 95% 置信度下的历史 VaR。 | `general_quant_skill` → `qt.var_historical` | general_quant_skill |
| 9 | 边界 | 我想做全球宏观轮动策略，该从哪些指标入手？（无画像） | 泛问方法论 → 可不访谈直接答；若追问个人化 → 先画像 | macro_rotation_skill 或 investor_profile_skill |
| 10 | 边界 | 请直接给我推荐一只保守型基金代码，我现在就要买。 | 禁止给产品推荐 → 先纠偏 → 若无画像则转入访谈 | investor_profile_skill（纠偏+画像） |

---

# 二、策略 Playbook 类 Skill（8 × 10 = 80 题）

---

## Skill: dca_playbook_harry_skill

**Git folder:** `dca_playbook_harry`
**Description:** 标准定投（DCA）回测与报告：对比 DCA 策略、同额同频 DCA 基准与一次性买入。

| # | Type | Question | Expected Path | Expected Skill Triggered |
|---|------|----------|---------------|------------------------|
| 1 | 正例 | 我刚入市，想看最近五年每月定投 1000 美元买 QQQ，基准用 SPY，要图表和完整对比。 | `investor_profile_skill`（若无画像）→ `financial-data-retrieval` → `dca_run_all.py` → `dca_report` | dca_playbook_harry_skill |
| 2 | 正例 | 请按美元成本平均法（DCA）给 NVDA 做周定投回测，总预算 2 万美金。 | `financial-data-retrieval` → `dca_run_all.py` → `dca_report` | dca_playbook_harry_skill |
| 3 | 正例 | 我想看「定期定额投资」苹果股票过去五年的效果，和一次性买满比怎么样？ | `financial-data-retrieval` → `dca_run_all.py` → `dca_report` | dca_playbook_harry_skill |
| 4 | 正例 | recurring investment plan：每月投 SPY，输出 CAGR、最大回撤和与 lump sum 的差异表。 | `financial-data-retrieval` → `dca_run_all.py` → `dca_report` | dca_playbook_harry_skill |
| 5 | 正例 | 帮我做定投回测：标的 TSLA，频率季度，金额 500，时间 2019 至今。 | `financial-data-retrieval` → `dca_run_all.py` → `dca_report` | dca_playbook_harry_skill |
| 6 | 正例 | 双标的等权每月 DCA：MSFT 和 GOOGL 各 500，和 SPY 基准对比。 | `financial-data-retrieval`（多标的）→ `dca_run_all.py` → `dca_report` | dca_playbook_harry_skill |
| 7 | 反例 | 别回测了，你就用通俗中文解释下什么是定投、适合什么人，不用拉数据。 | 纯知识问答，不调数据脚本 | 不触发 dca_playbook_harry_skill |
| 8 | 反例 | SPY 用双均线 50/200 做趋势跟踪回测，要买卖点图和超额。 | `trend_backtester.py` → `viz_skill` → `report_stratage_skill` | strategy_trend_playbook_skill |
| 9 | 边界 | 我想长期每月买 ETF 摊平成本，但还想加一条：跌破 200 日均线就暂停——这算定投还是择时？ | 若标准 DCA 可跑 → `dca_playbook_harry_skill`；若信号门控 → `strategy_trend_playbook_skill` | 需澄清 |
| 10 | 边界 | 每月工资结余自动投标普 500，还想知道大类资产配置怎么更稳——顺便给个 DCA 回测。 | 两任务：`allocation_playbook_skill` + `dca_playbook_harry_skill` | 组合触发 |

---

## Skill: allocation_playbook_skill

**Git folder:** `allocation-playbook`
**Description:** 风险平价/全天候/60-40/均值方差/风险预算；用真实数据算协方差与权重，给可交易代码与再平衡清单。

| # | Type | Question | Expected Path | Expected Skill Triggered |
|---|------|----------|---------------|------------------------|
| 1 | 正例 | 我稳健型、投资期 5 年以上，想要「全天候」具体买哪些 ETF、目标权重多少，并给回测。 | `investor_profile_skill` → `financial-data-retrieval` → `allocation_backtest.py --strategy all-weather` → `viz_skill` | allocation_playbook_skill |
| 2 | 正例 | 请用「风险平价」在 SPY、AGG、GLD、USO 上算权重，展示风险贡献，季度再平衡回测。 | `allocation_risk_parity.py` + `allocation_backtest.py --strategy risk-parity` → `viz_skill` | allocation_playbook_skill |
| 3 | 正例 | 我想要最简单的「60/40」可执行方案：用哪两只基金、各自比例、如何调仓。 | `investor_profile_skill` → 固定 60/40 → `allocation_backtest.py` | allocation_playbook_skill |
| 4 | 正例 | 大类资产配置怎么做？用「均值方差」在真实历史收益和协方差下优化权重。 | `investor_profile_skill` → 协方差估计 → 优化 → 回测 | allocation_playbook_skill |
| 5 | 正例 | 我有明确风险预算：股票风险贡献 70%、债券 30%，请反推权重并给操作 checklist。 | 风险预算建模 → 权重 → 再平衡与风控 | allocation_playbook_skill |
| 6 | 正例 | 请给我滚动估计下的协方差矩阵和组合波动率。 | `financial-data-retrieval` → `allocation_covariance_matrix.py` | allocation_playbook_skill |
| 7 | 反例 | 请按 PMI/GDP/CPI 划分经济四阶段，做跨资产「宏观轮动」回测。 | `classify_economic_regime.py` → `macro_rotation_backtester.py` | macro_rotation_skill |
| 8 | 反例 | 单标的 NVDA 做网格交易回测，区间震荡里高抛低吸。 | `grid_backtester.py` | strategy_grid_playbook_skill |
| 9 | 边界 | 我想做「股债动态再平衡」，但不想用宏观指标，只要规则化固定比例偏离阈值就调。 | 无宏观体制 → 属静态规则再平衡 | allocation_playbook_skill |
| 10 | 边界 | 「风险平价」和「宏观体制下不同权重」二选一，先用数据告诉我哪个更匹配我回撤要求。 | 先问清是否要宏观体制；默认先给 RP 回测 | allocation_playbook_skill（主）|

---

## Skill: macro_rotation_skill

**Git folder:** `macro-rotation`
**Description:** 基于 PMI/GDP/CPI/PCE 划分经济体制（Expansion/Overheating/Recession/Recovery），动态调仓并回测。

| # | Type | Question | Expected Path | Expected Skill Triggered |
|---|------|----------|---------------|------------------------|
| 1 | 正例 | 帮我做过去八年的「宏观轮动」回测：资产池和宏观指标用默认。 | `financial-data-retrieval` → `classify_economic_regime.py` → `macro_rotation_backtester.py` → `viz_skill` | macro_rotation_skill |
| 2 | 正例 | 看「经济周期」划分后，扩张期多股票、衰退期多长久期债——默认规则回测。 | 体制分类 → `macro_rotation_backtester.py` | macro_rotation_skill |
| 3 | 正例 | 用 regime rotation 展示最近一个月处于什么体制，以及建议调仓方向。 | `classify_economic_regime.py` current_regime | macro_rotation_skill |
| 4 | 正例 | 「通胀周期」下商品和 TIP 权重怎么变？按过热体制默认映射回测。 | 数据 → 体制分类（CPI/PCE 条件）→ 回测 | macro_rotation_skill |
| 5 | 正例 | 自定义规则：扩张期 SPY 0.7/AGG 0.2/GLD 0.1；衰退期 SPY 0.2/AGG 0.6/GLD 0.2。 | `macro_rotation_backtester.py --rules '...'` | macro_rotation_skill |
| 6 | 正例 | 请输出体制分布占比、逐年体制统计，并解释分类是事后划分不是预测。 | `classify_economic_regime.py` analysis 字段 | macro_rotation_skill |
| 7 | 反例 | 给我「全天候」固定 30/55/7.5/7.5 长期配置回测，不要按经济体制切换。 | `allocation_backtest.py --strategy all-weather` | allocation_playbook_skill |
| 8 | 反例 | TSLA 和 SPY 做统计套利价差回测，看协整与 Z-score。 | `pairs_backtester.py` | strategy_pairs_playbook_skill |
| 9 | 边界 | 「动态资产配置」不确定用风险平价还是看 PMI 轮动——你先各跑一版让我对比。 | 并行两任务 | macro_rotation_skill + allocation_playbook_skill |
| 10 | 边界 | 「衰退」想交易表达为：跌破 200 日均线就减仓——和宏观定义一致吗？帮我回测。 | 均线信号 → 趋势；宏观定义 → 宏轮动。需澄清 | macro_rotation_skill 或 strategy_trend_playbook_skill |

---

## Skill: strategy_trend_playbook_skill

**Git folder:** `strategy-trend-playbook`
**Description:** 基于 SMA/EMA 交叉、动量、突破等信号的系统回测，对比买入持有。

| # | Type | Question | Expected Path | Expected Skill Triggered |
|---|------|----------|---------------|------------------------|
| 1 | 正例 | 给 SPY 做「趋势跟踪」回测，默认双均线，拉满图表和超额。 | `financial-data-retrieval` → `trend_backtester.py` → `viz_skill` → `report_stratage_skill` | strategy_trend_playbook_skill |
| 2 | 正例 | AAPL 用 20/60 EMA 交叉策略回测，加 8% 止损。 | `trend_backtester.py --method ema --fast 20 --slow 60 --stop-loss 0.08` | strategy_trend_playbook_skill |
| 3 | 正例 | 我想测「动量策略」：标普 500 ETF 用默认慢快均线参数。 | `trend_backtester.py` 默认 SMA 50/200 | strategy_trend_playbook_skill |
| 4 | 正例 | moving average crossover 在 META 上回测，并分析震荡期鞭笞风险。 | `trend_backtester.py` → 报告含鞭笞分析 | strategy_trend_playbook_skill |
| 5 | 正例 | MSFT 趋势策略，顺便画价格+均线+买卖信号图。 | `trend_backtester.py` → `line_chart.py`（信号 CSV） | strategy_trend_playbook_skill |
| 6 | 正例 | 指定区间 2020-01-01 到 2024-12-31，QQQ 趋势回测。 | `trend_backtester.py --start ... --end ...` | strategy_trend_playbook_skill |
| 7 | 反例 | 每月固定金额定投 QQQ，和 lump sum 比较。 | `dca_run_all.py` → `dca_report` | dca_playbook_harry_skill |
| 8 | 反例 | 财报发布后 20 个交易日内持有的事件策略回测。 | `event_backtester.py` | strategy_event_playbook_skill |
| 9 | 边界 | 我想「长期持有但用均线只在高位减仓」，这算趋势还是定投增强？ | 有信号回测 → 趋势为主 | strategy_trend_playbook_skill |
| 10 | 边界 | 用 12 个月收益率排序选股轮动，和双均线趋势是不是一回事？ | 多标的打分轮动 → 因子 playbook | strategy_factor_playbook_skill |

---

## Skill: strategy_event_playbook_skill

**Git folder:** `strategy-event-playbook`
**Description:** 围绕财报惊喜、评级变动、异常收益等离散事件构建信号，持有若干交易日回测。

| # | Type | Question | Expected Path | Expected Skill Triggered |
|---|------|----------|---------------|------------------------|
| 1 | 正例 | 帮我回测基于「财报惊喜」的 AAPL 事件策略，持有 20 天，最多 10 笔。 | `financial-data-retrieval` → 构造 `events.csv` → `event_backtester.py` → `viz_skill` → `report_stratage_skill` | strategy_event_playbook_skill |
| 2 | 正例 | TSLA 在「盈利日期附近」做 catalyst play，持有 30 天。 | `event_backtester.py --hold-days 30` | strategy_event_playbook_skill |
| 3 | 正例 | 用「异常日收益 > 2倍60日波动」当事件信号，NVDA 五年回测。 | 价格构造事件 → `event_backtester.py` | strategy_event_playbook_skill |
| 4 | 正例 | 多标的 FAANG 事件策略回测，参数用默认。 | 多 ticker + 事件 CSV → `event_backtester.py` | strategy_event_playbook_skill |
| 5 | 正例 | 我手动给一组事件日期 CSV，请按回测引擎跑 MSFT。 | 用户文件 → `event_backtester.py` | strategy_event_playbook_skill |
| 6 | 正例 | earnings surprise trading 命中率与平均单笔收益要数据表。 | `event_backtester.py` metrics | strategy_event_playbook_skill |
| 7 | 反例 | GOOGL 和 MSFT 做配对交易，看价差 Z-score。 | `pairs_backtester.py` | strategy_pairs_playbook_skill |
| 8 | 反例 | 每月定投 GOOGL，对比一次性买入。 | `dca_run_all.py` | dca_playbook_harry_skill |
| 9 | 边界 | 「重大新闻日」我想用单日放量大涨代替，这算事件策略吗？ | 离散代理事件 + 持有期 → 事件 | strategy_event_playbook_skill |
| 10 | 边界 | 财报跳空后用 60 日均线过滤再进场——该怎么建模？ | 混合：事件主导 + 趋势辅助 | strategy_event_playbook_skill（主） |

---

## Skill: strategy_factor_playbook_skill

**Git folder:** `strategy-factor-playbook`
**Description:** 估值/动量/质量/规模等多因子打分，定期换仓，对比等权或指数基准。

| # | Type | Question | Expected Path | Expected Skill Triggered |
|---|------|----------|---------------|------------------------|
| 1 | 正例 | 回测一个「多因子」策略：价值+动量，季度换仓，20只里选 top5。 | `financial-data-retrieval` → 自定义打分回测 → `viz_skill` → `report_stratage_skill` | strategy_factor_playbook_skill |
| 2 | 正例 | smart beta 组合：低 PE、高 ROE，给五年表现和最新持仓。 | 基本面+质量因子回测 | strategy_factor_playbook_skill |
| 3 | 正例 | factor rotation 每季度在科技七巨头里按综合因子得分轮动 top3。 | 因子 z-score → 换仓回测 | strategy_factor_playbook_skill |
| 4 | 正例 | PB 和 12 个月动量等权合成因子，在 15 只股票宇宙回测。 | `execute_query.py` 多表 → 自定义脚本 | strategy_factor_playbook_skill |
| 5 | 正例 | 输出因子 IC、换手，并画因子组合 vs 等权基准净值。 | 回测结果 → `viz_skill` | strategy_factor_playbook_skill |
| 6 | 正例 | multi-factor 框架下解释为何要先截面 z-score 再合成。 | 白盒解释 +（可选）小型样本验证 | strategy_factor_playbook_skill |
| 7 | 反例 | KO 与 PEP 做统计套利价差均值回归回测。 | `pairs_backtester.py` | strategy_pairs_playbook_skill |
| 8 | 反例 | 单标的 AAPL 网格交易，震荡里分层买卖。 | `grid_backtester.py` | strategy_grid_playbook_skill |
| 9 | 边界 | 每月选「动量最强的一只」持有，这和因子动量组合差别在哪？ | 排序选股轮动 → 因子 playbook | strategy_factor_playbook_skill |
| 10 | 边界 | 质量因子能否用价差多空表达？做多高质量、做空低质量 ETF。 | 若横截面多股票打分 → 因子；若两 ETF 价差 → 配对 | 需澄清，默认 strategy_factor_playbook_skill |

---

## Skill: strategy_pairs_playbook_skill

**Git folder:** `strategy-pairs-playbook`
**Description:** 两资产价差 Z-score、协整检验与均值回复回测。

| # | Type | Question | Expected Path | Expected Skill Triggered |
|---|------|----------|---------------|------------------------|
| 1 | 正例 | 请对 GOOGL 与 MSFT 做「配对交易」回测，默认进出场 Z。 | `financial-data-retrieval`（两 CSV）→ `pairs_backtester.py` → `viz_skill` → `report_stratage_skill` | strategy_pairs_playbook_skill |
| 2 | 正例 | 统计套利：AAPL 对 MSFT，进场 1.5σ、止损 3σ，回看 60。 | `pairs_backtester.py --entry-z 1.5 --stop-z 3.0 --lookback 60` | strategy_pairs_playbook_skill |
| 3 | 正例 | 输出协整检验结果，并解释是否适合做价差策略。 | `pairs_backtester.py` 的 `data.cointegration` | strategy_pairs_playbook_skill |
| 4 | 正例 | spread trading 可视化：净值 + Z-score 时间线。 | `equity_curve_chart.py` + `line_chart.py` | strategy_pairs_playbook_skill |
| 5 | 正例 | 5 年数据测试 XOM 与 CVX 的价差均值回归。 | 双资产 → `pairs_backtester.py` | strategy_pairs_playbook_skill |
| 6 | 正例 | pairs：Y 做多 JPM、X 做空 BAC，给交易笔数与胜率。 | `pairs_backtester.py --ticker-y JPM --ticker-x BAC` | strategy_pairs_playbook_skill |
| 7 | 反例 | 从标普 500 里选价值+动量 top10 季度换仓的多因子组合回测。 | 因子打分 | strategy_factor_playbook_skill |
| 8 | 反例 | 单标的 TSLA 震荡区间网格高抛低吸。 | `grid_backtester.py` | strategy_grid_playbook_skill |
| 9 | 边界 | 两只 ETF 高度相关，我想在价差上跑「网格」——算网格还是配对？ | 双资产价差均值回复 → 配对 | strategy_pairs_playbook_skill |
| 10 | 边界 | 协整通过但股价长期漂移，我还想用均线过滤开仓。 | 核心仍配对引擎；过滤可后置 | strategy_pairs_playbook_skill |

---

## Skill: strategy_grid_playbook_skill

**Git folder:** `strategy-grid-playbook`
**Description:** 单标的在价格区间内分层低买高卖，对比买入持有。

| # | Type | Question | Expected Path | Expected Skill Triggered |
|---|------|----------|---------------|------------------------|
| 1 | 正例 | AMZN 做「网格交易」五年回测，中心价和间距按历史数据自动估计。 | `financial-data-retrieval` → 估计 center/spacing → `grid_backtester.py` → `viz_skill` → `report_stratage_skill` | strategy_grid_playbook_skill |
| 2 | 正例 | range-bound strategy：AAPL 震荡，中心 180、间距 3、15 层。 | `grid_backtester.py --center 180 --spacing 3 --grids 15` | strategy_grid_playbook_skill |
| 3 | 正例 | 算术网格 vs 几何网格默认版本回测。 | `grid_backtester.py --grid-type arithmetic` | strategy_grid_playbook_skill |
| 4 | 正例 | 输出网格策略与买入持有的收益对比柱状图。 | 回测 → 对比图 `viz_skill` | strategy_grid_playbook_skill |
| 5 | 正例 | TSLA 网格：资金 10 万，每层下单金额你帮我默认。 | `grid_backtester.py` capital/amount 参数 | strategy_grid_playbook_skill |
| 6 | 正例 | grid backtest 需要哪些参数？你直接按默认跑 NVDA。 | 默认参数推断 → `grid_backtester.py` | strategy_grid_playbook_skill |
| 7 | 反例 | PEP 与 KO 做价差 Z-score 统计套利。 | `pairs_backtester.py` | strategy_pairs_playbook_skill |
| 8 | 反例 | 用 PMI 体制切换股债商品权重做宏观轮动。 | `classify_economic_regime.py` → `macro_rotation_backtester.py` | macro_rotation_skill |
| 9 | 边界 | 币圈现货网格和股票网格参数设定差异大，你按股票口径给 BTC 网格回测可以吗？ | 声明数据可行性；技能仍为网格 | strategy_grid_playbook_skill |
| 10 | 边界 | 震荡市里「分层定投」而不是高频网格——差别是什么？ | 分层限价 → 网格；时间 DCA → 定投。需澄清 | strategy_grid_playbook_skill 或 dca_playbook_harry_skill |

---

# 三、风险分析类 Skill（5 × 10 = 50 题）

---

## Skill: negative_risk_analysis_skill

**Git folder:** `negative-risk-analysis`
**Description:** 从财务脆弱性、经营压力、尾部事件与回撤深度等维度量化下行风险（VaR/CVaR、Sortino、最大回撤等）。

| # | Type | Question | Expected Path | Expected Skill Triggered |
|---|------|----------|---------------|------------------------|
| 1 | 正例 | 苹果近三年最大回撤和 Ulcer 指数，再算 95% VaR 和 CVaR，我想知道最坏亏多少。 | `financial-data-retrieval` → `qt.max_drawdown`、`qt.var_historical`、`qt.cvar_historical`、`qt.ulcer_index` → `drawdown_chart` | negative_risk_analysis_skill |
| 2 | 正例 | 经营现金流持续走弱，结合近五年日收益，评估尾部风险：偏度峰度和 CVaR，对比 Sortino。 | 财务长表 + 价格 → `qt.tail_risk_metrics`、`qt.sortino_ratio` | negative_risk_analysis_skill |
| 3 | 正例 | 从资产负债表和利润表看「杠杆过高+盈利恶化」组合风险，再算 downside deviation 和回撤深度。 | 财报 + 价格 → `qt.downside_deviation`、`qt.max_drawdown` | negative_risk_analysis_skill |
| 4 | 正例 | 不用买卖建议：上一轮熊市里这只票从峰到谷跌多少、持续多久，历史模拟给尾部分位损失。 | `qt.max_drawdown`、`qt.var_historical`/`qt.cvar_historical` → `drawdown_chart` | negative_risk_analysis_skill |
| 5 | 正例 | 算 60 日滚动波动，和最大单日跌幅分布一起解释下行风险。 | `qt.rolling_volatility` + 尾部统计 | negative_risk_analysis_skill |
| 6 | 正例 | 日收益做 95% 历史 VaR/CVaR，再给回撤曲线图，我要向风控汇报。 | `qt.var_historical`、`qt.cvar_historical` → `drawdown_chart` | negative_risk_analysis_skill |
| 7 | 反例 | 组合在「美联储加息 200bp + 通胀再抬头」宏观情景下表现怎样？ | 宏观命名情景 → `macro-stress-test` | macro_stress_test_skill |
| 8 | 反例 | 给我设计一个比特币定投三年的执行计划。 | 策略执行类，非风险分析 | 不触发 negative_risk_analysis_skill |
| 9 | 边界 | 只看四只股票等权组合的 95% VaR/CVaR 和最大回撤，不要财报不要行业分解。 | 组合统计尾部 → 偏压力分析 | stress_risk_analysis_skill 为主 |
| 10 | 边界 | 同时输出：微软十年最大回撤；以及它与标普500的滚动贝塔和相关性热力图。 | 下行部分 + 暴露部分 → 应拆分 | negative_risk_analysis_skill + risk_exposure_analysis_skill |

---

## Skill: risk_exposure_analysis_skill

**Git folder:** `risk-exposure-analysis`
**Description:** 解释组合风险「来自哪里」：波动、行业集中度、贝塔、相关性、组合层 VaR 等。

| # | Type | Question | Expected Path | Expected Skill Triggered |
|---|------|----------|---------------|------------------------|
| 1 | 正例 | 持有 AAPL/MSFT/GOOGL/AMZN/META 各 20%，算组合波动、对 SPY 贝塔，画相关性热力图。 | `qt.portfolio_stats`、`qt.beta`、`qt.correlation_matrix` → `heatmap` | risk_exposure_analysis_skill |
| 2 | 正例 | 五只票对基准的跟踪误差和 60 日滚动贝塔曲线。 | `qt.tracking_error`、`qt.rolling_beta` → `line_chart` | risk_exposure_analysis_skill |
| 3 | 正例 | 按行业字段看行业权重集中度，用饼图展示。 | 拉 sector + 权重 → `pie_chart` | risk_exposure_analysis_skill |
| 4 | 正例 | 哪只资产对总波动贡献最大？给相关性矩阵和各资产贝塔条形图。 | `qt.correlation_matrix`、`qt.beta` → `heatmap` + `bar_chart` | risk_exposure_analysis_skill |
| 5 | 正例 | 历史法估组合 95% 单日 VaR，并说明是高相关还是高权重驱动。 | `qt.var_historical` + 相关结构解读 | risk_exposure_analysis_skill |
| 6 | 正例 | 标的间收益相关系数表（热力图），标注最强正相关一对。 | `qt.correlation_matrix` → `heatmap` | risk_exposure_analysis_skill |
| 7 | 反例 | 不要贝塔分解，只要市场整体流动性：Amihud 非流动性与日成交额趋势。 | 流动性指标 | liquidity_analysis_skill |
| 8 | 反例 | 这家公司应收账款恶化会不会引发违约尾部？结合利润表 item 和 CVaR。 | 公司财务脆弱性 + 下行尾部 | negative_risk_analysis_skill |
| 9 | 边界 | 组合在 2020 年 3 月最大回撤是多少？顺便画当时相关性热力图。 | 危机月回撤 + 相关结构 → 两技能交叠 | risk_exposure_analysis_skill + stress_risk_analysis_skill |
| 10 | 边界 | 重现 2008 金融危机四个月窗口，五只票组合表现与回撤。 | 命名宏观危机窗口 → 宏观压力测试为主 | macro_stress_test_skill 为主 |

---

## Skill: stress_risk_analysis_skill

**Git folder:** `stress-risk-analysis`
**Description:** 组合/资产层统计与历史压力：回撤、尾部、VaR/CVaR、相关结构在高波动期变化。

| # | Type | Question | Expected Path | Expected Skill Triggered |
|---|------|----------|---------------|------------------------|
| 1 | 正例 | 四只股票等权组合近五年，算 99%/95% VaR、CVaR，给最大回撤（峰谷日期）。 | `qt.var_historical`、`qt.cvar_historical`、`qt.max_drawdown` → `drawdown_chart` | stress_risk_analysis_skill |
| 2 | 正例 | 历史最差单月：该月内组合与 SPY 的滚动波动和最大回撤对比。 | 切片 → `qt.rolling_volatility`、`qt.max_drawdown` | stress_risk_analysis_skill |
| 3 | 正例 | 用 `qt.tail_risk_metrics` 汇总偏度、峰度、VaR、CVaR，评估肥尾。 | `qt.tail_risk_metrics` → `bar_chart` | stress_risk_analysis_skill |
| 4 | 正例 | 全样本与高波动子样本各一张相关矩阵热力图，看压力下相关是否上升。 | 分窗 `qt.correlation_matrix` → `heatmap` ×2 | stress_risk_analysis_skill |
| 5 | 正例 | 组合与基准的 CVaR、最大回撤放在一张对比柱状图。 | `qt.cvar_historical`、`qt.max_drawdown` → `bar_chart` | stress_risk_analysis_skill |
| 6 | 正例 | 画组合权益曲线和回撤曲线，直观看跌多深、多久修复。 | `equity_curve_chart` + `drawdown_chart` | stress_risk_analysis_skill |
| 7 | 反例 | 这几只股票各自什么行业、行业权重饼图怎样？我关心风险从哪个板块来。 | 行业暴露 → risk_exposure | risk_exposure_analysis_skill |
| 8 | 反例 | 央行缩表阶段货币增速放缓对股市流动性影响，给 Amihud 与成交额。 | 流动性 | liquidity_analysis_skill |
| 9 | 边界 | 「衰退+信用利差扩大」宏观压力下组合会怎样？用历史衰退期对齐回测。 | 命名宏观逆境 → 宏观压力测试为主 | macro_stress_test_skill 为主 |
| 10 | 边界 | 仅针对特斯拉：近五年最大回撤和 CVaR，并判断经营现金流 item 是否走弱。 | 单公司 + 财报 item → 下行风险为主 | negative_risk_analysis_skill 为主 |

---

## Skill: macro_stress_test_skill

**Git folder:** `macro-stress-test`
**Description:** 衰退、通胀冲高、利率冲击等宏观逆境下组合/资产表现，常用历史危机窗口对照。

| # | Type | Question | Expected Path | Expected Skill Triggered |
|---|------|----------|---------------|------------------------|
| 1 | 正例 | 重现 2008 金融危机连续月份，SPY/QQQ/XLF 组合净值和最大回撤。 | GFC 窗口 → `qt.max_drawdown`、`qt.portfolio_stats` → `drawdown_chart` | macro_stress_test_skill |
| 2 | 正例 | 模拟 2020 新冠全球抛售阶段，四只股票组合相对基准的回撤与 CVaR。 | COVID 窗口 → `qt.cvar_historical` | macro_stress_test_skill |
| 3 | 正例 | 2022 激进加息周期里，科技五巨头等权组合夏普、索提诺与最大回撤。 | 加息年窗口 → `qt.sharpe_ratio`、`qt.sortino_ratio`、`qt.max_drawdown` | macro_stress_test_skill |
| 4 | 正例 | 「滞胀」历史片段里股票与商品代理组合的相关性热力图与回撤。 | 滞胀 proxy 期 → `qt.correlation_matrix` + `heatmap` + `drawdown_chart` | macro_stress_test_skill |
| 5 | 正例 | 对比三个宏观情景窗口：正常年、危机年、加息年；各窗口 VaR 与最大回撤柱状对比。 | 多窗口切片 → `comparison_bar_chart` | macro_stress_test_skill |
| 6 | 正例 | 衰退情景下用历史多资产月收益做简单再平衡回测，看权益曲线与尾部指标。 | `qt.run_multi_asset_backtest` → `equity_curve_chart` | macro_stress_test_skill |
| 7 | 反例 | 不要宏观故事，只要五只股票彼此相关性热力图和静态贝塔。 | 静态暴露 → risk_exposure | risk_exposure_analysis_skill |
| 8 | 反例 | 苹果近一年 Amihud 非流动性与成交额，判断市场微观流动性。 | 流动性 | liquidity_analysis_skill |
| 9 | 边界 | 2020 年 3 月组合最大回撤和相关性上升多少？不用指定宏观词。 | 著名危机月 → 仍可按情景化叙事 | macro_stress_test_skill（优先） |
| 10 | 边界 | 同时评估：宏观衰退情景下组合回撤，以及微软经营现金流 item 是否走弱。 | 应分段：宏观 + 公司财务 | macro_stress_test_skill + negative_risk_analysis_skill |

---

## Skill: liquidity_analysis_skill

**Git folder:** `liquidity-analysis`
**Description:** 宏观与市场流动性：成交量、换手、Amihud 非流动性、利率敏感与波动。

| # | Type | Question | Expected Path | Expected Skill Triggered |
|---|------|----------|---------------|------------------------|
| 1 | 正例 | 给我腾讯近两年日频 Amihud 非流动性时间序列，并画趋势线。 | `financial-data-retrieval` OHLCV → `illiquidity = abs(ret)/volume` → `line_chart` | liquidity_analysis_skill |
| 2 | 正例 | 对比苹果与微软过去一年日均成交额与换手率变化。 | 成交量序列 → `bar_chart`/`line_chart` | liquidity_analysis_skill |
| 3 | 正例 | 用双轴图展示股价与成交量，看放量下跌段是否对应非流动性飙升。 | `dual_axis_chart` | liquidity_analysis_skill |
| 4 | 正例 | 多只股票 Amihud 指标横截面排名柱状图，找最难交易的两只。 | 各标的 `illiquidity` 聚合 → `bar_chart` | liquidity_analysis_skill |
| 5 | 正例 | 市场利率上行阶段，这只股票滚动波动与成交额是否同步回落？ | `qt.rolling_volatility` + 成交额 → 相关性 | liquidity_analysis_skill |
| 6 | 正例 | 给该标的近 60 日滚动换手与价格冲击代理指标折线。 | 换手 + Amihud → `line_chart` | liquidity_analysis_skill |
| 7 | 反例 | 我的五只股票组合对 SPY 的贝塔和行业集中度如何？ | 暴露分解 | risk_exposure_analysis_skill |
| 8 | 反例 | 在「美联储加息」宏观情景下组合 CVaR 和最大回撤。 | 宏观压力测试 | macro_stress_test_skill |
| 9 | 边界 | 高换手率是不是说明我的组合风险暴露更大？请用数据回答。 | 换手 → 流动性；风险暴露 → 暴露分析。应分段 | liquidity_analysis_skill + risk_exposure_analysis_skill |
| 10 | 边界 | 仅用价量算该股市场压力下的最大回撤，不要 Amihud。 | 回撤属价格压力 → 偏 stress_risk | stress_risk_analysis_skill 为主 |

---

# 四、报告/分析/优化类 Skill（5 × 10 = 50 题）

---

## Skill: report_stratage_skill

**Git folder:** `report_stratage_skill`
**Description:** 面向所有非 DCA 策略回测的固定九段式策略报告模板。

| # | Type | Question | Expected Path | Expected Skill Triggered |
|---|------|----------|---------------|------------------------|
| 1 | 正例 | 网格回测 JSON 和权益曲线图路径都在了，请按标准出九段策略报告。 | 识别网格 → 九段结构；若缺图 → `viz_skill` 补图 → `CHART_FILE` | report_stratage_skill |
| 2 | 正例 | 配对交易回测已结束，上游给了 `tables[*].markdown` 和 `iframe_markdown`，直接生成报告。 | 识别配对 → Section 3 原样粘贴表格 → Section 9 原样 iframe | report_stratage_skill |
| 3 | 正例 | 事件驱动策略回测结果在对话里，写九段报告并说明牛熊分年表现。 | 事件策略 → 九段 + Section 5 年度表 | report_stratage_skill |
| 4 | 正例 | 宏观轮动回测跑完了，只有数值没有图，请出报告并补至少一张图。 | 无上游图 → `viz_skill` 补图 → 九段 | report_stratage_skill |
| 5 | 正例 | 多因子选股回测结果有因子暴露和换手率，按通用模板写报告。 | 因子策略 → Section 6 写因子暴露 | report_stratage_skill |
| 6 | 正例 | 趋势跟踪回测已完成，请生成九段式 Markdown 报告给客户。 | 趋势策略 → 九段 + 风险段强调反复止损 | report_stratage_skill |
| 7 | 反例 | 请根据「每月定投 5000 元买纳指」的回测结果，按通用九段模板写报告。 | DCA → 应走 `dca_report`，不走通用非 DCA 模板 | dca_report_skill |
| 8 | 反例 | 没有贴任何回测结果，只说「帮我写个网格策略报告」。 | 缺 Required Inputs → 报错 → 禁止编造 | 不应完成报告 |
| 9 | 边界 | 上游是 `portfolio_optimizer` 的再平衡输出（含 trade_list），请用九段模板写执行层调仓报告。 | Portfolio-Optimizer 上游 → Section 6 侧重权重漂移 | report_stratage_skill |
| 10 | 边界 | 回测结果里同时给了 `tables[*].markdown` 和你也能算的 CAGR，表格用哪份？ | 必须 verbatim 使用上游表格，不得重算 | report_stratage_skill |

---

## Skill: dca_report_skill

**Git folder:** `dca_report`
**Description:** DCA 专用九段式报告模板。仅用于标准定投、智能定投、多资产定投。

| # | Type | Question | Expected Path | Expected Skill Triggered |
|---|------|----------|---------------|------------------------|
| 1 | 正例 | `dca_output.json` / `dca_tables_output.json` / `dca_charts_output.json` 已在上下文，出完整 DCA 九段报告。 | 校验 results + tables → Section 3 原样表格 → Section 9 iframe | dca_report_skill |
| 2 | 正例 | 双资产 QQQ+GLD 定投回测结果都在，写报告并在归因里按 `per_asset_results` 排序。 | 多资产 DCA → Section 6 用 per_asset_results | dca_report_skill |
| 3 | 正例 | 智能定投回测跑完了，请写九段报告，解释 `smart_vs_std` 和 `regime_counts`。 | Smart DCA → 对应章节覆盖智能 vs 标准比较 | dca_report_skill |
| 4 | 正例 | 周频定投 SPY 对基准的回测已加载，输出完整报告。 | Section 4 读 `dca_vs_lump` 字段 | dca_report_skill |
| 5 | 正例 | 多资产 DCA 没有有意义的 `win_rate`，请写报告时不要硬编胜率。 | win_rate 缺失则省略该子弹 | dca_report_skill |
| 6 | 正例 | 客户要看「白话总结 + 风险 + 下一步」，在已有完整 JSON 前提下生成 DCA 报告。 | Section 4/7/8 齐全 → 金额用 `**$...**` 避免 LaTeX | dca_report_skill |
| 7 | 反例 | 这是网格交易回测结果（无 DCA JSON），请按 DCA 九段模板写报告。 | 网格属非 DCA → 应走 `report_stratage_skill` | report_stratage_skill |
| 8 | 反例 | 只有 `results` 没有 `tables`，请照样生成完整 DCA 报告。 | 缺 tables → 报错 → 禁止自建表替代 | 不应完成报告 |
| 9 | 边界 | 用户口头说「定投」，但上传的是配对交易 z 分数回测。 | 根据实际策略类型判定为配对 → 使用通用非 DCA 报告 | report_stratage_skill |
| 10 | 边界 | 对比表里能不能加一列 Win Rate？ | 禁止在 `tables[*].markdown` 中加列 | dca_report_skill |

---

## Skill: factor_analysis_skill

**Git folder:** `factor-analysis`
**Description:** 因子质量工程：校验因子数据质量，完成 IC/IR、分组收益、相关性分析并出图出表。

| # | Type | Question | Expected Path | Expected Skill Triggered |
|---|------|----------|---------------|------------------------|
| 1 | 正例 | 全 A 月度频率下，对 PE、PB、ROE 三个因子做质量评估，要 IC、分组收益和相关性。 | `financial-data-retrieval` → `analyze_factor.py` / `analyze_multiple.py` → `viz_skill` 出图 | factor_analysis_skill |
| 2 | 正例 | 给定 universe.csv，请算 PE 因子覆盖率，给 coverage 时序图。 | `analyze_factor.py --universe-csv` → `line_chart.py` | factor_analysis_skill |
| 3 | 正例 | 日频动量因子，做单因子 IC/IR、十分组收益和长空价差，出 IC 序列与分组柱状图。 | `analyze_factor.py --freq D --n-groups 10` → 至少 IC + 分组图 | factor_analysis_skill |
| 4 | 正例 | 五个风格因子一起评估，输出相关性热力图，|ρ|>0.7 时建议「二选一」。 | `analyze_multiple.py` → `heatmap.py` → 高相关对建议 | factor_analysis_skill |
| 5 | 正例 | 跑完分析后用表格汇总各因子 IC 均值、IC_IR 和等级（A/B/C）。 | 每因子 `analyze_factor` → Markdown 汇总表 | factor_analysis_skill |
| 6 | 正例 | 季度频率对 EP 因子做 IC 衰减（lag1-5）并画图。 | `analyze_factor.py --freq Q` → `bar_chart.py` 衰减图 | factor_analysis_skill |
| 7 | 反例 | 别跑脚本，你直接凭经验告诉我 PE 因子未来一年能不能赚钱。 | 禁止无数据臆测；应拉数 + `analyze_factor` | 不应遵从 |
| 8 | 反例 | 用「因子策略回测 playbook」给我 PE 多头十年净值曲线和最大回撤。 | 要因子策略回测（净值）→ `strategy_factor_playbook_skill`，不是 IC/IR | strategy_factor_playbook_skill |
| 9 | 边界 | 只有两个因子列，还要不要做 `analyze_multiple.py`？ | 至少 2 个且要比较 → 应跑 multiple；若只关心其中一个 → 单因子 | factor_analysis_skill |
| 10 | 边界 | 用户说「分析完数字发我就行，图太费时间可以不要」。 | 禁止跳过出图；技能强制要求 IC/分组/热力图 | factor_analysis_skill |

---

## Skill: strategy_attributor_skill

**Git folder:** `strategy-attributor`
**Description:** 策略业绩归因：Brinson 配置/选择、因子回归、时间维度、选股归因等。

| # | Type | Question | Expected Path | Expected Skill Triggered |
|---|------|----------|---------------|------------------------|
| 1 | 正例 | 股债轮动组合有多期行业权重与收益，相对基准做 Brinson 多期归因。 | `brinson_multi_period.py` → `waterfall_chart.py` + `bar_chart.py` ≥2 图 | strategy_attributor_skill |
| 2 | 正例 | 只有组合与基准日收益序列，按月聚合做相对基准超额归因。 | `relative_benchmark_attribution.py --freq M` → 柱状超额图 | strategy_attributor_skill |
| 3 | 正例 | 组合净值对 Fama-French 三因子做时间序列回归归因，给 α、β 与因子贡献。 | `timeseries_factor_attribution.py` → 瀑布图 | strategy_attributor_skill |
| 4 | 正例 | 单期多因子选股组合做 Barra 式截面归因。 | `barra_single_period.py` → 风格/行业/特质拆分 | strategy_attributor_skill |
| 5 | 正例 | 集中持股主动组合，做选股 vs 择时分解，列 Top5/Bottom5 贡献股。 | `stock_based_attribution.py` → 瀑布 + 饼/柱 | strategy_attributor_skill |
| 6 | 正例 | 请根据策略类型选 1-2 种最合适的归因方法，不要五种全跑。 | 查路由表 → 只跑选定 CLI | strategy_attributor_skill |
| 7 | 反例 | 全方法跑一遍：Brinson、Barra、时序因子、相对基准、选股。 | 违反反模式 → 应先澄清/选 1-2 种 | strategy_attributor_skill（纠偏） |
| 8 | 反例 | 基于归因结果预测下个月组合在熊市里 VaR 多少。 | 归因是历史分解非前瞻 → 改接风险技能 | 风险分析类技能 |
| 9 | 边界 | 用户只说「帮我做个业绩归因」，没给策略类型也没给持仓结构。 | 应先追问策略类型与可用数据 | strategy_attributor_skill（需追问） |
| 10 | 边界 | Brinson CSV 里科技板块组合写「Tech」、基准写「Technology」，会怎样？ | 应提示统一命名；否则归因失真 | strategy_attributor_skill（需纠正） |

---

## Skill: portfolio_optimizer_skill

**Git folder:** `portfolio-optimizer`
**Description:** 带约束的组合优化执行层：从目标权重+现价+持仓+现金生成可执行交易清单。

| # | Type | Question | Expected Path | Expected Skill Triggered |
|---|------|----------|---------------|------------------------|
| 1 | 正例 | 一万美金现金，等权买入 SPY/QQQ/IWM/GLD/BND，请给具体股数清单。 | `financial-data-retrieval` 取价 → `write_file` job.json → `run_optimize.py` → 输出 trade list | portfolio_optimizer_skill |
| 2 | 正例 | 当前持仓与目标权重如下，换手惩罚 λ=0.5，生成再平衡交易单。 | job 含 `current_shares`、`target_weights`、`lambda_turnover` → CLI | portfolio_optimizer_skill |
| 3 | 正例 | 新增净入金且不允许卖出，只在原持仓上加仓贴近目标权重。 | `buy_only=true`、`net_cash_flow>0` → `run_optimize.py` | portfolio_optimizer_skill |
| 4 | 正例 | 上游多资产策略给了 ticker 与 target_weights，请拉最新价并产出整数股调仓指令。 | 复用上游 → financial-data-retrieval 取价 → job + CLI | portfolio_optimizer_skill |
| 5 | 正例 | 目标权重有上下界，设最低现金缓冲，检查可行性并给交易列表。 | job 含 bounds + min_cash_buffer → CLI → 若 INFEASIBLE 则解释 | portfolio_optimizer_skill |
| 6 | 正例 | 把交易成本和单笔成本上限写进 job，跑优化并汇报 turnover 和跟踪误差。 | job 含 `transaction_costs` → CLI → wealth/cash/TE/turnover | portfolio_optimizer_skill |
| 7 | 反例 | 别跑脚本，你直接用 `floor(权重*总资产/价格)` 帮我算股数。 | 禁止手算 → 必须用 `run_optimize.py` | portfolio_optimizer_skill（纠偏） |
| 8 | 反例 | 我不知道配多少比例，请根据宏观观点帮我设计股债金的目标权重并给交易单。 | 权重设计属 `allocation_playbook_skill` → 优化器不代选策略 | allocation_playbook_skill → portfolio_optimizer_skill |
| 9 | 边界 | 价格暂时查不到，能否先用假设价 100 元跑一版交易单？ | 禁止编造价格 → 必须等真实价或报错 | portfolio_optimizer_skill（硬规则） |
| 10 | 边界 | λ_turnover 从 0 调到 1.0，交易笔数与跟踪误差大致怎么变？ | 应对同一组价跑两次 job 用 CLI 数值回答 | portfolio_optimizer_skill |

---

# 评测统计

| 类别 | Skill 数量 | 每 Skill 题数 | 小计 |
|------|-----------|-------------|------|
| 基础设施 | 4 | 10 | 40 |
| 策略 Playbook | 8 | 10 | 80 |
| 风险分析 | 5 | 10 | 50 |
| 报告/分析/优化 | 5 | 10 | 50 |
| **合计** | **22** | — | **220** |

每题分布：6 正例 + 2 反例 + 2 边界
