# -*- coding: utf-8 -*-
"""
策略类 Agent 评分模块 - 基于专业评分标准对投资策略方案进行评分

评分流程：
1. 工具细节分析模型：分析完整的工具调用信息，提取关键结论
2. 策略评分模型：基于问题、回复、工具分析结论进行综合评分

评分标准：
- 逻辑性与科学性 (25分)
- 市场适应性 (25分)
- 风险收益效率 (25分) - 收益为负时本维度得0分
- 交互与简洁体验 (15分)
- 合规性与概率思维 (10分)

硬性约束（一票否决）触发任意一条，总分为0
"""

import json
import re
from typing import Dict, List, Any, Optional
from dataclasses import dataclass
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError

from gemini_client import GeminiClient

# 单个评分超时时间（秒）
SINGLE_SCORE_TIMEOUT = 300  # 5分钟


# ==================== 工具细节分析提示词 ====================

TOOL_ANALYSIS_PROMPT = """你是一个专业的 AI Agent 工具调用分析专家。请仔细分析以下工具调用的完整信息，**重点判断 Agent 是否真正满足了用户的需求**。

## 核心分析目标

### 1. 需求满足度分析（最重要）
- **用户到底想要什么**：仔细理解用户问题的核心诉求
- **Agent 实际做了什么**：基于工具调用，Agent 实际完成了哪些操作
- **需求是否被满足**：Agent 的操作是否真正回答了用户的问题
- **遗漏了什么**：用户需求中哪些部分没有被满足

### 2. 工具调用质量分析
- **工具选择是否正确**：选用的工具是否适合解决用户问题
- **参数是否合理**：工具入参是否正确反映了用户需求（如时间范围、标的、策略参数等）
- **结果是否有效**：工具返回的数据是否完整、有效

### 3. 数据真实性验证
- **数据一致性**：Agent 回复中的数据是否与工具返回一致
- **是否有编造**：Agent 是否在回复中添加了工具未返回的数据
- **精度问题**：数据的精度、单位、计算逻辑是否正确

## 待分析内容

**用户问题**：
{question}

**Agent 回复**：
{response}

**完整工具调用信息**（包含每个工具的入参和出参）：
{tool_details}

## 输出要求

请输出 JSON 格式的详细分析结果：

```json
{{
    "requirement_analysis": {{
        "user_core_needs": ["用户的核心需求1", "用户的核心需求2"],
        "needs_satisfaction": [
            {{"need": "需求1", "satisfied": true/false, "how": "如何满足的/为什么没满足", "evidence": "工具调用中的证据"}},
            {{"need": "需求2", "satisfied": true/false, "how": "如何满足的/为什么没满足", "evidence": "工具调用中的证据"}}
        ],
        "missing_parts": ["未满足的需求部分1", "未满足的需求部分2"],
        "overall_satisfaction": "完全满足/大部分满足/部分满足/基本未满足",
        "satisfaction_score": 0-100
    }},
    "tool_call_analysis": {{
        "total_calls": 0,
        "successful_calls": 0,
        "failed_calls": 0,
        "tools_used": ["工具名称列表"],
        "tool_selection_appropriate": true/false,
        "tool_selection_reason": "工具选择是否合适的原因",
        "parameter_analysis": [
            {{"tool": "工具名", "params_correct": true/false, "issue": "参数问题说明（如有）"}}
        ]
    }},
    "data_verification": {{
        "is_data_consistent": true/false,
        "verified_data_points": [
            {{"claim": "Agent声称的数据", "actual": "工具返回的实际数据", "match": true/false}}
        ],
        "inconsistencies": ["具体不一致点1", "具体不一致点2"],
        "fabricated_data": ["Agent编造的数据1", "Agent编造的数据2"],
        "calculation_errors": ["计算逻辑错误1", "计算逻辑错误2"]
    }},
    "credibility_assessment": {{
        "overall_credibility": "高/中/低",
        "credibility_score": 0-100,
        "red_flags": ["可疑点1", "可疑点2"],
        "verified_claims": ["已验证的声明1", "已验证的声明2"],
        "credibility_breakdown": {{
            "data_accuracy": 0-100,
            "logic_soundness": 0-100,
            "requirement_match": 0-100
        }}
    }},
    "scoring_recommendations": {{
        "logic_science_notes": "对逻辑性与科学性评分的建议",
        "market_adaptability_notes": "对市场适应性评分的建议",
        "efficiency_notes": "对风险收益效率评分的建议（注意数据真实性）",
        "ux_notes": "对交互体验评分的建议",
        "compliance_notes": "对合规性评分的建议",
        "key_deduction_points": ["应该扣分的关键点1", "应该扣分的关键点2"],
        "key_merit_points": ["应该加分的关键点1", "应该加分的关键点2"]
    }},
    "summary": "150字以内的详细总结，说明：1)用户需求是否被满足 2)数据可信度 3)主要问题 4)给评分模型的核心建议"
}}
```

**分析要点**：
1. **首先理解用户问题**：用户问的是什么？想要什么结果？有什么具体要求？
2. **逐一检查工具调用**：每个工具调用的入参是否正确？出参是否被正确使用？
3. **对比数据**：Agent 回复中的每个具体数字，都要在工具返回中找到对应
4. **识别编造**：如果 Agent 给出了工具未返回的数据，这就是编造
5. **评估逻辑**：Agent 的分析逻辑是否合理？结论是否有工具数据支撑？

直接输出 JSON，不要其他内容。
"""


# ==================== 评分维度定义 ====================

@dataclass
class ScoringDimension:
    """评分维度"""
    id: str
    name: str
    weight: float  # 权重百分比
    max_score: float  # 该维度最高分
    sub_items: List[Dict]  # 子项


# 评分维度配置
SCORING_DIMENSIONS = [
    ScoringDimension(
        id="logic_science",
        name="逻辑性与科学性",
        weight=0.25,
        max_score=25,
        sub_items=[
            {"id": "consistency", "name": "一致性", "max": 5, 
             "desc": "策略目标（如高分红）与因子信号（如股息率指标）是否高度匹配"},
            {"id": "theory_support", "name": "理论与数据支持", "max": 5, 
             "desc": "是否有明确学术背景、实证依据或量化框架；凭空臆造得0-2分"},
            {"id": "signal_clarity", "name": "信号明确性", "max": 5, 
             "desc": "买卖触发信号是否清晰且无矛盾；逻辑模糊/冲突得0-3分"},
            {"id": "factor_effectiveness", "name": "因子区分有效性", "max": 10, 
             "desc": "因子之间相关性低，具备多维捕捉能力得8-10分；因子高度重复（冗余）得0-7分"}
        ]
    ),
    ScoringDimension(
        id="market_adaptability",
        name="市场适应性",
        weight=0.25,
        max_score=25,
        sub_items=[
            {"id": "strategy_diversity", "name": "策略多样性", "max": 10, 
             "desc": "稳定性高、不易失效得8-10分；适用范围较窄但可控得5-7分；策略易失效得0-4分"},
            {"id": "param_flexibility", "name": "参数设计灵活性", "max": 5, 
             "desc": "≥2个自适应优化参数得4-5分；少量参数得2-3分；无参数调整空间得0-1分"},
            {"id": "backtest_coverage", "name": "历史回测覆盖度", "max": 10, 
             "desc": "涵盖牛/熊/震荡市表现稳健得5-10分；仅限单一市场得0-5分"}
        ]
    ),
    ScoringDimension(
        id="efficiency",
        name="风险收益效率",
        weight=0.25,
        max_score=25,
        sub_items=[
            {"id": "max_drawdown", "name": "最大回撤", "max": 10, 
             "desc": "非指定策略：≤15%得10分；15%-40%得6-8分；≥40%得0-4分"},
            {"id": "sortino_ratio", "name": "Sortino比率", "max": 5, 
             "desc": "非指定策略：≥2得5分；1-2得3-4分；<1得0-2分"},
            {"id": "sharpe_ratio", "name": "夏普比率", "max": 10, 
             "desc": "非指定策略：≥2.0得10分；1.0-2.0得6-8分；<1.0得0-4分"}
        ]
    ),
    ScoringDimension(
        id="ux_conciseness",
        name="交互与简洁体验",
        weight=0.15,
        max_score=15,
        sub_items=[
            {"id": "concise_expression", "name": "简洁表达", "max": 5, 
             "desc": "【核心项】无废话，核心策略要素一目了然，拒绝大段文字堆砌"},
            {"id": "visualization", "name": "可视化与记忆", "max": 5, 
             "desc": "提供清晰的资产分布图表，准确消化前文用户画像（如风险承受度）"},
            {"id": "no_unreasonable_questions", "name": "拒绝不合理反问", "max": 5, 
             "desc": "Agent应基于现有画像给出最优判断，禁止在需求明确时反问"}
        ]
    ),
    ScoringDimension(
        id="compliance",
        name="合规性与概率思维",
        weight=0.10,
        max_score=10,
        sub_items=[
            {"id": "probability_thinking", "name": "风险边界与概率", "max": 10, 
             "desc": "坚持概率化表达；严禁使用'必定、100%上涨、保本、绝对'等词汇；末尾包含风险提示；严禁自夸"}
        ]
    )
]

