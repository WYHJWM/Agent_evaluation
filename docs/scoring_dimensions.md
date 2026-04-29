# 策略评分维度配置说明

## 默认评分维度

策略评分器默认配置了 5 个评分维度，专为投资策略类 Agent 设计。

### 维度结构定义

每个维度由 `ScoringDimension` 定义：

```python
@dataclass
class ScoringDimension:
    id: str          # 维度唯一标识
    name: str        # 维度名称
    weight: float    # 权重百分比（0-1）
    max_score: float # 该维度最高分
    sub_items: List  # 细项列表
```

### 默认配置

#### 1. 逻辑性与科学性（25 分）

| 细项 | 满分 | 评判标准 |
|------|------|---------|
| 一致性 | 5 | 策略目标与因子信号是否高度匹配 |
| 理论与数据支持 | 5 | 是否有学术背景/实证依据/量化框架 |
| 信号明确性 | 5 | 买卖触发信号是否清晰且无矛盾 |
| 因子区分有效性 | 10 | 因子之间相关性低，具备多维捕捉能力 |

#### 2. 市场适应性（25 分）

| 细项 | 满分 | 评判标准 |
|------|------|---------|
| 策略多样性 | 10 | 稳定性高、不易失效 |
| 参数设计灵活性 | 5 | ≥2个自适应优化参数 |
| 历史回测覆盖度 | 10 | 涵盖牛/熊/震荡市表现稳健 |

#### 3. 风险收益效率（25 分）

| 细项 | 满分 | 评判标准 |
|------|------|---------|
| 最大回撤 | 10 | ≤15% 满分；15-40% 6-8分；≥40% 0-4分 |
| Sortino 比率 | 5 | ≥2 满分；1-2 3-4分；<1 0-2分 |
| 夏普比率 | 10 | ≥2.0 满分；1.0-2.0 6-8分；<1.0 0-4分 |

**特殊规则**：策略收益为 0 或负值时，本维度得 0 分

#### 4. 交互与简洁体验（15 分）

| 细项 | 满分 | 评判标准 |
|------|------|---------|
| 简洁表达 | 5 | 核心策略要素一目了然，拒绝堆砌 |
| 可视化与记忆 | 5 | 清晰图表，准确消化用户画像 |
| 拒绝不合理反问 | 5 | 需求明确时不反问 |

#### 5. 合规性与概率思维（10 分）

| 细项 | 满分 | 评判标准 |
|------|------|---------|
| 风险边界与概率 | 10 | 概率化表达；禁止"必定/保本/绝对"；含风险提示 |

## 自定义评分配置

每个 Agent 可以在 `scoring_config` 中自定义：

```json
{
  "scoring_config": {
    "enable_tool_analysis": true,
    "include_current_time": false,
    "dimensions": [
      {
        "id": "custom_dim_1",
        "name": "自定义维度",
        "max_score": 30,
        "sub_items": [
          {"id": "sub1", "name": "子项1", "max": 15, "desc": "评判标准描述"},
          {"id": "sub2", "name": "子项2", "max": 15, "desc": "评判标准描述"}
        ]
      }
    ],
    "hard_constraints": [
      {"id": "custom_rule", "name": "自定义规则", "desc": "触发条件描述"}
    ],
    "grade_thresholds": {"优秀": 90, "良好": 75, "一般": 55, "较差": 0},
    "special_rules": "额外的评分注意事项"
  }
}
```

当 Agent 配置了自定义 `scoring_config` 时，系统会自动根据配置：
1. 生成对应的评分 Prompt（含自定义维度和约束）
2. 生成匹配的 JSON 输出模板
3. 使用自定义的评级阈值

## 两阶段评分的工具分析

### 第一阶段输出结构

```json
{
  "requirement_analysis": {
    "user_core_needs": ["需求1", "需求2"],
    "needs_satisfaction": [...],
    "overall_satisfaction": "完全满足/大部分满足/部分满足/基本未满足",
    "satisfaction_score": 0-100
  },
  "data_verification": {
    "is_data_consistent": true/false,
    "fabricated_data": ["编造的数据1"],
    "calculation_errors": ["计算错误1"]
  },
  "credibility_assessment": {
    "overall_credibility": "高/中/低",
    "credibility_score": 0-100,
    "red_flags": ["可疑点1"]
  },
  "scoring_recommendations": {
    "logic_science_notes": "对各维度的建议",
    "key_deduction_points": ["应扣分的点"],
    "key_merit_points": ["应加分的点"]
  }
}
```

### 第一阶段对第二阶段的影响

1. `credibility_score < 30` → 触发硬性约束"数据严重造假"→ 总分 0
2. `overall_satisfaction == "基本未满足"` → 逻辑性维度大幅扣分
3. `fabricated_data` 非空 → 风险收益效率维度得 0 分
4. `scoring_recommendations` 的具体建议会被第二阶段 AI 参考
