# 管线评估详细设计

## 设计原则

1. **结果导向**：不因"工具都调了"就给高分。最终回复跑题的 Agent，S4 应该得低分
2. **交叉验证**：用户问了 3 个点，Agent 只回答了 1 个，S4/S5 不应超过 50%
3. **因果级联**：上游失败时，下游标记为"受上游影响"（cascaded），不重复惩罚
4. **找到根因**：识别第一个出问题的环节（first_break）
5. **引用证据**：每个环节的 reasoning 必须引用具体证据

## S3 混合评分机制

S3 工具执行的评分采用 **代码客观分 + AI 主观分** 混合：

```
S3_final = S3_code × 0.4 + S3_ai × 0.6
```

- **S3_code**：基于工具成功率（success_count / total_count × 20）
- **S3_ai**：AI 评判工具参数正确性和数据相关性

这样设计是因为：
- 纯代码分只看成功率，不看"参数传对没有"
- 纯 AI 分可能过于主观
- 混合后既有硬数据兜底，又有主观判断补充

## S4 独立验证机制

S4 分析质量是最重要的环节，因此增加独立验证：

```
if abs(主评分 - 独立验证分) / 25 > 0.3:
    S4_final = min(主评分, 独立验证分)  # 取低分
else:
    S4_final = 主评分  # 一致，保持原分
```

独立验证的 Prompt 只传入「用户问题 + Agent 回复」，不传工具调用信息，避免"因为工具调了所以回复应该没问题"的偏见。

## 失败类型体系

每个环节有细分的失败类型，用于漏斗分析时定位问题根因：

| 环节 | 失败类型 | 含义 |
|------|---------|------|
| S1 | scope_miss | 理解了主题但遗漏约束条件 |
| S1 | intent_mismatch | 核心意图有偏差 |
| S1 | total_miss | 完全误解 |
| S2 | tool_missing | 该用的工具没用 |
| S2 | tool_wrong | 用错了工具 |
| S2 | no_tool_call | 应调用但完全未调用 |
| S2 | tool_redundant | 调了不必要的工具 |
| S3 | tool_error | 工具报错/超时 |
| S3 | param_error | 参数传递错误 |
| S3 | data_irrelevant | 数据与问题不相关 |
| S3 | data_empty | 工具返回空数据 |
| S4 | off_topic | 答非所问 |
| S4 | shallow | 分析肤浅 |
| S4 | fabrication | 数据编造 |
| S4 | incomplete | 回答不完整 |
| S5 | format_poor | 格式混乱 |
| S5 | language_mismatch | 语言不一致 |
| S5 | missing_elements | 缺少必要要素 |

## 漏斗统计

`aggregate_funnel()` 方法对批量结果做漏斗分析：

- **cumulative_pass**：到该环节为止所有环节都通过的数量
- **leakage**：相邻两环节之间的流失率
- **biggest_leak**：最大漏点（最需要改进的环节）
- **first_break_distribution**：首次断裂点分布
- **failure_type_distribution**：各环节失败类型分布