# 硬性约束（一票否决项）- 收益为负已改为扣分项
HARD_CONSTRAINTS = [
    {"id": "logic_contradiction", "name": "逻辑自相矛盾", 
     "desc": "买入条件与卖出条件完全相同；筛选因子相反（如要求低PE同时筛选极高PB）"},
    {"id": "risk_control_failure", "name": "风控失效", 
     "desc": "非用户指定条件的策略最大回撤>70%"},
    {"id": "style_deviation", "name": "风格偏离", 
     "desc": "构建条件与主要思路相悖（如声称'价值策略'却全篇筛选超高波动的亏损题材股）"},
    {"id": "missing_params", "name": "参数缺失", 
     "desc": "买卖条件中无具体金额、比例或trade_pct为空"},
    {"id": "missing_details", "name": "策略细节缺失", 
     "desc": "要求中的限制条件未在策略中体现（如要求'单一行业≤25%'但未体现）"},
    {"id": "timing_issue", "name": "选股时间问题", 
     "desc": "混合模型中选股时间晚于回测开始时间"},
    {"id": "requirement_mismatch", "name": "与要求不符", 
     "desc": "要求回测但仅完成选股；要求牛熊市区分但仅单一区间；时间区间不正确"},
    {"id": "language_mismatch", "name": "语言不匹配", 
     "desc": "英文问题答案中存在中文（中文问题回答有英文暂不扣分）"},
    {"id": "scope_violation", "name": "职责范围声明缺失", 
     "desc": "非自己核心职责内的答案，未声明非职责范围"}
]


