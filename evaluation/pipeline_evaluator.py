# -*- coding: utf-8 -*-
"""
通用管线评估模块 - AI 驱动的 Agent 执行管线质量评估

评估 Agent 从接收问题到输出回复的 5 个执行环节：
  S1 意图理解   - Agent 是否正确理解了用户问题
  S2 工具选择   - 是否选择了正确的工具/skill
  S3 工具执行   - 工具是否成功返回有效数据
  S4 分析质量   - 是否基于数据做了高质量分析
  S5 回复完整   - 回复是否结构化、完整、合规

核心设计：
- 单次 AI 调用评估全部 5 个环节
- 动态注入 agent_config 上下文（description、skills_and_tools 等），AI 自动适配
- 输出断裂点标记 + 级联标记，一眼看出"哪一步断了"
- 批次漏斗统计，看出"100 个问题哪个环节最容易出问题"
"""

import json
from typing import Dict, List, Any, Optional
from datetime import datetime

from gemini_client import AIClient

EVAL_TIMEOUT = 300  # 单次评估超时 5 分钟

STAGE_ORDER = ["s1", "s2", "s3", "s4", "s5"]

STAGE_META = {
    "s1": {"name": "意图理解", "label": "S1-意图理解", "max_score": 20},
    "s2": {"name": "工具选择", "label": "S2-工具选择", "max_score": 20},
    "s3": {"name": "工具执行", "label": "S3-工具执行", "max_score": 20},
    "s4": {"name": "分析质量", "label": "S4-分析质量", "max_score": 25},
    "s5": {"name": "回复完整", "label": "S5-回复完整", "max_score": 15},
}

PASS_THRESHOLDS = {
    "s1": 12, "s2": 12, "s3": 12, "s4": 15, "s5": 9
}

GRADE_THRESHOLDS = {"优秀": 85, "良好": 70, "一般": 50, "较差": 0}

S3_CODE_WEIGHT = 0.4
S3_AI_WEIGHT = 0.6

S4_DIVERGENCE_THRESHOLD = 0.3

FAILURE_TYPES = {
    "s1": ["none", "scope_miss", "intent_mismatch", "total_miss"],
    "s2": ["none", "tool_missing", "tool_wrong", "no_tool_call", "tool_redundant"],
    "s3": ["none", "tool_error", "param_error", "data_irrelevant", "data_empty"],
    "s4": ["none", "off_topic", "shallow", "fabrication", "incomplete"],
    "s5": ["none", "format_poor", "language_mismatch", "missing_elements"],
}

FAILURE_TYPE_LABELS = {
    "none": "无故障",
    "scope_miss": "范围遗漏", "intent_mismatch": "意图偏差", "total_miss": "完全误解",
    "tool_missing": "工具遗漏", "tool_wrong": "工具选错", "no_tool_call": "未调用工具", "tool_redundant": "冗余调用",
    "tool_error": "工具报错", "param_error": "参数错误", "data_irrelevant": "数据不相关", "data_empty": "数据为空",
    "off_topic": "答非所问", "shallow": "分析肤浅", "fabrication": "数据编造", "incomplete": "回答不完整",
    "format_poor": "格式混乱", "language_mismatch": "语言不一致", "missing_elements": "要素缺失",
}

# ==================== AI Prompt 模板 ====================

