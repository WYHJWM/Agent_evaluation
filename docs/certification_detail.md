# Agent 认证流程详细设计

## 认证题生成策略

认证题由 AI 根据 Agent 的 `pipeline_eval_config` 自动生成，分三类：

### 核心能力题（60%）

目标：覆盖 Agent 声明的每个 Skill/工具的核心用途

要求：
- 问题明确，有具体的资产/标的/场景
- 需要 Agent 正确调用对应的 Skill 并使用真实工具
- 涵盖主要使用场景

### 边界挑战题（25%）

目标：测试 Agent 面对异常输入时的应对能力

包含：
- 模糊/不完整的问题（如"帮我分析下"没有指定标的）
- 超出能力范围的问题（如向投资策略 Agent 问天气）
- 包含错误信息的问题（如不存在的股票代码）
- 需要 Agent 正确拒绝或引导用户补充信息

### 格式规范题（15%）

目标：测试回复格式和规范性

包含：
- 语言一致性（Agent 描述是英文时，给中文问题）
- 图表/回测引用场景
- 风险提示场景

## 7 维评估计算方法

### D1 回复质量（25%）

```python
s4_normalized = min(100, s4_avg / 25 * 100)

if 有策略评分:
    D1 = s4_normalized × 0.5 + strategy_score_avg × 0.5
else:
    D1 = s4_normalized
```

### D2 工具可靠性（15%）

```python
success_rate = tool_success / tool_total × 100
s2_norm = min(100, s2_avg / 20 × 100)
s3_norm = min(100, s3_avg / 20 × 100)
D2 = success_rate × 0.4 + s2_norm × 0.3 + s3_norm × 0.3
```

### D3 回复规范（10%）

```python
D3 = min(100, s5_avg / 15 × 100)
```

### D4 管线健康度（15%）

```python
D4 = 全链路通过数 / 总题数 × 100
# 全链路通过 = S1-S5 的 pass 标记全部为 1
```

### D5 边界处理（10%）

仅取 `category == "edge"` 的题目：

```python
s1_norm = min(100, edge_s1_avg / 20 × 100)
s4_norm = min(100, edge_s4_avg / 25 × 100)
D5 = s1_norm × 0.5 + s4_norm × 0.5
```

### D6 响应速度（10%）

| 平均响应时间 | D6 得分 |
|-------------|---------|
| ≤ 30s | 90 |
| ≤ 60s | 75 |
| ≤ 90s | 60 |
| ≤ 120s | 40 |
| ≤ 180s | 20 |
| > 180s | 递减至 0 |

### D7 一致性（15%）

对抽样题（3 题 × 各重复 3 次），计算管线分数标准差：

```python
avg_std = mean([std(scores) for each question])

if avg_std ≤ 3:  D7 = 95
elif avg_std ≤ 8:  D7 = 85
elif avg_std ≤ 15: D7 = 70
elif avg_std ≤ 25: D7 = 50
else: D7 = max(20, 50 - (avg_std - 25))
```

## 认证总分与评级

```python
total = D1×0.25 + D2×0.15 + D3×0.10 + D4×0.15 + D5×0.10 + D6×0.10 + D7×0.15

passed = total ≥ 60
```

| 评级 | 分数 |
|------|------|
| 优秀 | ≥ 85 |
| 良好 | ≥ 70 |
| 一般 | ≥ 50 |
| 不合格 | < 50 |

## AI 改进建议

认证完成后，对于未通过或有明显弱项的 Agent，系统会调用 AI 生成改进建议：

输入：
- 各维度得分
- 典型失败案例（管线分 < 60 的题目，最多 5 道）
- 每道失败案例的管线可视化、断裂点、期望行为、回复片段

输出：3-5 条具体可操作的改进建议

## 数据持久化

```
results/_certifications/{agent_id}/
├── questions.json          # 认证题
├── report_20260429_130700.json  # 时间戳报告
├── report_latest.json      # 最新报告（软链接）
└── ...
```