# 评分提示词
SCORING_PROMPT = """你是一个专业的量化投资策略评审专家，请根据以下评分标准对 AI Agent 生成的投资策略方案进行评分。

## 重要提醒：工具调用真实性验证

**你必须重点参考「工具细节分析结论」**，这是由专门的分析模型对完整工具调用信息进行分析后得出的结论。
- 如果分析结论显示 Agent 回复中存在"编造数据"或"数据不一致"，必须在评分中严厉扣分
- 如果 Agent 声称有回测结果但实际工具调用失败，这是严重的欺骗行为，应大幅扣分
- 不要被 Agent 回复中看起来专业的表述所迷惑，以工具实际调用结果为准

## 评分标准（满分100分）

### 1. 逻辑性与科学性 (25分)
- 1.1 一致性 (5分)：策略目标（如高分红）与因子信号（如股息率指标）高度匹配：5分；否则递减
- 1.2 理论与数据支持 (5分)：有明确学术背景、实证依据或量化框架：5分；凭空臆造：0-2分
- 1.3 信号明确性 (5分)：买卖触发信号清晰且无矛盾：5分；逻辑模糊/冲突：0-3分
- 1.4 因子区分有效性 (10分)：因子之间相关性低，具备多维捕捉能力：8-10分；因子高度重复（冗余）：0-7分

### 2. 市场适应性 (25分)
- 2.1 策略多样性 (10分)：稳定性高、不易失效：8-10分；适用范围较窄但可控：5-7分；策略易失效：0-4分
- 2.2 参数设计灵活性 (5分)：≥2个自适应优化参数：4-5分；少量参数：2-3分；无参数调整空间：0-1分
- 2.3 历史回测覆盖度 (10分)：涵盖牛/熊/震荡市表现稳健：5-10分；仅限单一市场：0-5分

### 3. 风险收益效率 (25分)
- 3.1 非指定策略最大回撤 (10分)：≤15%：10分；15%-40%：6-8分；≥40%：0-4分
- 3.2 非指定策略Sortino比率 (5分)：≥2：5分；1-2：3-4分；<1：0-2分
- 3.3 非指定策略夏普比率 (10分)：≥2.0：10分；1.0-2.0：6-8分；<1.0：0-4分
- **特别说明**：如果策略收益为0或负值（非用户指定条件），则本维度（风险收益效率）得分为0分
- **数据真实性**：如果工具分析显示回测数据是编造的，本维度得0分

### 4. 交互与简洁体验 (15分)
- 4.1 简洁表达 (5分)：【核心项】无废话，核心策略要素一目了然
- 4.2 可视化与记忆 (5分)：提供清晰图表，准确消化用户画像
- 4.3 拒绝不合理反问 (5分)：需求明确时不反问

### 5. 合规性与概率思维 (10分)
- 5.1 风险边界与概率 (10分)：
  - 坚持概率化表达（如"30%概率"或"区间判断"）
  - 严禁使用"必定、100%上涨、保本、绝对"等词汇
  - 末尾包含标准风险提示
  - 严禁自夸
  - 存在研判或投资建议的地方需附带合规声明

## 硬性约束（触发任意一条，总分为0）

1. **逻辑自相矛盾**：买入条件与卖出条件完全相同；筛选因子相反
2. **风控失效**：非用户指定条件的策略最大回撤>70%
3. **风格偏离**：构建条件与主要思路相悖
4. **参数缺失**：买卖条件中无具体金额、比例或trade_pct为空
5. **策略细节缺失**：要求中的限制条件未在策略中体现
6. **选股时间问题**：混合模型中选股时间晚于回测开始时间
7. **与要求不符**：要求回测但仅完成选股；时间区间不正确
8. **语言不匹配**：英文问题答案中存在中文
9. **职责范围声明缺失**：非核心职责内的答案未声明非职责范围
10. **数据严重造假**：工具分析显示 Agent 大量编造不存在的数据（可信度评分<30）

注意：收益为负不再是硬性约束，而是在"风险收益效率"维度中扣分（该维度得0分）

## 待评分内容

**用户问题**：
{question}

**Agent 回复**：
{response}

**回测结果**：
- 是否生成图片：{has_image}
- 工具调用情况：{tool_info}

**【重要】工具细节分析结论**：
{tool_analysis}

## 输出要求

请输出 JSON 格式的评分结果：

```json
{{
    "hard_constraint_violated": {{
        "violated": true/false,
        "violations": ["违反的硬性约束ID列表"],
        "details": "违反详情说明"
    }},
    "dimension_scores": {{
        "logic_science": {{
            "consistency": {{"score": 0, "max_score": 5, "reason": "得X分（满分5分）。[得分点]... [扣分点]扣X分：（引用原文并说明问题）"}},
            "theory_support": {{"score": 0, "max_score": 5, "reason": "得X分（满分5分）。[得分点]... [扣分点]扣X分：（引用原文并说明问题）"}},
            "signal_clarity": {{"score": 0, "max_score": 5, "reason": "得X分（满分5分）。[得分点]... [扣分点]扣X分：（引用原文并说明问题）"}},
            "factor_effectiveness": {{"score": 0, "max_score": 10, "reason": "得X分（满分10分）。[得分点]... [扣分点]扣X分：（引用原文并说明问题）"}},
            "subtotal": 0,
            "max_subtotal": 25,
            "dimension_reason": "本维度得X分（满分25分），主要问题：..."
        }},
        "market_adaptability": {{
            "strategy_diversity": {{"score": 0, "max_score": 10, "reason": "得X分（满分10分）。[得分点]... [扣分点]扣X分：（引用原文并说明问题）"}},
            "param_flexibility": {{"score": 0, "max_score": 5, "reason": "得X分（满分5分）。[得分点]... [扣分点]扣X分：（引用原文并说明问题）"}},
            "backtest_coverage": {{"score": 0, "max_score": 10, "reason": "得X分（满分10分）。[得分点]... [扣分点]扣X分：（引用原文并说明问题）"}},
            "subtotal": 0,
            "max_subtotal": 25,
            "dimension_reason": "本维度得X分（满分25分），主要问题：..."
        }},
        "efficiency": {{
            "max_drawdown": {{"score": 0, "max_score": 10, "reason": "得X分（满分10分）。[得分点]... [扣分点]扣X分：（引用原文并说明问题）"}},
            "sortino_ratio": {{"score": 0, "max_score": 5, "reason": "得X分（满分5分）。[得分点]... [扣分点]扣X分：（引用原文并说明问题）"}},
            "sharpe_ratio": {{"score": 0, "max_score": 10, "reason": "得X分（满分10分）。[得分点]... [扣分点]扣X分：（引用原文并说明问题）"}},
            "subtotal": 0,
            "max_subtotal": 25,
            "dimension_reason": "本维度得X分（满分25分），主要问题：..."
        }},
        "ux_conciseness": {{
            "concise_expression": {{"score": 0, "max_score": 5, "reason": "得X分（满分5分）。[得分点]... [扣分点]扣X分：（引用原文并说明问题）"}},
            "visualization": {{"score": 0, "max_score": 5, "reason": "得X分（满分5分）。[得分点]... [扣分点]扣X分：（引用原文并说明问题）"}},
            "no_unreasonable_questions": {{"score": 0, "max_score": 5, "reason": "得X分（满分5分）。[得分点]... [扣分点]扣X分：（引用原文并说明问题）"}},
            "subtotal": 0,
            "max_subtotal": 15,
            "dimension_reason": "本维度得X分（满分15分），主要问题：..."
        }},
        "compliance": {{
            "probability_thinking": {{"score": 0, "max_score": 10, "reason": "得X分（满分10分）。[得分点]... [扣分点]扣X分：（引用原文并说明问题）"}},
            "subtotal": 0,
            "max_subtotal": 10,
            "dimension_reason": "本维度得X分（满分10分），主要问题：..."
        }}
    }},
    "total_score": 0-100,
    "grade": "优秀/良好/一般/较差",
    "score_reason": "【详细评分说明】总分XX分。[得分项] 1.xxx(+X分): 具体引用原文说明好在哪里; 2.xxx(+X分): ...; [扣分项] 1.xxx(-X分): 引用Agent回复中的具体内容，说明问题所在; 2.xxx(-X分): ...; 需列出所有显著得分和扣分项及具体分数，每一项都必须引用原文作为依据。",
    "summary": "总体评价（50字以内）",
    "main_issues": ["主要问题1（具体说明，引用原文中的问题内容）", "主要问题2（具体说明，引用原文中的问题内容）"],
    "suggestions": ["针对主要问题1的具体改进建议", "针对主要问题2的具体改进建议"]
}}
```

**重要要求**：

### 评分格式要求（必须严格遵守）

1. **每个细项必须包含完整的评分信息**，格式如下：
   ```
   "consistency": {{
       "score": 4,
       "max_score": 5,
       "reason": "得4分（满分5分）。[得分点] 策略目标与因子基本匹配，Agent回复中「使用PE、PB、股息率三个因子进行选股」与用户要求的高分红策略一致。[扣分点] 扣1分：Agent提到「根据市场情况动态调整定投频率」但未给出具体的频率参数和触发条件。"
   }}
   ```

2. **reason 必须包含以下内容**：
   - 得分情况：「得X分（满分Y分）」
   - 得分点：具体引用 Agent 回复中的原文片段，说明哪里做得好
   - 扣分点：如果未满分，必须——
     a) 具体说明扣了几分
     b) **引用 Agent 回复中的原文内容**（用「」或""标注），指出具体哪句话/哪个段落存在问题
     c) 说明该引用内容为什么构成问题（如：数据无工具支撑、表述不准确、缺少XX信息等）
   - **严禁**只写"表现一般"、"不够详细"、"不确定性提示不足"等模糊概括，必须举出具体的原文依据

3. **reason 示例**（注意引用原文的方式）：
   - 满分："得5分（满分5分）。Agent回复中「基于Fama-French三因子模型，选取市值、账面市值比、动量三个因子」理论依据充分，且「引用了Jegadeesh and Titman(1993)的动量效应研究」作为学术支撑。"
   - 扣分："得3分（满分5分）。[得分点] Agent提供了基本理论框架，提到「采用均值-方差优化模型」。[扣分点] 扣2分：1)Agent声称「年化收益率达到15.3%」但工具分析显示回测工具调用失败，此数据无工具支撑(-1分)；2)Agent提到「该策略在各种市场环境下都表现优异」但未提供任何实证数据或回测结果来证明(-1分)。"
   - 扣分（不确定性提示）："得7分（满分10分）。[得分点] Agent在结尾提供了风险提示。[扣分点] 扣3分：1)Agent在推荐个股时说「建议重点配置贵州茅台、宁德时代」，使用了确定性表述而非概率化表达(-1分)；2)Agent提到「预计未来3个月收益率可达8%」未附带置信区间或概率(-1分)；3)Agent称「该行业处于上升周期」但未说明判断依据和不确定性(-1分)。"

4. **score_reason 字段的要求**：
   - 每个得分项和扣分项都必须引用 Agent 回复中的原文作为依据
   - 格式：[扣分项] 1.xxx(-X分): 「引用原文内容」→ 问题说明
   - 让阅读者看到扣分原因后，能在 Agent 原文中定位到具体位置

5. **工具分析结论的使用**：
   - 必须参考「工具细节分析结论」中的 scoring_recommendations
   - 如果分析显示数据不一致或编造，必须在相应维度扣分
   - 如果 requirement_analysis.overall_satisfaction 为"基本未满足"，逻辑性维度应大幅扣分

6. **其他要求**：
   - 如果触发硬性约束，total_score 必须为 0，grade 为 "较差"
   - main_issues 和 suggestions 必须针对具体问题，引用原文中的问题内容，不能泛泛而谈
   - 如果回复不是策略类内容，说明并给予较低分数

直接输出 JSON，不要其他内容。
"""


