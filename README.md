# Agent Evaluation — AI Agent 自动化评估体系

> 一套完整的 AI Agent 质量评估框架，覆盖 **执行管线评估**、**策略质量评分**、**Agent 上线认证** 和 **Skill 路由评测** 四大场景。

---

## 目录

- [1. 体系总览](#1-体系总览)
- [2. 模块详解](#2-模块详解)
  - [2.1 管线评估 PipelineEvaluator](#21-管线评估-pipelineevaluator)
  - [2.2 策略评分 StrategyScorer](#22-策略评分-strategyscorer)
  - [2.3 Agent 认证 AgentCertifier](#23-agent-认证-agentcertifier)
  - [2.4 Skill 路由评测 SkillEvalAPI](#24-skill-路由评测-skillevalapi)
- [3. 体系架构图](#3-体系架构图)
- [4. 数据流与调用关系](#4-数据流与调用关系)
- [5. 评测题库说明](#5-评测题库说明)
- [6. 目录结构](#6-目录结构)

---

## 1. 体系总览

本项目实现了一套 **分层递进** 的 AI Agent 评估体系，从不同维度衡量 Agent 的质量：

| 评估层级 | 模块 | 目的 | 类比 |
|---------|------|------|------|
| **L1 — 原子指标** | `PipelineEvaluator` | 单次回答的执行链路质量（5 个环节逐一打分） | 相当于"单元测试" |
| **L1 — 原子指标** | `StrategyScorer` | 投资策略类回答的专业质量（5 个维度 + 硬性约束） | 相当于"专业评审" |
| **L2 — 综合体检** | `AgentCertifier` | Agent 上线前的全面认证（7 维雷达图 + 一致性验证） | 相当于"上线前验收" |
| **L3 — 专项评测** | `SkillEvalAPI` | Skill 路由准确性（是否触发了正确的 Skill） | 相当于"路由集成测试" |

**核心设计理念：**

1. **AI 驱动评估**：评分由大模型完成，通过精心设计的 Prompt 模板 + 结构化 JSON 输出确保一致性
2. **多维度交叉验证**：管线评估有 S4 独立验证、S3 代码/AI 混合分，防止 AI 自评偏差
3. **漏斗分析**：批量评估后可看到"100 个问题在哪个环节最容易出问题"
4. **可扩展**：评分维度、权重、Prompt 均可通过 Agent 配置自定义

---

## 2. 模块详解

### 2.1 管线评估 PipelineEvaluator

> 📄 **文件：** `evaluation/pipeline_evaluator.py`

#### 是什么

评估 Agent 从接收用户问题到输出回复的 **5 个执行环节**，找出"在哪一步断了"：

```
用户问题 → S1 意图理解 → S2 工具选择 → S3 工具执行 → S4 分析质量 → S5 回复完整 → 最终回复
```

#### 评估环节详解

| 环节 | 名称 | 满分 | 通过阈值 | 评估内容 |
|------|------|------|---------|---------|
| S1 | 意图理解 | 20 | 12 | Agent 是否正确理解了用户问题？有没有理解偏差？ |
| S2 | 工具选择 | 20 | 12 | 是否选择了正确的工具/skill？有没有遗漏关键工具？ |
| S3 | 工具执行 | 20 | 12 | 工具参数是否正确？返回数据是否与问题相关？ |
| S4 | 分析质量 | 25 | 15 | 最终回复是否真正回答了用户问题？数据是否有深度分析？ |
| S5 | 回复完整 | 15 | 9 | 回复结构是否清晰？语言是否正确？是否包含风险提示？ |

#### 核心设计

- **S3 混合评分**：代码客观分（工具成功率）占 40% + AI 主观分占 60%，防止纯 AI 评分偏差
- **S4 独立验证**：用一个独立的短 Prompt 只看"问题+回复"再打一次分，如果与主评偏差超过 30%，取低分
- **断裂点标记**：自动找到第一个失败的环节（first_break），后续失败标记为"级联"
- **失败类型分类**：每个环节有细分的失败类型，如 S2 的 `tool_missing`、`tool_wrong`、`no_tool_call` 等

#### 输出示例

```
意图理解 ✓ → 工具选择 ✓ → 工具执行 ✗ → 分析质量 ↓ → 回复完整 ↓
                              ↑ 断裂点：参数错误
```

#### 批次漏斗统计

对一批评估结果可以做漏斗分析，看每个环节的通过率和流失率：

```
S1-意图理解  ████████████████████████████░░  95/100 (95%)
S2-工具选择  ██████████████████████████░░░░  88/100 (88%)
                  ↓ 流失 7% (7个)
S3-工具执行  ████████████████████░░░░░░░░░░  70/100 (70%)
                  ↓ 流失 20% (18个) ← 最大漏点
S4-分析质量  ██████████████████░░░░░░░░░░░░  62/100 (62%)
S5-回复完整  ████████████████░░░░░░░░░░░░░░  55/100 (55%)
```

---

### 2.2 策略评分 StrategyScorer

> 📄 **文件：** `evaluation/strategy_scorer.py`

#### 是什么

专门针对 **投资策略类** 回答的评分器，采用 **两阶段评分** 流程：

```
阶段一：工具细节分析模型 → 验证数据真实性、需求满足度
                ↓
阶段二：策略评分模型 → 基于分析结论进行多维度打分
```

#### 评分维度（满分 100 分）

| 维度 | 权重 | 满分 | 评估重点 |
|------|------|------|---------|
| 逻辑性与科学性 | 25% | 25 | 策略目标与因子匹配度、理论支持、信号清晰度、因子有效性 |
| 市场适应性 | 25% | 25 | 策略多样性、参数灵活性、回测覆盖度 |
| 风险收益效率 | 25% | 25 | 最大回撤、Sortino 比率、夏普比率 |
| 交互与简洁体验 | 15% | 15 | 简洁表达、可视化、不做无意义反问 |
| 合规性与概率思维 | 10% | 10 | 概率化表达、风险提示、禁止自夸 |

#### 硬性约束（一票否决 → 总分 0）

触发以下任一条件，总分直接归零：

1. 逻辑自相矛盾（买入条件 = 卖出条件）
2. 风控失效（非用户指定策略最大回撤 > 70%）
3. 风格偏离（声称"价值策略"却筛选高波动亏损股）
4. 参数缺失（无具体金额/比例）
5. 与用户要求不符（要求回测但只完成选股）
6. 数据严重造假（可信度评分 < 30）
7. ...等共 10 条

#### 两阶段设计的原因

**为什么不直接评分？**

单纯看 Agent 回复可能被"看起来专业的表述"欺骗。第一阶段的工具细节分析会：
- 验证 Agent 声称的回测数据是否有工具调用支撑
- 检查回复中的数据是否与工具返回一致
- 识别 Agent 编造的数据

**第一阶段输出** 会作为第二阶段评分的"重要参考"。如果发现数据造假，第二阶段会在相应维度严厉扣分。

#### 评级标准

| 评级 | 分数范围 | 含义 |
|------|---------|------|
| 优秀 | ≥ 85 | 策略质量优异，可作为参考案例 |
| 良好 | ≥ 70 | 质量不错，有小的改进空间 |
| 一般 | ≥ 50 | 基本可用，但有明显不足 |
| 较差 | < 50 | 质量较差，需要重大改进 |

---

### 2.3 Agent 认证 AgentCertifier

> 📄 **文件：** `evaluation/agent_certifier.py`

#### 是什么

Agent **上线前的全面体检**，通过 7 个维度的雷达图评估 Agent 是否达到上线标准。

#### 认证流程（4 步）

```
Step 0: 确认 Agent 信息
  ↓ 从 agent_config 提取 description、skills、tools
Step 1: AI 生成认证题
  ↓ 按 6:2.5:1.5 比例生成核心能力题、边界挑战题、格式规范题
Step 2: 执行认证跑批
  ↓ 逐题调用 Agent，收集结果 + 一致性重测（同题跑 3 次）
Step 3: 多维度评估 + 生成报告
  ↓ 7 维加权总分 ≥ 60 分为通过
```

#### 7 维评估体系

| 维度 | 权重 | 评估内容 | 数据来源 |
|------|------|---------|---------|
| D1 回复质量 | 25% | 回答是否正确 | S4 分数 + 策略评分 |
| D2 工具可靠性 | 15% | 工具选择与执行是否正确 | 工具成功率 + S2/S3 分数 |
| D3 回复规范 | 10% | 格式、语言、合规性 | S5 分数 |
| D4 管线健康度 | 15% | S1-S5 全链路是否都通过 | 全通过率 |
| D5 边界处理 | 10% | 模糊/超范围问题的应对 | 边界题的 S1/S4 表现 |
| D6 响应速度 | 10% | 响应延迟是否合理 | 平均响应时间 |
| D7 一致性 | 15% | 同题多次结果是否稳定 | 管线分标准差 |

#### 认证题生成

AI 自动生成三类认证题：

- **核心能力题**（60%）：覆盖每个 Skill/工具的核心用途
- **边界挑战题**（25%）：模糊输入、超范围问题、错误信息
- **格式规范题**（15%）：语言一致性、图表引用、风险提示

#### 一致性评估（D7）

参考 Anthropic 评估规范，对 3 个抽样题各重复执行 3 次，计算管线分标准差：

| 标准差 | 一致性评分 | 含义 |
|--------|---------|------|
| ≤ 3 | 95 分 | 极其稳定 |
| ≤ 8 | 85 分 | 稳定 |
| ≤ 15 | 70 分 | 基本稳定 |
| ≤ 25 | 50 分 | 波动较大 |
| > 25 | 20-50 分 | 严重不稳定 |

#### 认证结果

```json
{
  "total_score": 78.5,
  "grade": "良好",
  "passed": true,
  "dimensions": {
    "d1_answer_quality": {"score": 82, "label": "回复质量", "detail": "..."},
    "d2_tool_reliability": {"score": 90, "label": "工具可靠性", "detail": "..."},
    ...
  },
  "ai_suggestions": "1. 建议在 prompt 中强调... 2. 建议增加..."
}
```

---

### 2.4 Skill 路由评测 SkillEvalAPI

> 📄 **文件：** `evaluation/skill_eval_api.py`
> 📄 **题库：** `test_suites/skill_eval_test_suite.md`

#### 是什么

评测 Skill Agent 的 **路由准确性**——当用户提出一个问题时，Agent 是否触发了正确的 Skill。

**与管线评估的区别：** 管线评估关注"回答质量"，Skill 评测关注"路由正确性"。

#### 评测流程

```
1. 解析 Markdown 题库 → 结构化数据
2. 逐题发送给 Agent（通过 AITest.process_single_question）
3. 收集实际触发的 Skill 和调用的工具
4. AI 裁判对比 actual vs expected → pass / partial / fail
5. 汇总报告（按 Skill、按题型）
```

#### 题目类型

每个 Skill 的题目分为三类：

| 题型 | 占比 | 含义 | 判定规则 |
|------|------|------|---------|
| **正例** | 60% | 应该触发该 Skill 的问题 | 实际触发包含期望 Skill → pass |
| **反例** | 20% | 不应该触发该 Skill 的问题 | 正确路由到其他 Skill → pass |
| **边界** | 20% | 模糊地带的问题 | 路由到任一合理 Skill → pass |

#### AI 裁判机制

使用独立的 AI 裁判（低温度 0.1）来判定路由是否正确：

```
输入：用户问题 + 期望 Skill + 实际触发的 Skill + Agent 回复摘要
输出：{"skill_match": "pass|partial|fail", "reason": "判定理由"}
```

#### 报告维度

评测完成后输出多维度报告：

- **总体通过率**：pass / partial / fail 数量和占比
- **按题型统计**：正例/反例/边界各自的通过率
- **按 Skill 统计**：每个 Skill 的通过率和最常见错误模式
- **错误模式 Top10**：最频繁的"期望 A → 实际 B"路由错误

#### API 端点

| 端点 | 方法 | 功能 |
|------|------|------|
| `/api/skill-eval/parse` | POST | 解析 Markdown 题库 |
| `/api/skill-eval/start` | POST | 启动评测任务 |
| `/api/skill-eval/status/<id>` | GET | 查询评测进度 |
| `/api/skill-eval/report/<id>` | GET | 获取评测报告 |
| `/api/skill-eval/stop/<id>` | POST | 停止评测任务 |
| `/api/skill-eval/history` | GET | 历史评测列表 |

---

## 3. 体系架构图

```
┌─────────────────────────────────────────────────────────────┐
│                      评估体系全景                             │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  ┌─────────────────────────────────────────────────────┐    │
│  │              L3: Skill 路由评测                       │    │
│  │  ┌────────────┐    ┌──────────┐    ┌────────────┐   │    │
│  │  │ Markdown   │ →  │  Agent   │ →  │ AI 裁判    │   │    │
│  │  │ 题库解析   │    │  调用    │    │ 路由判定   │   │    │
│  │  └────────────┘    └──────────┘    └────────────┘   │    │
│  └─────────────────────────────────────────────────────┘    │
│                                                             │
│  ┌─────────────────────────────────────────────────────┐    │
│  │              L2: Agent 上线认证                       │    │
│  │  ┌────────────┐    ┌──────────┐    ┌────────────┐   │    │
│  │  │ AI 生成    │ →  │  跑批    │ →  │ 7 维评估   │   │    │
│  │  │ 认证题     │    │  执行    │    │ 雷达图     │   │    │
│  │  └────────────┘    └──────────┘    └────────────┘   │    │
│  └──────────────────────────┬──────────────────────────┘    │
│                             │ 依赖                          │
│  ┌──────────────────────────┴──────────────────────────┐    │
│  │              L1: 原子评估指标                         │    │
│  │  ┌──────────────────┐    ┌──────────────────────┐   │    │
│  │  │  PipelineEval    │    │  StrategyScorer      │   │    │
│  │  │  管线评估 S1-S5  │    │  策略评分 5 维+硬约束│   │    │
│  │  │                  │    │                      │   │    │
│  │  │  · S1 意图理解   │    │  · 逻辑科学性 25分   │   │    │
│  │  │  · S2 工具选择   │    │  · 市场适应性 25分   │   │    │
│  │  │  · S3 工具执行   │    │  · 风险收益   25分   │   │    │
│  │  │  · S4 分析质量   │    │  · 交互体验   15分   │   │    │
│  │  │  · S5 回复完整   │    │  · 合规性     10分   │   │    │
│  │  └──────────────────┘    └──────────────────────┘   │    │
│  └─────────────────────────────────────────────────────┘    │
│                                                             │
│  ┌─────────────────────────────────────────────────────┐    │
│  │              基础设施层                                │    │
│  │  · AITest: 统一的 Agent 调用与日志采集               │    │
│  │  · AIClient: 大模型调用封装（评分/裁判/建议生成）     │    │
│  │  · agent_config: Agent 配置（skills、tools、评估开关）│    │
│  └─────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────┘
```

---

## 4. 数据流与调用关系

### 4.1 日常跑批流程

```
用户问题
  ↓
AITest.process_single_question()
  ├── SSE 调用 Agent → 获取回复 + 工具调用日志
  ├── [可选] StrategyScorer.score() → 策略评分
  └── [可选] PipelineEvaluator.evaluate() → 管线评估
         ├── 主 AI 评估（S1-S5）
         ├── S3 代码基础分（工具成功率）
         └── S4 独立验证（问题+回复 → 独立打分）
              ↓
         write_to_out() → 写入 s*_score, pipeline_* 等字段
              ↓
         Excel 导出 / 统计 / 周报
```

### 4.2 Agent 认证流程

```
选择待认证 Agent
  ↓
AgentCertifier.generate_questions()
  ↓ AI 生成认证题（core/edge/format 三类）
  ↓ 保存到 questions.json（可人工微调）
  ↓
对每道题 → AITest.process_single_question()
  ↓ 收集结果（含 pipeline_score, strategy_score, s*_score 等）
  ↓
一致性检测：抽样 3 题 × 各跑 3 次
  ↓
AgentCertifier.evaluate(results, questions, consistency_data)
  ├── D1: 基于 S4 + 策略评分
  ├── D2: 基于工具成功率 + S2/S3
  ├── D3: 基于 S5
  ├── D4: 基于 S1-S5 全通过率
  ├── D5: 基于边界题的 S1/S4
  ├── D6: 基于响应时间
  ├── D7: 基于管线分标准差
  └── AI 生成改进建议
       ↓
  认证报告 JSON（总分 + 7 维 + 逐题明细 + 建议）
```

### 4.3 Skill 评测流程

```
上传 Markdown 评测集
  ↓
parse_test_suite() → 结构化数据
  ↓
选择要评测的 Skill
  ↓
_run_eval_task() 后台线程逐题执行
  ├── AITest.process_single_question() → 获取实际 skill/tool 调用
  └── judge_single_result() → AI 裁判判定 pass/partial/fail
       ↓
_aggregate_report()
  ├── 总体通过率
  ├── 按题型统计
  ├── 按 Skill 统计
  └── 错误模式 Top10
```

---

## 5. 评测题库说明

> 📄 **文件：** `test_suites/skill_eval_test_suite.md`

评测题库是人工编写的标准化测试集，当前版本覆盖：

| 类别 | Skill 数量 | 每 Skill 题数 | 小计 |
|------|-----------|-------------|------|
| 基础设施类 | 4 | 10 | 40 |
| 策略 Playbook 类 | 8 | 10 | 80 |
| 风险分析类 | 5 | 10 | 50 |
| 报告/分析/优化类 | 5 | 10 | 50 |
| **合计** | **22** | — | **220** |

每题分布：**6 正例 + 2 反例 + 2 边界**

#### 题库格式

```markdown
## Skill: general_quant_skill

**Git folder:** `general_quant_skill`
**Description:** 通过 quant_toolkit.py 执行收益/风险指标、回测统计等定量计算

| # | Type | Question | Expected Path | Expected Skill Triggered |
|---|------|----------|---------------|------------------------|
| 1 | 正例 | 请用工具算这只股票近三年的夏普... | Read → Shell quant_toolkit.py | general_quant_skill |
| 7 | 反例 | 只要画折线图，不要算指标 | Read charts.md → line_chart.py | viz_skill |
| 9 | 边界 | 算夏普并生成回撤图 | quant + viz 串联 | general_quant_skill + viz_skill |
```

---

## 6. 目录结构

```
Agent_evaluation/
├── README.md                              # 本文档
├── evaluation/                            # 评估模块代码
│   ├── __init__.py
│   ├── pipeline_evaluator.py              # L1: 管线评估（S1-S5）
│   ├── strategy_scorer.py                 # L1: 策略评分（5 维 + 硬约束）
│   ├── agent_certifier.py                 # L2: Agent 认证（7 维雷达图）
│   └── skill_eval_api.py                  # L3: Skill 路由评测
├── test_suites/                           # 评测题库
│   └── skill_eval_test_suite.md           # Skill 评测标准题库（22 skill × 10 题）
├── slack_integration/                     # 🆕 Slack AI助理集成
│   ├── README.md                          # Slack集成完整文档
│   ├── app.py                             # Flask服务器主程序
│   ├── requirements.txt                   # Python依赖
│   ├── .env.example                       # 环境变量模板
│   ├── Dockerfile                         # Docker镜像配置
│   ├── docker-compose.yml                 # Docker Compose配置
│   ├── deploy.sh                          # 一键部署脚本
│   ├── deploy_guide.md                    # 详细部署指南
│   ├── FAQ.md                             # 常见问题解答
│   ├── test_bot.py                        # 本地测试工具
│   └── advanced_features.py               # 高级功能模块
└── docs/                                  # 补充文档
    ├── pipeline_eval_detail.md            # 管线评估详细设计
    ├── certification_detail.md            # 认证流程详细设计
    └── scoring_dimensions.md              # 评分维度配置说明
```

---

## 7. Slack AI助理集成 🆕

> 📄 **完整文档：** `slack_integration/README.md`

本项目新增了一个完整的 Slack AI 助理集成模块，可以将任意 AI 模型（OpenAI、Claude等）集成到 Slack 中，实现智能对话助手功能。

### 主要特性

- ✅ 自动响应 Slack 私信和频道消息
- ✅ 支持多种 AI 模型（OpenAI GPT-4、Claude、国内 AI 服务）
- ✅ 保持对话上下文记忆
- ✅ 支持 Slash 命令（如 `/clear` 清空对话历史）
- ✅ 完整的错误处理和日志记录
- ✅ 提供多种部署方案（Railway、Docker、云服务器）
- ✅ 一键部署脚本和详细部署指南

### 快速开始

```bash
# 1. 进入Slack集成目录
cd slack_integration

# 2. 安装依赖
pip install -r requirements.txt

# 3. 配置环境变量
cp .env.example .env
# 编辑 .env 文件，填入您的 Slack Bot Token 和 AI API 密钥

# 4. 启动服务器
python app.py
```

### 部署选项

| 部署方式 | 难度 | 适用场景 | 文档 |
|---------|------|---------|------|
| Railway.app | ⭐ 简单 | 快速部署、无需服务器管理 | [部署指南](slack_integration/deploy_guide.md) |
| Docker | ⭐⭐ 中等 | 熟悉容器化、需要环境隔离 | [README](slack_integration/README.md) |
| 云服务器 | ⭐⭐⭐ 较难 | 完全控制、长期运行 | [部署指南](slack_integration/deploy_guide.md) |
| 一键脚本 | ⭐ 简单 | Ubuntu/Debian服务器 | `bash deploy.sh` |

### 文档资源

- **[README.md](slack_integration/README.md)** - 功能介绍、快速开始、API文档
- **[deploy_guide.md](slack_integration/deploy_guide.md)** - 详细的分步部署指南
- **[FAQ.md](slack_integration/FAQ.md)** - 常见问题解答和故障排查
- **[advanced_features.py](slack_integration/advanced_features.py)** - 高级功能示例代码

### 使用场景

- **团队协作助手**：回答技术问题、提供代码建议
- **客户支持**：自动回复常见问题
- **知识库查询**：快速检索公司文档和知识
- **工作流自动化**：触发任务、生成报告
- **学习助手**：解答学习问题、推荐资源

---

## 附录：关键配置字段

每个 Agent 在 `agent_config` 中有以下评估相关配置：

```python
{
    "pipeline_eval_config": {
        "enabled": True,            # 是否启用管线评估
        "skills_and_tools": [       # Skill/工具清单（供 AI 评估参考）
            {
                "type": "skill",
                "name": "general_quant_skill",
                "desc": "通用量化计算",
                "sub_tools": ["quant_toolkit.py"]
            },
            {
                "type": "tool",
                "name": "get_current_time",
                "desc": "获取当前时间"
            }
        ]
    },
    "scoring_config": {             # 策略评分自定义配置
        "enable_tool_analysis": True,
        "dimensions": [...],        # 自定义评分维度
        "hard_constraints": [...],  # 自定义硬性约束
        "grade_thresholds": {"优秀": 85, "良好": 70, "一般": 50}
    },
    "capabilities": {
        "is_skill_agent": True,     # 是否为 Skill Agent
        "has_tool_calls": True,     # 是否有工具调用
        "has_backtest": True        # 是否支持回测
    }
}
```