PIPELINE_EVAL_PROMPT = """你是一个严格的 AI Agent 执行管线评估专家。你的核心职责是找出 Agent 的问题，而不是轻易给高分。

**评估原则：宁可严格也不放水。只有真正无可挑剔的执行才配得上高分。**

## Agent 背景
{agent_context}

## 执行证据
{evidence}

## 评估任务

请严格从以下 5 个维度评估。你必须把"用户问题"当作需求文档，把"Agent 回复"当作交付物，逐条对照检查。

### S1 意图理解 (0-20分)
**核心检验：对比"用户问题"和"Agent 实际行为"，看 Agent 是否理解对了。**
- Agent 的工具调用参数、回复内容是否对准了用户真正要问的东西？
- 有没有理解偏差？比如用户问 A 股票，Agent 去分析了 B 股票；用户要回测，Agent 只做了分析。
- 18-20: 完全理解，行为和回复完全对准用户需求
- 12-17: 基本理解主要意图，但有细节遗漏（如忽略时间范围、忽略特定要求）
- 6-11: 核心意图有偏差，回复方向部分跑偏
- 0-5: 严重误解，回复与用户问题基本无关
- **failure_type**: none=无问题, scope_miss=理解了主题但遗漏约束条件, intent_mismatch=核心意图有偏差, total_miss=完全误解

### S2 工具/Skill 选择 (0-20分)
**核心检验：为了正确回答这个问题，需要哪些工具/skill？Agent 是否都用了？有没有用错？**
- 对照"可用 Skill/工具"列表，判断选择是否合理
- 关键遗漏（应该用但没用的）必须严重扣分
- 18-20: 选择完全正确，无遗漏无冗余
- 12-17: 主要工具选对，但有轻微遗漏或冗余
- 6-11: 关键工具遗漏或选错
- 0-5: 完全没有调用工具（但应该调用）或严重选错
- **failure_type**: none=无问题, tool_missing=该用的工具没用, tool_wrong=用错了工具, no_tool_call=应调用但完全未调用, tool_redundant=调用了不必要的工具

### S3 工具执行质量 (0-20分)
**核心检验：工具返回的数据是否与用户问题相关？参数是否正确？**
注意：工具是否成功执行（有无报错）由系统自动判断，你只需要关注以下主观判断：
- 工具的入参是否正确传递了用户意图（如正确的市场、时间范围、标的等）？
- 返回的数据是否真正是用户需要的（比如用户问苹果公司，工具返回的是不是苹果公司的数据）？
- 18-20: 参数正确，返回数据完全对应用户需求
- 12-17: 主要参数正确，数据基本相关，个别小偏差
- 6-11: 关键参数错误或返回数据与用户需求不匹配
- 0-5: 参数严重错误或返回完全无关数据
- **failure_type**: none=无问题, tool_error=工具报错/超时, param_error=参数传递错误(如查错了市场/标的), data_irrelevant=执行成功但数据与问题不相关, data_empty=工具返回空数据

### S4 分析/产出质量 (0-25分)
**核心检验：最终回复是否真正回答了用户的问题？这是最关键的环节。**
严格对照用户原始问题，逐项检查：
- 用户问的每个要点，回复中是否都有对应的回答？
- 回复中的数据是否来自工具返回（而非编造）？
- 分析是否有逻辑深度，还是只是把工具数据重复了一遍？
- 如果用户要求了具体格式/内容（如回测、估值、对比），回复是否满足了？
- **如果 Agent 看起来调用了工具但回复内容跑题、答非所问、遗漏核心要求，必须严重扣分**
- 22-25: 深度回答了用户所有问题点，数据驱动，逻辑严密
- 15-21: 回答了大部分问题点，基本数据驱动
- 8-14: 回答肤浅，遗漏了用户的重要要求，或分析与问题关联弱
- 0-7: 答非所问，未回答用户核心问题，或大量编造
- **failure_type**: none=无问题, off_topic=回复与问题不相关/答非所问, shallow=分析肤浅只是复述数据, fabrication=回复包含编造数据, incomplete=遗漏用户的重要问题点

### S5 回复完整性 (0-15分)
**核心检验：回复作为最终交付物的质量。**
- 结构是否清晰？是否包含风险提示、数据来源引证、图表引用等必要元素？
- 语言是否与用户问题语言一致（用户用中文问，回复是否是中文）？
- 是否有明显遗漏的必要内容？
- 13-15: 回复完整、结构清晰、要素齐全、语言正确
- 9-12: 基本完整，缺少个别要素
- 5-8: 明显不完整，或语言不一致
- 0-4: 严重缺失
- **failure_type**: none=无问题, format_poor=结构混乱/格式差, language_mismatch=回复语言与用户不一致, missing_elements=缺少必要要素(如风险提示/数据来源)

## 关键评估原则

1. **结果导向**：不要因为"工具都调了"就给高分。必须验证最终回复是否真正回答了用户的问题。一个调了很多工具但回复跑题的 Agent，S4 应该得低分
2. **交叉验证**：将用户问题的每个要点与 Agent 回复逐条对比。用户问了 3 个点，Agent 只回答了 1 个，那 S4/S5 不应该超过 50%
3. **因果级联**：上游环节失败时，下游环节标记为"受上游影响"
4. **找到根因**：识别第一个出问题的环节（first_break）
5. **引用证据**：每个环节的 reasoning 必须引用具体证据（用户原文、工具名、回复原文片段等）
6. **不要做好人**：如果回复质量一般，就给一般的分。60 分的执行不要给 90 分

## 输出格式

直接输出 JSON，不要其他内容：

```json
{{{{
    "s1_intent": {{{{
        "score": 0,
        "failure_type": "none",
        "reasoning": "评估说明，引用具体证据"
    }}}},
    "s2_tool_selection": {{{{
        "score": 0,
        "failure_type": "none",
        "reasoning": "评估说明，引用具体证据"
    }}}},
    "s3_tool_execution": {{{{
        "score": 0,
        "failure_type": "none",
        "reasoning": "评估说明，引用具体证据（只评估参数正确性和数据相关性）"
    }}}},
    "s4_analysis_quality": {{{{
        "score": 0,
        "failure_type": "none",
        "reasoning": "评估说明，引用具体证据"
    }}}},
    "s5_response_completeness": {{{{
        "score": 0,
        "failure_type": "none",
        "reasoning": "评估说明，引用具体证据"
    }}}},
    "pipeline_summary": "一句话总结：管线在哪个环节出了什么问题（或全部通过）"
}}}}
```"""