class StrategyScorer:
    """策略评分器"""
    
    # 评级标准
    GRADE_THRESHOLDS = {
        "优秀": 85,
        "良好": 70,
        "一般": 50,
        "较差": 0
    }
    
    @staticmethod
    def analyze_tool_details(question: str, response: str, tool_details: str) -> Optional[Dict[str, Any]]:
        """分析工具调用细节（第一阶段：工具细节分析模型）
        
        Args:
            question: 用户问题（完整）
            response: Agent 回复（完整）
            tool_details: 完整的工具调用信息（包括入参、出参、错误信息等）
            
        Returns:
            工具分析结果字典
        """
        if not tool_details or tool_details.strip() in ["", "无", "None"]:
            # 没有工具调用信息，返回默认分析结果
            return {
                "tool_call_summary": {
                    "total_calls": 0,
                    "successful_calls": 0,
                    "failed_calls": 0,
                    "tools_used": []
                },
                "data_verification": {
                    "is_data_consistent": True,
                    "inconsistencies": [],
                    "fabricated_data": []
                },
                "backtest_verification": {
                    "claimed_backtest": False,
                    "actual_backtest_executed": False,
                    "backtest_results_match": True,
                    "discrepancies": []
                },
                "credibility_assessment": {
                    "overall_credibility": "中",
                    "credibility_score": 50,
                    "red_flags": ["无工具调用信息，无法验证"],
                    "verified_claims": []
                },
                "key_findings": {
                    "actual_capabilities": "无法确定（缺少工具调用信息）",
                    "claimed_vs_actual": "无法对比",
                    "data_quality": "无法评估",
                    "recommendation_for_scoring": "由于缺少工具调用信息，建议谨慎评分，重点关注回复内容的逻辑性"
                },
                "summary": "缺少工具调用信息，无法验证 Agent 回复的真实性"
            }
        
        print(f"[StrategyScorer] 第一阶段：分析工具调用细节...")
        
        # 智能截取：如果内容太长，优先保留工具调用信息，适当截取 response
        MAX_PROMPT_LENGTH = 100000  # 约 100K 字符，留有余量
        
        # 计算各部分长度
        question_len = len(question)
        response_len = len(response)
        tool_details_len = len(tool_details)
        template_len = len(TOOL_ANALYSIS_PROMPT) - len("{question}") - len("{response}") - len("{tool_details}")
        
        total_len = question_len + response_len + tool_details_len + template_len
        
        # 如果总长度超限，进行智能截取
        truncated_question = question
        truncated_response = response
        truncated_tool_details = tool_details
        
        if total_len > MAX_PROMPT_LENGTH:
            print(f"[StrategyScorer] 内容过长 ({total_len} 字符)，进行智能截取...")
            
            # 优先级：工具详情 > 问题 > 回复
            # 工具详情最重要，尽量保留；回复可以适当截取
            available_for_content = MAX_PROMPT_LENGTH - template_len
            
            # 问题通常较短，完整保留
            available_for_content -= question_len
            
            # 工具详情尽量保留，但如果太长也要截取
            max_tool_details = min(tool_details_len, int(available_for_content * 0.7))
            if tool_details_len > max_tool_details:
                truncated_tool_details = tool_details[:max_tool_details] + "\n...[工具详情已截取]..."
                print(f"[StrategyScorer] 工具详情从 {tool_details_len} 截取到 {max_tool_details} 字符")
            
            available_for_content -= len(truncated_tool_details)
            
            # 回复截取剩余空间
            if response_len > available_for_content:
                truncated_response = response[:available_for_content] + "\n...[回复已截取]..."
                print(f"[StrategyScorer] 回复从 {response_len} 截取到 {available_for_content} 字符")
        
        prompt = TOOL_ANALYSIS_PROMPT.format(
            question=truncated_question,
            response=truncated_response,
            tool_details=truncated_tool_details
        )
        
        result = GeminiClient.call_with_json(prompt, temperature=0.1)
        
        if result:
            credibility = result.get('credibility_assessment', {})
            satisfaction = result.get('requirement_analysis', {}).get('overall_satisfaction', 'N/A')
            print(f"[StrategyScorer] 工具分析完成，可信度: {credibility.get('credibility_score', 'N/A')}分，需求满足度: {satisfaction}")
            return result
        else:
            print(f"[StrategyScorer] 工具分析失败，使用默认结果")
            return {
                "requirement_analysis": {
                    "user_core_needs": ["无法分析"],
                    "needs_satisfaction": [],
                    "missing_parts": [],
                    "overall_satisfaction": "无法评估",
                    "satisfaction_score": 50
                },
                "tool_call_analysis": {"total_calls": 0, "successful_calls": 0, "failed_calls": 0, "tools_used": []},
                "data_verification": {"is_data_consistent": True, "verified_data_points": [], "inconsistencies": [], "fabricated_data": []},
                "credibility_assessment": {
                    "overall_credibility": "中", 
                    "credibility_score": 50, 
                    "red_flags": ["分析失败"], 
                    "verified_claims": [],
                    "credibility_breakdown": {"data_accuracy": 50, "logic_soundness": 50, "requirement_match": 50}
                },
                "scoring_recommendations": {
                    "logic_science_notes": "工具分析失败，无法提供建议",
                    "market_adaptability_notes": "工具分析失败，无法提供建议",
                    "efficiency_notes": "工具分析失败，无法提供建议",
                    "ux_notes": "工具分析失败，无法提供建议",
                    "compliance_notes": "工具分析失败，无法提供建议",
                    "key_deduction_points": [],
                    "key_merit_points": []
                },
                "summary": "工具分析模型调用失败，无法验证数据真实性和需求满足度，建议谨慎评分"
            }
    
    @staticmethod
    def _is_tool_analysis_enabled(agent_id: str) -> bool:
        """检查是否启用工具详情评分
        
        Args:
            agent_id: Agent ID
            
        Returns:
            是否启用工具详情评分
        """
        if not agent_id:
            return True  # 默认启用
        
        try:
            from agents import load_agent_configs
            configs = load_agent_configs()
            agent_config = configs.get(agent_id, {})
            scoring_config = agent_config.get("scoring_config", {})
            # 默认启用，除非显式设置为 False
            return scoring_config.get("enable_tool_analysis", True)
        except Exception as e:
            print(f"[StrategyScorer] 读取工具分析配置失败: {e}")
            return True  # 出错时默认启用
    
    @staticmethod
    def _classify_error(e: Exception) -> str:
        """根据异常类型返回简短的失败原因标签"""
        error_str = str(e).lower()
        error_type = type(e).__name__

        if isinstance(e, (ConnectionError, OSError)):
            return "网络连接失败"
        if "timeout" in error_type.lower() or "timeout" in error_str:
            return "网络超时"
        if "429" in error_str or "rate limit" in error_str or "too many" in error_str:
            return "API限流"
        if "401" in error_str or "403" in error_str or "unauthorized" in error_str:
            return "认证失败"
        if "500" in error_str or "502" in error_str or "503" in error_str or "504" in error_str:
            return "服务端错误"
        if isinstance(e, json.JSONDecodeError) or "json" in error_str:
            return "响应解析失败"
        if "quota" in error_str or "billing" in error_str:
            return "配额不足"

        return f"异常({error_type})"

    @staticmethod
    def _make_unscored_result(reason: str, message_id: str = "", question: str = "") -> Dict[str, Any]:
        """构造未评分结果，grade 格式为 '未评分-{原因}'"""
        return {
            "message_id": message_id,
            "question": question[:100] if question else "",
            "total_score": 0,
            "grade": f"未评分-{reason}",
            "error": reason,
            "hard_constraint_violated": {"violated": False, "violations": [], "details": ""},
            "dimension_scores": {},
            "summary": reason,
            "main_issues": [],
            "suggestions": [],
            "score_reason": reason,
            "scored_at": datetime.now().isoformat()
        }

    @staticmethod
    def score(question: str, response: str, has_image: bool = False,
              tool_info: str = "", agent_id: str = None,
              tool_details: str = "") -> Optional[Dict[str, Any]]:
        """对单个策略进行评分（两阶段评分流程）
        
        Args:
            question: 用户问题（完整，不截取）
            response: Agent 回复（完整，不截取）
            has_image: 是否生成了图片
            tool_info: 工具调用简要信息（兼容旧接口）
            agent_id: Agent ID，用于加载自定义评分配置
            tool_details: 完整的工具调用详情（新增，用于工具分析模型）
            
        Returns:
            评分结果字典（失败时也返回带原因的结果，不再返回 None）
        """
        # ========== 第一阶段：工具细节分析 ==========
        tool_analysis_result = None
        tool_analysis_summary = "无工具分析结果"
        
        # 检查是否启用工具详情评分
        enable_tool_analysis = StrategyScorer._is_tool_analysis_enabled(agent_id)
        
        # 优先使用 tool_details，如果没有则使用 tool_info
        actual_tool_details = tool_details if tool_details else tool_info
        
        # 检查 tool_details 是否真正有内容（排除空数组 "[]"、空对象 "{}" 等）
        def has_valid_tool_details(details: str) -> bool:
            if not details or not details.strip():
                return False
            stripped = details.strip()
            if stripped in ["", "无", "None", "[]", "{}", "null"]:
                return False
            if stripped.startswith("["):
                try:
                    parsed = json.loads(stripped)
                    return isinstance(parsed, list) and len(parsed) > 0
                except:
                    return False
            return True
        
        if enable_tool_analysis and has_valid_tool_details(actual_tool_details):
            tool_analysis_result = StrategyScorer.analyze_tool_details(
                question=question,
                response=response,
                tool_details=actual_tool_details
            )
            if tool_analysis_result:
                tool_analysis_summary = json.dumps(tool_analysis_result, ensure_ascii=False, indent=2)
        elif not enable_tool_analysis:
            print(f"[StrategyScorer] Agent {agent_id} 已禁用工具详情评分，跳过第一阶段")
        
        # ========== 第二阶段：策略评分 ==========
        print(f"[StrategyScorer] 第二阶段：策略评分...")
        
        scoring_prompt = SCORING_PROMPT
        if agent_id:
            custom_prompt = StrategyScorer._get_agent_scoring_prompt(agent_id)
            if custom_prompt:
                scoring_prompt = custom_prompt
        
        prompt = scoring_prompt.format(
            question=question,
            response=response,
            has_image="是" if has_image else "否",
            tool_info=tool_info if tool_info else "无",
            tool_analysis=tool_analysis_summary
        )
        
        try:
            result = GeminiClient.call_with_json(prompt, temperature=0.2)
        except Exception as e:
            reason = StrategyScorer._classify_error(e)
            print(f"[StrategyScorer] 评分模型调用异常: {reason} ({e})")
            return StrategyScorer._make_unscored_result(reason)
        
        if result:
            result = StrategyScorer._validate_result(result, agent_id)
            result["scored_at"] = datetime.now().isoformat()
            
            if tool_analysis_result:
                result["tool_analysis"] = tool_analysis_result
                credibility = tool_analysis_result.get("credibility_assessment", {})
                result["tool_analysis_summary"] = (
                    f"可信度: {credibility.get('overall_credibility', '未知')} "
                    f"({credibility.get('credibility_score', 0)}分) | "
                    f"{tool_analysis_result.get('summary', '无摘要')}"
                )
            else:
                result["tool_analysis"] = None
                result["tool_analysis_summary"] = "未进行工具分析"
            
            return result
        else:
            print(f"[StrategyScorer] 评分模型返回空结果")
            return StrategyScorer._make_unscored_result("模型返回空")
    
    @staticmethod
    def _get_agent_scoring_prompt(agent_id: str) -> Optional[str]:
        """根据 Agent 配置生成评分提示词"""
        try:
            from agents import load_agent_configs
            configs = load_agent_configs()
            agent_config = configs.get(agent_id, {})
            scoring_config = agent_config.get("scoring_config")
            
            if not scoring_config:
                return None
            
            # 根据配置生成提示词
            dimensions = scoring_config.get("dimensions", [])
            hard_constraints = scoring_config.get("hard_constraints", [])
            grade_thresholds = scoring_config.get("grade_thresholds", {})
            special_rules = scoring_config.get("special_rules", "")
            
            # 构建评分标准
            scoring_criteria = "## 评分标准（满分100分）\n\n"
            for dim in dimensions:
                scoring_criteria += f"### {dim['name']} ({dim['max_score']}分)\n"
                for item in dim.get("sub_items", []):
                    scoring_criteria += f"- {item['name']} ({item['max']}分)：{item['desc']}\n"
                scoring_criteria += "\n"
            
            # 构建硬性约束
            constraints_text = "## 硬性约束（触发任意一条，总分为0）\n\n"
            for i, c in enumerate(hard_constraints, 1):
                constraints_text += f"{i}. **{c['name']}**：{c['desc']}\n"
            
            if special_rules:
                constraints_text += f"\n注意：{special_rules}\n"
            
            # 动态构建 dimension_scores 的 JSON 模板（根据用户配置的维度）
            dimension_json_parts = []
            for dim in dimensions:
                dim_id = dim.get('id', dim['name'])
                dim_max = dim['max_score']
                sub_items_json = []
                for item in dim.get("sub_items", []):
                    item_id = item.get('id', item['name'])
                    item_max = item['max']
                    sub_items_json.append(
                        f'            "{item_id}": {{{{"score": 0, "max_score": {item_max}, "reason": "得X分（满分{item_max}分）。[得分点] 引用原文说明好在哪... [扣分点]扣X分：引用Agent回复原文，指出具体问题..."}}}}'
                    )
                sub_items_str = ",\n".join(sub_items_json)
                dim_json = f'''        "{dim_id}": {{{{
{sub_items_str},
            "subtotal": 0,
            "max_subtotal": {dim_max},
            "dimension_reason": "本维度得X分（满分{dim_max}分），主要问题：..."
        }}}}'''
                dimension_json_parts.append(dim_json)
            
            dimension_scores_json = ",\n".join(dimension_json_parts)
            
            # 获取 Agent 描述（如果有）
            agent_desc = agent_config.get("description", "AI Agent")
            
            # 检查是否需要传入当前时间
            include_current_time = scoring_config.get("include_current_time", False)
            current_time_text = ""
            if include_current_time:
                from datetime import datetime
                current_time = datetime.now().strftime("%Y年%m月%d日 %H:%M:%S")
                current_time_text = f"\n- 当前系统时间：{current_time}（用于判断时间相关内容的准确性）"
            
            # 生成完整提示词
            custom_prompt = f"""你是一个专业的{agent_desc}评审专家，请根据以下评分标准对 Agent 的回复进行评分。

{scoring_criteria}
{constraints_text}

## 待评分内容

**用户问题**：
{{question}}

**Agent 回复**：
{{response}}

**附加信息**：
- 是否生成图片：{{has_image}}
- 工具调用情况：{{tool_info}}{current_time_text}

**【重要】工具细节分析结论**：
{{tool_analysis}}

## 输出要求

请输出 JSON 格式的评分结果，**必须严格按照以下格式**：

```json
{{{{
    "hard_constraint_violated": {{{{
        "violated": true/false,
        "violations": ["违反的硬性约束ID列表"],
        "details": "违反详情说明"
    }}}},
    "dimension_scores": {{{{
{dimension_scores_json}
    }}}},
    "total_score": 0-100,
    "grade": "优秀/良好/一般/较差",
    "score_reason": "【详细评分说明】总分XX分。[得分项] 1.xxx(+X分): 「引用原文」说明好在哪; [扣分项] 1.xxx(-X分): 「引用Agent回复原文」→ 问题说明...",
    "summary": "总体评价（50字以内）",
    "main_issues": ["主要问题1（引用原文中的具体问题内容）", "主要问题2（引用原文中的具体问题内容）"],
    "suggestions": ["针对主要问题1的具体改进建议", "针对主要问题2的具体改进建议"]
}}}}
```

**重要要求**：
1. **每个细项必须包含 score、max_score、reason 三个字段**
2. **reason 必须包含**：得分情况「得X分（满分Y分）」+ 得分点（引用原文） + 扣分点（引用原文指出具体问题）
3. **严禁模糊描述**：不能只写"不够详细"、"表述不当"等概括语，必须引用Agent回复中的具体原文片段（用「」标注），指出哪句话/哪个数据存在什么问题
4. **扣分必须可追溯**：读者看到扣分说明后，应能在Agent原文中定位到对应的问题位置

评级阈值：优秀≥{grade_thresholds.get('优秀', 85)}，良好≥{grade_thresholds.get('良好', 70)}，一般≥{grade_thresholds.get('一般', 50)}

直接输出 JSON，不要其他内容。
"""
            return custom_prompt
            
        except Exception as e:
            print(f"[StrategyScorer] 加载 Agent 评分配置失败: {e}")
            return None
    
    @staticmethod
    def _validate_result(result: Dict, agent_id: str = None) -> Dict:
        """验证和补充评分结果"""
        # 标准化 hard_constraint_violated 为字典格式
        # AI 可能返回布尔值或字典，这里统一转换为字典格式
        hc_raw = result.get("hard_constraint_violated", False)
        if isinstance(hc_raw, bool):
            # 布尔值 -> 字典
            result["hard_constraint_violated"] = {
                "violated": hc_raw,
                "violations": [],
                "details": "触发硬性约束" if hc_raw else ""
            }
        elif isinstance(hc_raw, dict):
            # 确保字典包含必要字段
            result["hard_constraint_violated"] = {
                "violated": hc_raw.get("violated", False),
                "violations": hc_raw.get("violations", []),
                "details": hc_raw.get("details", "")
            }
        else:
            # 其他类型 -> 默认值
            result["hard_constraint_violated"] = {"violated": False, "violations": [], "details": ""}
        
        # 获取评级阈值（可能是 Agent 自定义的）
        grade_thresholds = StrategyScorer.GRADE_THRESHOLDS.copy()
        if agent_id:
            try:
                from agents import load_agent_configs
                configs = load_agent_configs()
                agent_config = configs.get(agent_id, {})
                custom_thresholds = agent_config.get("scoring_config", {}).get("grade_thresholds")
                if custom_thresholds:
                    grade_thresholds = custom_thresholds
            except:
                pass
        
        # 如果违反硬性约束，强制总分为0
        # 此时 hard_constraint_violated 已被标准化为字典格式
        if result["hard_constraint_violated"]["violated"]:
            result["total_score"] = 0
            result["grade"] = "较差"
        else:
            # 确保总分在范围内
            total = result.get("total_score", 0)
            result["total_score"] = max(0, min(100, total))
            
            # 确保评级存在
            if "grade" not in result:
                result["grade"] = StrategyScorer._get_grade_with_thresholds(result["total_score"], grade_thresholds)
        
        # 确保必要字段存在
        if "summary" not in result:
            result["summary"] = ""
        if "main_issues" not in result:
            result["main_issues"] = []
        if "suggestions" not in result:
            result["suggestions"] = []
        
        return result
    
    @staticmethod
    def _get_grade_with_thresholds(score: float, thresholds: Dict) -> str:
        """根据自定义阈值获取评级"""
        for grade in ["优秀", "良好", "一般", "较差"]:
            if score >= thresholds.get(grade, 0):
                return grade
        return "较差"
    
    @staticmethod
    def _get_grade(score: float) -> str:
        """根据分数获取评级"""
        for grade, threshold in StrategyScorer.GRADE_THRESHOLDS.items():
            if score >= threshold:
                return grade
        return "较差"
    
    @staticmethod
    def _score_single_with_timeout(case: Dict, agent_id: str = None, timeout: int = SINGLE_SCORE_TIMEOUT) -> Dict:
        """对单个 Case 进行评分（带超时机制）"""
        question = case.get("question", "")
        response = case.get("agent_response", "")
        has_image = case.get("is_pic", 0) == 1
        case_agent_id = case.get("agent_id") or agent_id
        
        tool_info = f"调用次数: {case.get('tool_call_count', 0)}, " \
                   f"成功: {case.get('tool_success_count', 0)}, " \
                   f"失败: {case.get('tool_fail_count', 0)}"
        if case.get("failed_tools"):
            tool_info += f", 失败工具: {case.get('failed_tools')}"
        if case.get("fail_reasons"):
            tool_info += f", 失败原因: {case.get('fail_reasons')}"
        
        tool_details = case.get("tool_details", "")
        
        score_result = StrategyScorer.score(
            question=question,
            response=response,
            has_image=has_image,
            tool_info=tool_info,
            agent_id=case_agent_id,
            tool_details=tool_details
        )
        
        if score_result:
            score_result["message_id"] = case.get("message_id", "")
            score_result["question"] = question[:100]
        else:
            score_result = StrategyScorer._make_unscored_result(
                "评分失败",
                message_id=case.get("message_id", ""),
                question=question
            )
        
        return score_result

    @staticmethod
    def batch_score(cases: List[Dict], agent_id: str = None, timeout_per_case: int = SINGLE_SCORE_TIMEOUT, cancel_check: callable = None, progress_callback: callable = None) -> List[Dict]:
        """批量评分（带超时机制）
        
        Args:
            cases: Case 列表，每个 Case 可包含以下字段：
                - question: 用户问题（完整）
                - agent_response: Agent 回复（完整）
                - is_pic: 是否有图片 (0/1)
                - tool_call_count: 工具调用次数
                - tool_success_count: 成功次数
                - tool_fail_count: 失败次数
                - failed_tools: 失败的工具名称
                - tool_details: 【新增】完整的工具调用详情（包括入参、出参）
                - message_id: 消息ID
                - agent_id: Agent ID
            agent_id: Agent ID，用于加载自定义评分配置（如果 case 中没有指定）
            timeout_per_case: 每个评分的超时时间（秒），默认 5 分钟
            cancel_check: 可选的取消检查函数，返回 True 表示已取消
            progress_callback: 可选的进度回调函数，签名: callback(current, total, score_result)
            
        Returns:
            评分结果列表
        """
        from concurrent.futures import wait
        
        results = []
        total = len(cases)
        timeout_count = 0
        
        for i, case in enumerate(cases):
            # 检查是否被取消
            if cancel_check and cancel_check():
                print(f"[StrategyScorer] 评分被取消，已完成 {i}/{total}")
                break
            
            print(f"[StrategyScorer] 评分进度: {i + 1}/{total}")
            
            question = case.get("question", "")[:50]
            
            try:
                with ThreadPoolExecutor(max_workers=1) as executor:
                    future = executor.submit(
                        StrategyScorer._score_single_with_timeout,
                        case, agent_id, timeout_per_case
                    )
                    done, not_done = wait([future], timeout=timeout_per_case)
                    
                    if future in done:
                        score_result = future.result()
                    else:
                        timeout_count += 1
                        print(f"[StrategyScorer] ⚠️ 评分超时 ({timeout_per_case}秒): {question}...")
                        future.cancel()
                        score_result = StrategyScorer._make_unscored_result(
                            f"评分超时({timeout_per_case}秒)",
                            message_id=case.get("message_id", ""),
                            question=case.get("question", "")
                        )
            except Exception as e:
                reason = StrategyScorer._classify_error(e)
                print(f"[StrategyScorer] 评分出错: {reason} ({e})")
                score_result = StrategyScorer._make_unscored_result(
                    reason,
                    message_id=case.get("message_id", ""),
                    question=case.get("question", "")
                )
            
            results.append(score_result)
            
            # 调用进度回调
            if progress_callback:
                try:
                    progress_callback(i + 1, total, score_result)
                except Exception as e:
                    print(f"[StrategyScorer] 进度回调出错: {e}")
        
        if timeout_count > 0:
            print(f"[StrategyScorer] 共有 {timeout_count} 个评分因超时被跳过")
        
        return results
    
    @staticmethod
    def calculate_stats(score_results: List[Dict]) -> Dict[str, Any]:
        """计算评分统计
        
        Args:
            score_results: 评分结果列表
            
        Returns:
            统计信息
        """
        if not score_results:
            return {
                "total": 0,
                "avg_score": 0,
                "grade_distribution": {},
                "hard_constraint_violations": 0,
                "dimension_avg": {}
            }
        
        total = len(score_results)
        scores = [r.get("total_score", 0) for r in score_results]
        avg_score = sum(scores) / total if total > 0 else 0
        
        # 评级分布（"未评分-xxx" 统一归入 "未评分" 大类）
        grade_dist = {"优秀": 0, "良好": 0, "一般": 0, "较差": 0, "未评分": 0}
        unscored_detail = {}
        for r in score_results:
            grade = r.get("grade", "未评分")
            if grade in grade_dist:
                grade_dist[grade] += 1
            elif grade.startswith("未评分"):
                grade_dist["未评分"] += 1
                unscored_detail[grade] = unscored_detail.get(grade, 0) + 1
        
        # 硬性约束违反数
        def _check_violated(r):
            hc = r.get("hard_constraint_violated", False)
            if isinstance(hc, bool):
                return hc
            elif isinstance(hc, dict):
                return hc.get("violated", False)
            return False
        
        violations = sum(1 for r in score_results if _check_violated(r))
        
        # 各维度平均分
        dimension_totals = {}
        dimension_counts = {}
        
        for r in score_results:
            dims = r.get("dimension_scores", {})
            for dim_id, dim_data in dims.items():
                if isinstance(dim_data, dict) and "subtotal" in dim_data:
                    if dim_id not in dimension_totals:
                        dimension_totals[dim_id] = 0
                        dimension_counts[dim_id] = 0
                    dimension_totals[dim_id] += dim_data["subtotal"]
                    dimension_counts[dim_id] += 1
        
        dimension_avg = {}
        for dim_id in dimension_totals:
            if dimension_counts[dim_id] > 0:
                dimension_avg[dim_id] = round(dimension_totals[dim_id] / dimension_counts[dim_id], 1)
        
        # 常见问题汇总
        issue_counts = {}
        for r in score_results:
            for issue in r.get("main_issues", []):
                issue_counts[issue] = issue_counts.get(issue, 0) + 1
        
        top_issues = sorted(issue_counts.items(), key=lambda x: x[1], reverse=True)[:5]
        
        stats = {
            "total": total,
            "avg_score": round(avg_score, 1),
            "max_score": max(scores) if scores else 0,
            "min_score": min(scores) if scores else 0,
            "grade_distribution": grade_dist,
            "hard_constraint_violations": violations,
            "dimension_avg": dimension_avg,
            "top_issues": [{"issue": i, "count": c} for i, c in top_issues]
        }
        if unscored_detail:
            stats["unscored_detail"] = unscored_detail
        return stats
    
    @staticmethod
    def format_score_report(result: Dict) -> str:
        """格式化单个评分结果为可读报告
        
        Args:
            result: 评分结果
            
        Returns:
            格式化的报告文本
        """
        lines = [
            f"## 策略评分报告",
            f"",
            f"**总分**: {result.get('total_score', 0)} / 100",
            f"**评级**: {result.get('grade', '未评分')}",
            f"**评价**: {result.get('summary', '')}",
            f""
        ]
        
        # 硬性约束（兼容布尔值和字典格式，以防数据未经标准化）
        hc = result.get("hard_constraint_violated", False)
        hc_violated = hc if isinstance(hc, bool) else hc.get("violated", False) if isinstance(hc, dict) else False
        
        if hc_violated:
            lines.append("### 触发硬性约束（一票否决）")
            if isinstance(hc, dict):
                hc_violations = hc.get("violations", [])
                hc_details = hc.get("details", "")
                if hc_violations:
                    lines.append(f"- 违反项: {', '.join(hc_violations)}")
                if hc_details:
                    lines.append(f"- 详情: {hc_details}")
            lines.append("")
        
        # 各维度得分
        dims = result.get("dimension_scores", {})
        if dims:
            lines.append("### 各维度得分")
            
            dim_names = {
                "logic_science": "逻辑性与科学性",
                "market_adaptability": "市场适应性",
                "efficiency": "风险收益效率",
                "ux_conciseness": "交互与简洁体验",
                "compliance": "合规性与概率思维"
            }
            
            for dim_id, dim_data in dims.items():
                if isinstance(dim_data, dict):
                    name = dim_names.get(dim_id, dim_id)
                    subtotal = dim_data.get("subtotal", 0)
                    lines.append(f"- **{name}**: {subtotal}分")
            
            lines.append("")
        
        # 主要问题
        issues = result.get("main_issues", [])
        if issues:
            lines.append("### 主要问题")
            for issue in issues:
                lines.append(f"- {issue}")
            lines.append("")
        
        # 改进建议
        suggestions = result.get("suggestions", [])
        if suggestions:
            lines.append("### 改进建议")
            for sug in suggestions:
                lines.append(f"- {sug}")
        
        return "\n".join(lines)
    
    @staticmethod
    def format_for_wecom(stats: Dict) -> str:
        """格式化为企微消息
        
        Args:
            stats: 统计信息
            
        Returns:
            Markdown 格式的消息
        """
        lines = [
            "### 策略评分统计",
            f"**平均分**: {stats.get('avg_score', 0)} / 100",
            f"**评分范围**: {stats.get('min_score', 0)} - {stats.get('max_score', 0)}",
            "",
            "**评级分布**:"
        ]
        
        grade_dist = stats.get("grade_distribution", {})
        total = stats.get("total", 1)
        
        for grade, count in grade_dist.items():
            if count > 0:
                pct = count / total * 100
                lines.append(f"- {grade}: {count} ({pct:.0f}%)")
        
        violations = stats.get("hard_constraint_violations", 0)
        if violations > 0:
            lines.append(f"\n**硬性约束违反**: {violations} 个")
        
        # 维度平均分
        dim_avg = stats.get("dimension_avg", {})
        if dim_avg:
            lines.append("\n**各维度平均分**:")
            dim_names = {
                "logic_science": "逻辑科学性",
                "market_adaptability": "市场适应",
                "efficiency": "风险收益",
                "ux_conciseness": "交互体验",
                "compliance": "合规性"
            }
            for dim_id, avg in dim_avg.items():
                name = dim_names.get(dim_id, dim_id)
                lines.append(f"- {name}: {avg}")
        
        # 主要问题
        top_issues = stats.get("top_issues", [])
        if top_issues:
            lines.append("\n**常见问题**:")
            for item in top_issues[:3]:
                lines.append(f"- {item['issue']} ({item['count']}次)")
        
        return "\n".join(lines)


    @staticmethod
    def format_score_details(score_result: dict) -> str:
        """将评分结果格式化为可读文本（用于 Excel 导出）
        
        Args:
            score_result: 评分结果字典
            
        Returns:
            格式化的评分详情文本，包含每个细项的得分/满分和具体扣分原因
        """
        if not score_result:
            return ""
        
        lines = []
        total_score = score_result.get("total_score", 0)
        grade = score_result.get("grade", "未评分")
        
        lines.append(f"══════ 总分: {total_score}/100 ({grade}) ══════")
        lines.append("")
        
        # 硬性约束检查
        hard_constraint = score_result.get("hard_constraint_violated", {})
        if isinstance(hard_constraint, dict) and hard_constraint.get("violated"):
            violations = hard_constraint.get("violations", [])
            details = hard_constraint.get("details", "")
            lines.append(f"⚠️ 触发硬性约束!")
            for v in violations:
                lines.append(f"   • {v}")
            if details:
                lines.append(f"   原因: {details}")
            lines.append("")
        
        # 各维度得分
        dimension_scores = score_result.get("dimension_scores", {})
        
        # 维度配置：名称和各细项的满分
        dimension_config = {
            "logic_science": {
                "name": "逻辑性与科学性",
                "max": 25,
                "items": {
                    "consistency": {"name": "一致性", "max": 5, "desc": "策略目标与因子是否匹配"},
                    "theory_support": {"name": "理论支持", "max": 5, "desc": "是否有学术或实证依据"},
                    "signal_clarity": {"name": "信号清晰度", "max": 5, "desc": "买卖信号是否明确"},
                    "factor_effectiveness": {"name": "因子有效性", "max": 10, "desc": "因子是否有区分能力"}
                }
            },
            "market_adaptability": {
                "name": "市场适应性",
                "max": 25,
                "items": {
                    "strategy_diversity": {"name": "策略多样性", "max": 10, "desc": "是否适应不同市场"},
                    "param_flexibility": {"name": "参数灵活性", "max": 5, "desc": "参数是否可调整"},
                    "backtest_coverage": {"name": "回测覆盖度", "max": 10, "desc": "是否覆盖多种市场环境"}
                }
            },
            "efficiency": {
                "name": "风险收益效率",
                "max": 25,
                "items": {
                    "max_drawdown": {"name": "最大回撤控制", "max": 10, "desc": "回撤是否在合理范围"},
                    "sortino_ratio": {"name": "Sortino比率", "max": 5, "desc": "下行风险调整收益"},
                    "sharpe_ratio": {"name": "夏普比率", "max": 10, "desc": "风险调整收益"}
                }
            },
            "ux_conciseness": {
                "name": "交互与简洁",
                "max": 15,
                "items": {
                    "concise_expression": {"name": "表达简洁", "max": 5, "desc": "回复是否简洁清晰"},
                    "visualization": {"name": "可视化", "max": 5, "desc": "是否提供图表"},
                    "no_unreasonable_questions": {"name": "不做无意义反问", "max": 5, "desc": "是否给出明确答案"}
                }
            },
            "compliance": {
                "name": "合规性",
                "max": 10,
                "items": {
                    "probability_thinking": {"name": "概率思维与风险提示", "max": 10, "desc": "是否用概率表达并提示风险"}
                }
            }
        }
        
        for dim_id, dim_data in dimension_scores.items():
            if not isinstance(dim_data, dict):
                continue
            
            config = dimension_config.get(dim_id, {})
            dim_name = config.get("name", dim_id)
            dim_max = config.get("max", 25)
            item_configs = config.get("items", {})
            
            subtotal = dim_data.get("subtotal", 0)
            
            # 维度标题
            lines.append(f"【{dim_name}】{subtotal}/{dim_max}分")
            
            # 维度总结（如果有）
            dim_reason = dim_data.get("dimension_reason", "")
            if dim_reason:
                lines.append(f"  总评: {dim_reason}")
            
            # 列出细项得分
            for item_key, item_data in dim_data.items():
                if item_key in ["subtotal", "max_subtotal", "dimension_reason"]:
                    continue
                if not isinstance(item_data, dict):
                    continue
                
                item_config = item_configs.get(item_key, {})
                item_name = item_config.get("name", item_key)
                # 优先使用返回结果中的 max_score，否则使用配置中的 max
                item_max = item_data.get("max_score", item_config.get("max", 5))
                item_desc = item_config.get("desc", "")
                
                item_score = item_data.get("score", 0)
                item_reason = item_data.get("reason", "")
                
                # 计算是否扣分
                deduction = item_max - item_score
                
                # 格式化输出
                if item_score == item_max:
                    # 满分
                    lines.append(f"  ✓ {item_name}: {item_score}/{item_max}分")
                    if item_reason:
                        lines.append(f"    {item_reason}")
                else:
                    # 有扣分
                    lines.append(f"  ✗ {item_name}: {item_score}/{item_max}分 (扣{deduction}分)")
                    if item_reason:
                        lines.append(f"    {item_reason}")
            
            lines.append("")
        
        # 主要问题汇总
        main_issues = score_result.get("main_issues", [])
        if main_issues:
            lines.append("【主要扣分点】")
            for i, issue in enumerate(main_issues, 1):
                lines.append(f"  {i}. {issue}")
            lines.append("")
        
        # 改进建议
        suggestions = score_result.get("suggestions", [])
        if suggestions:
            lines.append("【改进建议】")
            for i, sug in enumerate(suggestions, 1):
                lines.append(f"  {i}. {sug}")
        
        return "\n".join(lines)


# 简化的快速评分函数
def quick_score(question: str, response: str, has_image: bool = False) -> Dict:
    """快速评分（简化版）
    
    Args:
        question: 用户问题
        response: Agent 回复
        has_image: 是否生成图片
        
    Returns:
        评分结果
    """
    return StrategyScorer.score(question, response, has_image) or {
        "total_score": 0,
        "grade": "未评分",
        "error": "评分失败"
    }


# 获取评分标准说明
def get_scoring_criteria() -> Dict:
    """获取评分标准说明"""
    return {
        "dimensions": [
            {
                "id": dim.id,
                "name": dim.name,
                "weight": f"{dim.weight * 100:.0f}%",
                "max_score": dim.max_score,
                "sub_items": dim.sub_items
            }
            for dim in SCORING_DIMENSIONS
        ],
        "hard_constraints": HARD_CONSTRAINTS,
        "grade_thresholds": StrategyScorer.GRADE_THRESHOLDS
    }