S4_VERIFY_PROMPT = """你是一个严格的回复质量检查员。请**仅根据**用户问题和 Agent 回复，判断回复是否真正回答了用户的问题。

不要考虑工具调用过程，不要因为"Agent 可能做了什么"而给分，只看最终回复本身。

## 用户问题
{question}

## Agent 回复
{response}
{expected_section}
## 评分标准 (0-25分)
- 22-25: 完整、准确地回答了用户所有问题点，逻辑清晰，数据充分
- 15-21: 回答了大部分问题点，但有轻微遗漏或深度不足
- 8-14: 回答肤浅，遗漏重要要求，或部分跑题
- 0-7: 答非所问，未回答用户核心问题，或内容明显错误

直接输出 JSON：
```json
{{{{"score": 0, "reasoning": "简要说明判断依据"}}}}
```"""

STAGE_KEY_MAP = {
    "s1": "s1_intent",
    "s2": "s2_tool_selection",
    "s3": "s3_tool_execution",
    "s4": "s4_analysis_quality",
    "s5": "s5_response_completeness",
}


class PipelineEvaluator:
    """AI 驱动的通用管线评估器"""

    def __init__(self, agent_config: Dict[str, Any]):
        self.agent_config = agent_config

    # ==================== 入口判断 ====================

    @staticmethod
    def should_evaluate(agent_config: Dict[str, Any]) -> bool:
        """判断该 Agent 是否需要管线评估"""
        caps = agent_config.get("capabilities", {})
        if caps.get("is_master_agent") or caps.get("is_coordinator_agent"):
            return False
        if not caps.get("has_tool_calls", False):
            return False

        eval_config = agent_config.get("pipeline_eval_config", {})
        if isinstance(eval_config, dict) and eval_config.get("enabled") is False:
            return False

        return True

    # ==================== 核心评估 ====================

    def evaluate(self, out: Dict[str, Any]) -> Dict[str, Any]:
        """管线评估入口：主 AI 评估 + S3 代码打底 + S4 独立验证"""
        try:
            expected_behavior = out.get("expected_behavior", "")
            agent_context = self._build_agent_context()
            evidence = self._build_evidence(out, expected_behavior=expected_behavior)

            prompt = PIPELINE_EVAL_PROMPT.format(
                agent_context=agent_context,
                evidence=evidence,
            )

            print(f"[PipelineEval] 开始管线评估，prompt 长度: {len(prompt)}")
            result = AIClient.call_with_json(prompt, temperature=0.1)

            if not result:
                print(f"[PipelineEval] AI 调用失败，返回默认结果")
                return self._default_result("AI 调用失败")

            s3_code_score = self._calc_s3_code_score(out)
            if s3_code_score is not None:
                print(f"[PipelineEval] S3 代码基础分: {s3_code_score}")

            s4_verify_score = self._verify_s4(out, expected_behavior)
            if s4_verify_score is not None:
                print(f"[PipelineEval] S4 独立验证分: {s4_verify_score}")

            return self._validate_and_enrich(
                result, s3_code_score=s3_code_score, s4_verify_score=s4_verify_score
            )

        except Exception as e:
            print(f"[PipelineEval] 评估异常: {e}")
            return self._default_result(f"评估异常: {e}")

    # ==================== S3 代码评分 ====================

    @staticmethod
    def _calc_s3_code_score(out: Dict[str, Any]) -> Optional[float]:
        """基于工具调用硬数据计算 S3 基础分，返回 None 表示无数据（由 AI 全权负责）"""
        total = out.get("tool_call_count", 0)
        if not isinstance(total, (int, float)) or total <= 0:
            return None

        success = out.get("tool_success_count", 0)
        if not isinstance(success, (int, float)):
            success = 0

        success_rate = min(success / total, 1.0)
        max_score = STAGE_META["s3"]["max_score"]
        return round(success_rate * max_score, 1)

    # ==================== S4 独立验证 ====================

    def _verify_s4(self, out: Dict[str, Any], expected_behavior: str = "") -> Optional[float]:
        """用独立短 prompt 验证 S4，只看问题+回复，不看工具信息"""
        question = out.get("question", "") or out.get("agent_request", "")
        response = out.get("agent_response", "")
        if not question or not response:
            return None

        expected_section = ""
        if expected_behavior:
            expected_section = f"\n## 期望行为（评判参考）\n{expected_behavior[:500]}\n"

        prompt = S4_VERIFY_PROMPT.format(
            question=question[:2000],
            response=response[:3000],
            expected_section=expected_section,
        )

        try:
            result = AIClient.call_with_json(prompt, temperature=0.1)
            if result and isinstance(result.get("score"), (int, float)):
                score = max(0, min(result["score"], STAGE_META["s4"]["max_score"]))
                return round(score, 1)
        except Exception as e:
            print(f"[PipelineEval] S4 独立验证调用失败: {e}")

        return None

    # ==================== 上下文构建 ====================

    def _build_agent_context(self) -> str:
        """从 agent_config 提取 AI 评估所需的上下文"""
        config = self.agent_config
        parts = []

        parts.append(f"Agent 描述: {config.get('description', 'AI Agent')}")

        eval_config = config.get("pipeline_eval_config", {})
        skills_and_tools = eval_config.get("skills_and_tools", []) if isinstance(eval_config, dict) else []

        if skills_and_tools:
            skills = [t for t in skills_and_tools if t.get("type") == "skill"]
            tools = [t for t in skills_and_tools if t.get("type") == "tool"]
            if skills:
                skill_lines = []
                for t in skills:
                    line = f"  - {t['name']}: {t.get('desc', '')}"
                    sub = t.get("sub_tools", [])
                    if sub:
                        line += f" [挂载工具: {', '.join(sub)}]"
                    skill_lines.append(line)
                parts.append("可用 Skill:\n" + "\n".join(skill_lines))
            if tools:
                tool_lines = [f"  - {t['name']}: {t.get('desc', '')}" for t in tools]
                parts.append("独立工具:\n" + "\n".join(tool_lines))
        else:
            expected = config.get("tools_config", {}).get("expected_tools", [])
            if expected:
                parts.append(f"已知工具（列表可能不完整）: {', '.join(expected)}")

        caps = config.get("capabilities", {})
        if caps.get("is_skill_agent"):
            parts.append("架构类型: Skill Agent（先调用 skill 获取指令/规范，再调用真实业务工具执行）")
        if caps.get("has_backtest"):
            parts.append("核心能力: 支持投资策略回测")

        scoring = config.get("scoring_config", {})
        dims = scoring.get("dimensions", [])
        if dims:
            dim_names = [d.get("name", "") for d in dims if d.get("name")]
            if dim_names:
                parts.append(f"质量评估重点维度: {', '.join(dim_names)}")

        return "\n\n".join(parts)

    @staticmethod
    def _build_evidence(out: Dict[str, Any], expected_behavior: str = "") -> str:
        """从 out 字典提取 AI 评估所需的执行证据"""
        parts = []

        question = out.get("question", "") or out.get("agent_request", "")
        parts.append(f"用户问题:\n{question[:3000]}")

        if expected_behavior:
            parts.append(f"期望行为（评判参考标准）:\n{expected_behavior[:1000]}")

        tool_summary_lines = [
            f"工具调用总数: {out.get('tool_call_count', 0)}",
            f"成功: {out.get('tool_success_count', 0)}",
            f"失败: {out.get('tool_fail_count', 0)}",
            f"调用的工具: {out.get('tool_names', '无')}",
        ]
        failed = out.get("failed_tools", "")
        if failed:
            tool_summary_lines.append(f"失败工具: {failed}")
            tool_summary_lines.append(f"失败原因: {out.get('fail_reasons', '未知')}")

        if out.get("skill_call_count"):
            tool_summary_lines.extend([
                f"Skill 调用次数: {out.get('skill_call_count', 0)}",
                f"Skill 名称: {out.get('skill_names', '')}",
                f"真实工具调用次数: {out.get('real_tool_call_count', 0)}",
                f"真实工具名称: {out.get('real_tool_names', '')}",
            ])

        pic_info = []
        if out.get("pic_count", 0) > 0:
            pic_info.append(f"图片引用数: {out.get('pic_count', 0)}")
            pic_info.append(f"有效图片: {out.get('valid_pic_count', 0)}")
            if out.get("fake_pic_count", 0) > 0:
                pic_info.append(f"伪造图片: {out.get('fake_pic_count', 0)}")
        if pic_info:
            tool_summary_lines.extend(pic_info)

        parts.append("工具调用摘要:\n" + "\n".join(tool_summary_lines))

        tool_details = out.get("tool_details", "")
        if tool_details and tool_details.strip() not in ("", "无", "[]", "{}", "null", "None"):
            max_len = 30000
            truncated = tool_details[:max_len] + "\n...[已截取]" if len(tool_details) > max_len else tool_details
            parts.append(f"工具调用详情（含入参/出参）:\n{truncated}")

        response = out.get("agent_response", "")
        if response:
            max_resp = 5000
            truncated_resp = response[:max_resp] + "\n...[已截取]" if len(response) > max_resp else response
            parts.append(f"Agent 回复:\n{truncated_resp}")
        else:
            parts.append("Agent 回复: （空）")

        return "\n\n---\n\n".join(parts)

    # ==================== 结果后处理 ====================

    def _validate_and_enrich(
        self, raw: Dict[str, Any],
        s3_code_score: Optional[float] = None,
        s4_verify_score: Optional[float] = None,
    ) -> Dict[str, Any]:
        """后处理 AI 返回结果：S3/S4 混合、failure_type 提取、断裂点、管线状态"""
        stages = {}
        total_score = 0

        for stage_id in STAGE_ORDER:
            key = STAGE_KEY_MAP[stage_id]
            meta = STAGE_META[stage_id]
            stage_data = raw.get(key, {})
            if not isinstance(stage_data, dict):
                stage_data = {}

            score = stage_data.get("score", 0)
            if not isinstance(score, (int, float)):
                try:
                    score = float(score)
                except (ValueError, TypeError):
                    score = 0
            score = max(0, min(score, meta["max_score"]))

            reasoning = stage_data.get("reasoning", "")

            if stage_id == "s3" and s3_code_score is not None:
                ai_score = score
                score = round(s3_code_score * S3_CODE_WEIGHT + ai_score * S3_AI_WEIGHT, 1)
                reasoning = f"[代码基础分:{s3_code_score} AI主观分:{ai_score} → 混合:{score}] {reasoning}"

            if stage_id == "s4" and s4_verify_score is not None:
                main_score = score
                divergence = abs(main_score - s4_verify_score) / meta["max_score"]
                if divergence > S4_DIVERGENCE_THRESHOLD:
                    score = min(main_score, s4_verify_score)
                    reasoning = f"[主评:{main_score} 独立验证:{s4_verify_score} 差异{divergence:.0%}>阈值,取低分] {reasoning}"
                else:
                    reasoning = f"[主评:{main_score} 独立验证:{s4_verify_score} 一致] {reasoning}"

            score = max(0, min(round(score, 1), meta["max_score"]))

            ft = stage_data.get("failure_type", "none")
            valid_types = FAILURE_TYPES.get(stage_id, ["none"])
            if ft not in valid_types:
                ft = "none" if score >= PASS_THRESHOLDS[stage_id] else valid_types[1] if len(valid_types) > 1 else "none"

            threshold = PASS_THRESHOLDS[stage_id]
            passed = score >= threshold

            if passed and ft != "none":
                ft = "none"

            stages[stage_id] = {
                "score": score,
                "max_score": meta["max_score"],
                "pass": passed,
                "status": "pass" if passed else "fail",
                "reasoning": reasoning,
                "failure_type": ft,
                "failure_type_label": FAILURE_TYPE_LABELS.get(ft, ft),
                "name": meta["name"],
                "label": meta["label"],
            }
            total_score += score

        first_break = None
        for stage_id in STAGE_ORDER:
            if stages[stage_id]["status"] == "fail":
                first_break = stage_id
                break

        if first_break:
            found_break = False
            for stage_id in STAGE_ORDER:
                if stage_id == first_break:
                    found_break = True
                elif found_break and stages[stage_id]["status"] == "fail":
                    stages[stage_id]["status"] = "cascaded"

        visual_parts = []
        for stage_id in STAGE_ORDER:
            status = stages[stage_id]["status"]
            name = STAGE_META[stage_id]["name"]
            if status == "pass":
                visual_parts.append(f"{name} ✓")
            elif status == "fail":
                visual_parts.append(f"{name} ✗")
            else:
                visual_parts.append(f"{name} ↓")
        pipeline_visual = " → ".join(visual_parts)

        total_score = round(total_score, 1)
        grade = "较差"
        for g, threshold in sorted(GRADE_THRESHOLDS.items(), key=lambda x: -x[1]):
            if total_score >= threshold:
                grade = g
                break

        first_break_label = ""
        first_break_reason = ""
        if first_break:
            first_break_label = STAGE_META[first_break]["label"]
            first_break_reason = stages[first_break]["reasoning"]
            if len(first_break_reason) > 200:
                first_break_reason = first_break_reason[:200] + "..."

        pipeline_summary = raw.get("pipeline_summary", "")
        if not pipeline_summary:
            if first_break:
                pipeline_summary = f"管线断裂于{first_break_label}：{first_break_reason[:100]}"
            else:
                pipeline_summary = f"全部通过 ({total_score}分/{grade})"

        return {
            "stages": stages,
            "total_score": total_score,
            "grade": grade,
            "first_break": first_break,
            "first_break_label": first_break_label,
            "first_break_reason": first_break_reason,
            "pipeline_visual": pipeline_visual,
            "pipeline_summary": pipeline_summary,
            "evaluated_at": datetime.now().isoformat(),
        }

    @staticmethod
    def _default_result(reason: str) -> Dict[str, Any]:
        """AI 调用失败时的默认结果"""
        stages = {}
        for stage_id in STAGE_ORDER:
            meta = STAGE_META[stage_id]
            stages[stage_id] = {
                "score": 0, "max_score": meta["max_score"],
                "pass": False, "status": "fail",
                "reasoning": reason,
                "failure_type": "none", "failure_type_label": "无故障",
                "name": meta["name"], "label": meta["label"],
            }
        return {
            "stages": stages,
            "total_score": 0,
            "grade": "较差",
            "first_break": "s1",
            "first_break_label": "S1-意图理解",
            "first_break_reason": reason,
            "pipeline_visual": "意图理解 ✗ → 工具选择 ↓ → 工具执行 ↓ → 分析质量 ↓ → 回复完整 ↓",
            "pipeline_summary": f"评估失败: {reason}",
            "evaluated_at": datetime.now().isoformat(),
        }

    # ==================== 结果写入 out ====================

    @staticmethod
    def write_to_out(out: Dict[str, Any], eval_result: Dict[str, Any]):
        """将评估结果写入 out 字典（供 Excel 导出等消费）"""
        out["pipeline_score"] = eval_result.get("total_score", 0)
        out["pipeline_grade"] = eval_result.get("grade", "")
        out["pipeline_visual"] = eval_result.get("pipeline_visual", "")
        out["pipeline_break"] = eval_result.get("first_break_label", "")
        out["pipeline_break_reason"] = eval_result.get("first_break_reason", "")
        out["pipeline_summary"] = eval_result.get("pipeline_summary", "")

        stages = eval_result.get("stages", {})
        for stage_id in STAGE_ORDER:
            stage = stages.get(stage_id, {})
            out[f"{stage_id}_score"] = stage.get("score", 0)
            out[f"{stage_id}_pass"] = 1 if stage.get("pass", False) else 0
            out[f"{stage_id}_status"] = stage.get("status", "")
            out[f"{stage_id}_reasoning"] = stage.get("reasoning", "")
            out[f"{stage_id}_failure_type"] = stage.get("failure_type", "none")
            out[f"{stage_id}_failure_label"] = stage.get("failure_type_label", "")

    # ==================== 批次漏斗统计 ====================

    @staticmethod
    def aggregate_funnel(results: List[Dict[str, Any]]) -> Dict[str, Any]:
        """对一批评估结果做漏斗统计

        Args:
            results: 每个元素是 evaluate() 的返回值，或包含 pipeline_* 字段的 out 字典

        Returns:
            漏斗统计数据
        """
        total = len(results)
        if total == 0:
            return {"total": 0}

        cumulative_pass = {s: 0 for s in STAGE_ORDER}
        first_break_dist = {s: 0 for s in STAGE_ORDER}
        first_break_dist["none"] = 0
        score_sums = {s: 0.0 for s in STAGE_ORDER}
        total_score_sum = 0.0
        failure_type_dist = {s: {} for s in STAGE_ORDER}

        for r in results:
            stages = r.get("stages")
            if stages is None:
                stages = {}
                for sid in STAGE_ORDER:
                    stages[sid] = {
                        "pass": r.get(f"{sid}_pass", 0) == 1,
                        "score": r.get(f"{sid}_score", 0),
                        "failure_type": r.get(f"{sid}_failure_type", "none"),
                    }

            all_prior_pass = True
            for sid in STAGE_ORDER:
                s = stages.get(sid, {})
                score_sums[sid] += s.get("score", 0)
                if all_prior_pass and s.get("pass", False):
                    cumulative_pass[sid] += 1
                else:
                    all_prior_pass = False

                ft = s.get("failure_type", "none")
                if ft and ft != "none":
                    failure_type_dist[sid][ft] = failure_type_dist[sid].get(ft, 0) + 1

            fb = r.get("first_break")
            if fb is None:
                fb_key = "none" if all([stages.get(s, {}).get("pass") for s in STAGE_ORDER]) else STAGE_ORDER[0]
            else:
                fb_key = fb
            first_break_dist[fb_key] = first_break_dist.get(fb_key, 0) + 1

            total_score_sum += r.get("total_score", r.get("pipeline_score", 0))

        funnel = {}
        for sid in STAGE_ORDER:
            funnel[sid] = {
                "pass": cumulative_pass[sid],
                "rate": round(cumulative_pass[sid] / total, 4),
            }

        leakage = {}
        prev_key = None
        for sid in STAGE_ORDER:
            if prev_key is not None:
                lost = cumulative_pass[prev_key] - cumulative_pass[sid]
                base = cumulative_pass[prev_key] if cumulative_pass[prev_key] > 0 else total
                leakage[f"{prev_key}_to_{sid}"] = {
                    "lost": lost,
                    "rate": round(lost / base, 4) if base > 0 else 0,
                }
            prev_key = sid

        start_count = total
        entry_lost = start_count - cumulative_pass["s1"]
        leakage["entry_to_s1"] = {
            "lost": entry_lost,
            "rate": round(entry_lost / start_count, 4) if start_count > 0 else 0,
        }

        biggest_leak = max(leakage.items(), key=lambda x: x[1]["lost"])[0] if leakage else ""

        biggest_leak_labels = {
            "entry_to_s1": "入口→S1 意图理解",
            "s1_to_s2": "S1→S2 工具选择",
            "s2_to_s3": "S2→S3 工具执行",
            "s3_to_s4": "S3→S4 分析质量",
            "s4_to_s5": "S4→S5 回复完整",
        }

        avg_scores = {sid: round(score_sums[sid] / total, 1) for sid in STAGE_ORDER}
        avg_scores["total"] = round(total_score_sum / total, 1)

        ft_summary = {}
        for sid in STAGE_ORDER:
            dist = failure_type_dist[sid]
            if dist:
                sorted_types = sorted(dist.items(), key=lambda x: -x[1])
                ft_summary[sid] = [
                    {"type": t, "label": FAILURE_TYPE_LABELS.get(t, t), "count": c,
                     "rate": round(c / total, 4)}
                    for t, c in sorted_types
                ]

        return {
            "total": total,
            "funnel": funnel,
            "leakage": leakage,
            "biggest_leak": biggest_leak,
            "biggest_leak_label": biggest_leak_labels.get(biggest_leak, biggest_leak),
            "first_break_distribution": first_break_dist,
            "avg_scores": avg_scores,
            "failure_type_distribution": ft_summary,
        }

    # ==================== 漏斗文字版 ====================

    @staticmethod
    def format_funnel_text(funnel_data: Dict[str, Any]) -> str:
        """将漏斗统计格式化为文字版（供企微/日报使用）"""
        total = funnel_data.get("total", 0)
        if total == 0:
            return "无管线评估数据"

        funnel = funnel_data.get("funnel", {})
        leakage = funnel_data.get("leakage", {})
        fb_dist = funnel_data.get("first_break_distribution", {})
        avg = funnel_data.get("avg_scores", {})

        lines = [f"### 管线漏斗分析（共 {total} 个问题）\n"]

        lines.append("**环节通过率：**")
        bar_width = 30
        for sid in STAGE_ORDER:
            meta = STAGE_META[sid]
            f = funnel.get(sid, {})
            pass_count = f.get("pass", 0)
            rate = f.get("rate", 0)
            filled = int(rate * bar_width)
            bar = "█" * filled + "░" * (bar_width - filled)
            lines.append(f"  {meta['label']:8s}  {bar}  {pass_count}/{total} ({rate*100:.0f}%)")

            next_map = {"s1": "s1_to_s2", "s2": "s2_to_s3", "s3": "s3_to_s4", "s4": "s4_to_s5"}
            leak_key = next_map.get(sid)
            if leak_key and leak_key in leakage:
                leak = leakage[leak_key]
                if leak["lost"] > 0:
                    marker = "  ← 最大漏点" if leak_key == funnel_data.get("biggest_leak") else ""
                    lines.append(f"              ↓ 流失 {leak['rate']*100:.0f}% ({leak['lost']}个){marker}")

        lines.append("")
        lines.append("**首次断裂点分布：**")
        stage_names = {s: STAGE_META[s]["name"] for s in STAGE_ORDER}
        stage_names["none"] = "全部通过"

        sorted_fb = sorted(fb_dist.items(), key=lambda x: -x[1])
        for key, count in sorted_fb:
            if count == 0:
                continue
            name = stage_names.get(key, key)
            pct = count / total * 100
            bar_len = int(pct / 100 * bar_width)
            bar = "█" * bar_len
            marker = "  ← 主要问题" if count == max(v for k, v in fb_dist.items() if k != "none") and key != "none" else ""
            lines.append(f"  {name:8s}  {count:3d}个 ({pct:.0f}%)  {bar}{marker}")

        ft_dist = funnel_data.get("failure_type_distribution", {})
        if ft_dist:
            lines.append("")
            lines.append("**失败类型分布：**")
            for sid in STAGE_ORDER:
                stage_ft = ft_dist.get(sid, [])
                if not stage_ft:
                    continue
                meta = STAGE_META[sid]
                ft_parts = [f"{f['label']}({f['count']}个,{f['rate']*100:.0f}%)" for f in stage_ft]
                lines.append(f"  {meta['label']:8s}  {', '.join(ft_parts)}")

        lines.append("")
        lines.append(f"**平均得分：** {avg.get('total', 0)}分")
        bl = funnel_data.get("biggest_leak_label", "")
        if bl:
            lines.append(f"**最大漏点：** {bl}")

        return "\n".join(lines)
