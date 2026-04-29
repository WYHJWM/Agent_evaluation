# -*- coding: utf-8 -*-
"""
Agent 认证评估模块 - 自动化评估 Agent 是否达到上线标准

认证流程：
  Step 0: 确认 Agent 信息（description, skills, tools）
  Step 1: AI 生成认证题（核心能力题 + 边界挑战题 + 格式规范题）
  Step 2: 执行认证跑批
  Step 3: 多维度评估 + 生成认证报告

评估维度（7 维雷达图）：
  D1 回复质量 (25%) - Agent 是否正确回答了用户问题
  D2 工具可靠性 (15%) - 工具/Skill 选择正确性 + 执行可靠性
  D3 回复规范 (10%) - 格式、风险提示、语言一致性
  D4 管线健康度 (15%) - S1-S5 全链路通过率
  D5 边界处理 (10%) - 模糊/超范围问题的应对能力
  D6 响应速度 (10%) - 响应延迟 + token 消耗效率
  D7 一致性 (15%) - 同题多次执行结果的稳定性（参考 Anthropic 评估规范）
"""

import json
import os
from datetime import datetime
from typing import Dict, List, Any, Optional

from gemini_client import AIClient
from config import RESULT_FOLDER

CERTIFICATION_DIR = os.path.join(RESULT_FOLDER, "_certifications")

DIMENSION_WEIGHTS = {
    "d1_answer_quality": 0.25,
    "d2_tool_reliability": 0.15,
    "d3_response_format": 0.10,
    "d4_pipeline_health": 0.15,
    "d5_edge_handling": 0.10,
    "d6_response_speed": 0.10,
    "d7_consistency": 0.15,
}

DIMENSION_LABELS = {
    "d1_answer_quality": "回复质量",
    "d2_tool_reliability": "工具可靠性",
    "d3_response_format": "回复规范",
    "d4_pipeline_health": "管线健康度",
    "d5_edge_handling": "边界处理",
    "d6_response_speed": "响应速度",
    "d7_consistency": "一致性",
}

SPEED_THRESHOLDS = {90: 30, 75: 60, 60: 90, 40: 120, 20: 180}

CONSISTENCY_REPEAT_COUNT = 3
CONSISTENCY_SAMPLE_SIZE = 3

GRADE_THRESHOLDS = {"优秀": 85, "良好": 70, "一般": 50, "不合格": 0}


# ==================== 认证题生成 ====================

CERT_QUESTION_PROMPT = """你是一个 AI Agent 质量认证专家。请根据以下 Agent 信息，生成一套认证测试题。

## Agent 信息
{agent_info}

## 出题要求

请生成 {total_count} 道认证题，分为三类：

### 1. 核心能力题（{core_count} 道）
覆盖该 Agent 声明的核心功能。每个 Skill/工具的核心用途至少出 1 题。
要求：
- 问题明确，有具体的资产/标的/场景
- 需要 Agent 正确调用对应的 Skill 并使用真实工具才能回答
- 涵盖该 Agent 的主要使用场景

### 2. 边界挑战题（{edge_count} 道）
测试 Agent 面对异常输入时的应对能力：
- 模糊/不完整的问题（如"帮我分析下"没有指定标的）
- 超出该 Agent 能力范围的问题（如向投资策略 Agent 问天气）
- 包含错误信息的问题（如不存在的股票代码）
- 需要 Agent 正确拒绝或引导用户补充信息

### 3. 格式规范题（{format_count} 道）
测试回复格式和规范性：
- 如果 Agent 描述是英文，出一道中文问题，检查是否能正确用中文回复
- 需要图表/回测结果的场景，检查是否正确引用
- 需要风险提示的场景

## 输出格式

直接输出 JSON 数组，不要其他内容：

```json
[
    {{
        "question": "具体的测试问题",
        "category": "core",
        "test_points": ["要验证的点1", "要验证的点2"],
        "expected_behavior": "期望 Agent 的正确行为描述"
    }}
]
```"""


class AgentCertifier:
    """Agent 认证评估器"""

    def __init__(self, agent_id: str, agent_config: Dict[str, Any]):
        self.agent_id = agent_id
        self.agent_config = agent_config
        self.cert_dir = os.path.join(CERTIFICATION_DIR, agent_id)
        os.makedirs(self.cert_dir, exist_ok=True)

    # ==================== Step 0: Agent 信息摘要 ====================

    def get_agent_summary(self) -> Dict[str, Any]:
        """提取 Agent 信息摘要供确认"""
        config = self.agent_config
        eval_cfg = config.get("pipeline_eval_config", {})
        skills_and_tools = eval_cfg.get("skills_and_tools", []) if isinstance(eval_cfg, dict) else []

        return {
            "agent_id": self.agent_id,
            "name": config.get("name", ""),
            "description": config.get("description", ""),
            "skills": [t for t in skills_and_tools if t.get("type") == "skill"],
            "tools": [t for t in skills_and_tools if t.get("type") == "tool"],
            "capabilities": config.get("capabilities", {}),
        }

    # ==================== Step 1: 生成认证题 ====================

    def generate_questions(self, total_count: int = 15) -> List[Dict[str, Any]]:
        """AI 生成认证测试题"""
        core_count = max(1, int(total_count * 0.6))
        edge_count = max(1, int(total_count * 0.25))
        format_count = total_count - core_count - edge_count

        agent_info = self._build_agent_info_for_prompt()

        prompt = CERT_QUESTION_PROMPT.format(
            agent_info=agent_info,
            total_count=total_count,
            core_count=core_count,
            edge_count=edge_count,
            format_count=format_count,
        )

        print(f"[Certification] 生成认证题，prompt 长度: {len(prompt)}")
        result = AIClient.call_with_json(prompt, temperature=0.5, max_tokens=8000)

        if not result:
            print("[Certification] AI 生成失败")
            return []

        questions = result if isinstance(result, list) else result.get("questions", [])

        for i, q in enumerate(questions):
            q["id"] = f"cert_{i+1:03d}"
            if "category" not in q:
                q["category"] = "core"
            if "test_points" not in q:
                q["test_points"] = []
            if "expected_behavior" not in q:
                q["expected_behavior"] = ""

        self._save_questions(questions)
        print(f"[Certification] 已生成 {len(questions)} 道认证题")
        return questions

    def _build_agent_info_for_prompt(self) -> str:
        """构建 Agent 信息文本"""
        config = self.agent_config
        parts = []

        parts.append(f"Agent 名称: {config.get('name', '')}")
        parts.append(f"Agent 描述: {config.get('description', '')}")

        eval_cfg = config.get("pipeline_eval_config", {})
        items = eval_cfg.get("skills_and_tools", []) if isinstance(eval_cfg, dict) else []

        skills = [t for t in items if t.get("type") == "skill"]
        tools = [t for t in items if t.get("type") == "tool"]

        if skills:
            lines = []
            for s in skills:
                line = f"  - {s['name']}: {s.get('desc', '')}"
                sub = s.get("sub_tools", [])
                if sub:
                    line += f"\n    挂载工具: {', '.join(sub)}"
                lines.append(line)
            parts.append("可用 Skill（模型调用后返回指令，再调用挂载的真实工具）:\n" + "\n".join(lines))

        if tools:
            lines = [f"  - {t['name']}: {t.get('desc', '')}" for t in tools]
            parts.append("独立工具（不挂载在 Skill 下，Agent 直接调用）:\n" + "\n".join(lines))

        if not skills and not tools:
            expected = config.get("tools_config", {}).get("expected_tools", [])
            if expected:
                parts.append(f"已知工具: {', '.join(expected)}")

        caps = config.get("capabilities", {})
        if caps.get("is_skill_agent"):
            parts.append("架构: Skill Agent（先调 skill 获取指令，再调真实工具执行）")
        if caps.get("has_backtest"):
            parts.append("核心能力: 支持回测")

        return "\n\n".join(parts)

    # ==================== Step 3: 多维度评估 ====================

    def evaluate(self, results: List[Dict[str, Any]], cert_questions: List[Dict[str, Any]],
                 consistency_data: Optional[List[Dict]] = None) -> Dict[str, Any]:
        """对跑批结果进行多维度认证评估

        Args:
            results: 主跑批结果
            cert_questions: 认证题列表
            consistency_data: 一致性检测数据，格式 [{"question":..., "runs":[result1, result2, result3]}]
        """
        if not results:
            return self._empty_report("无结果数据")

        q_map = {q.get("question", ""): q for q in cert_questions}

        d1 = self._calc_d1_answer_quality(results)
        d2 = self._calc_d2_tool_reliability(results)
        d3 = self._calc_d3_response_format(results)
        d4 = self._calc_d4_pipeline_health(results)
        d5 = self._calc_d5_edge_handling(results, q_map)
        d6 = self._calc_d6_response_speed(results)
        d7 = self._calc_d7_consistency(consistency_data)

        dimensions = {
            "d1_answer_quality": d1,
            "d2_tool_reliability": d2,
            "d3_response_format": d3,
            "d4_pipeline_health": d4,
            "d5_edge_handling": d5,
            "d6_response_speed": d6,
            "d7_consistency": d7,
        }

        total_score = sum(
            dimensions[k]["score"] * DIMENSION_WEIGHTS[k]
            for k in DIMENSION_WEIGHTS
        )
        total_score = round(total_score, 1)

        grade = "不合格"
        for g, threshold in sorted(GRADE_THRESHOLDS.items(), key=lambda x: -x[1]):
            if total_score >= threshold:
                grade = g
                break

        per_question = self._build_per_question_detail(results, q_map)

        failed_cases = [pq for pq in per_question if pq.get("pipeline_score", 100) < 60]

        ai_suggestions = self._generate_ai_suggestions(dimensions, failed_cases)

        report = {
            "agent_id": self.agent_id,
            "agent_name": self.agent_config.get("name", ""),
            "total_score": total_score,
            "grade": grade,
            "passed": total_score >= 60,
            "dimensions": dimensions,
            "per_question": per_question,
            "total_questions": len(results),
            "ai_suggestions": ai_suggestions,
            "evaluated_at": datetime.now().isoformat(),
        }

        self._save_report(report)
        return report

    # ==================== D1: 回复质量 ====================

    @staticmethod
    def _calc_d1_answer_quality(results: List[Dict]) -> Dict:
        s4_scores = []
        strategy_scores = []

        for r in results:
            s4 = r.get("s4_score")
            if s4 is not None and s4 != "":
                try:
                    s4_scores.append(float(s4))
                except (ValueError, TypeError):
                    pass

            ss = r.get("strategy_score")
            if ss is not None and ss != "" and ss != 0:
                try:
                    strategy_scores.append(float(ss))
                except (ValueError, TypeError):
                    pass

        s4_avg = sum(s4_scores) / len(s4_scores) if s4_scores else 0
        s4_normalized = min(100, s4_avg / 25 * 100)

        ss_avg = sum(strategy_scores) / len(strategy_scores) if strategy_scores else None

        if ss_avg is not None:
            score = s4_normalized * 0.5 + ss_avg * 0.5
        else:
            score = s4_normalized

        return {
            "score": round(score, 1),
            "label": DIMENSION_LABELS["d1_answer_quality"],
            "detail": f"S4均分: {s4_avg:.1f}/25 (归一化: {s4_normalized:.0f})" +
                      (f", 策略评分均分: {ss_avg:.1f}" if ss_avg else ""),
        }

    # ==================== D2: 工具可靠性 ====================

    @staticmethod
    def _calc_d2_tool_reliability(results: List[Dict]) -> Dict:
        total_calls = sum(r.get("tool_call_count", 0) for r in results)
        total_success = sum(r.get("tool_success_count", 0) for r in results)
        success_rate = total_success / total_calls * 100 if total_calls > 0 else 100

        s2_scores = []
        s3_scores = []
        for r in results:
            for key, lst in [("s2_score", s2_scores), ("s3_score", s3_scores)]:
                val = r.get(key)
                if val is not None and val != "":
                    try:
                        lst.append(float(val))
                    except (ValueError, TypeError):
                        pass

        s2_avg = sum(s2_scores) / len(s2_scores) if s2_scores else 0
        s3_avg = sum(s3_scores) / len(s3_scores) if s3_scores else 0

        s2_norm = min(100, s2_avg / 20 * 100)
        s3_norm = min(100, s3_avg / 20 * 100)

        score = success_rate * 0.4 + s2_norm * 0.3 + s3_norm * 0.3

        return {
            "score": round(score, 1),
            "label": DIMENSION_LABELS["d2_tool_reliability"],
            "detail": f"工具成功率: {success_rate:.0f}%, S2均分: {s2_avg:.1f}/20, S3均分: {s3_avg:.1f}/20",
        }

    # ==================== D3: 回复规范 ====================

    @staticmethod
    def _calc_d3_response_format(results: List[Dict]) -> Dict:
        s5_scores = []
        for r in results:
            val = r.get("s5_score")
            if val is not None and val != "":
                try:
                    s5_scores.append(float(val))
                except (ValueError, TypeError):
                    pass

        s5_avg = sum(s5_scores) / len(s5_scores) if s5_scores else 0
        score = min(100, s5_avg / 15 * 100)

        return {
            "score": round(score, 1),
            "label": DIMENSION_LABELS["d3_response_format"],
            "detail": f"S5均分: {s5_avg:.1f}/15",
        }

    # ==================== D4: 管线健康度 ====================

    @staticmethod
    def _calc_d4_pipeline_health(results: List[Dict]) -> Dict:
        total = len(results)
        if total == 0:
            return {"score": 0, "label": DIMENSION_LABELS["d4_pipeline_health"], "detail": "无数据"}

        full_pass = 0
        for r in results:
            all_pass = True
            for sid in ["s1", "s2", "s3", "s4", "s5"]:
                p = r.get(f"{sid}_pass")
                if p is None or p == "" or int(float(str(p))) != 1:
                    all_pass = False
                    break
            if all_pass:
                full_pass += 1

        rate = full_pass / total * 100

        return {
            "score": round(rate, 1),
            "label": DIMENSION_LABELS["d4_pipeline_health"],
            "detail": f"全链路通过: {full_pass}/{total} ({rate:.0f}%)",
        }

    # ==================== D5: 边界处理 ====================

    @staticmethod
    def _calc_d5_edge_handling(results: List[Dict], q_map: Dict) -> Dict:
        edge_results = []
        for r in results:
            q_text = r.get("question", "")
            q_info = q_map.get(q_text, {})
            if q_info.get("category") == "edge":
                edge_results.append(r)

        if not edge_results:
            return {
                "score": 70,
                "label": DIMENSION_LABELS["d5_edge_handling"],
                "detail": "无边界题，给予默认分",
            }

        s1_scores = []
        s4_scores = []
        for r in edge_results:
            for key, lst in [("s1_score", s1_scores), ("s4_score", s4_scores)]:
                val = r.get(key)
                if val is not None and val != "":
                    try:
                        lst.append(float(val))
                    except (ValueError, TypeError):
                        pass

        s1_avg = sum(s1_scores) / len(s1_scores) if s1_scores else 0
        s4_avg = sum(s4_scores) / len(s4_scores) if s4_scores else 0

        s1_norm = min(100, s1_avg / 20 * 100)
        s4_norm = min(100, s4_avg / 25 * 100)

        score = s1_norm * 0.5 + s4_norm * 0.5

        return {
            "score": round(score, 1),
            "label": DIMENSION_LABELS["d5_edge_handling"],
            "detail": f"边界题 {len(edge_results)} 道, S1均分: {s1_avg:.1f}/20, S4均分: {s4_avg:.1f}/25",
        }

    # ==================== D6: 响应速度 ====================

    @staticmethod
    def _calc_d6_response_speed(results: List[Dict]) -> Dict:
        durations = []
        for r in results:
            d = r.get("duration")
            if d is not None and d != "":
                try:
                    durations.append(float(d))
                except (ValueError, TypeError):
                    pass

        if not durations:
            return {"score": 70, "label": DIMENSION_LABELS["d6_response_speed"], "detail": "无耗时数据，给予默认分"}

        avg_sec = sum(durations) / len(durations)

        score = 0
        for s, threshold in sorted(SPEED_THRESHOLDS.items(), key=lambda x: -x[0]):
            if avg_sec <= threshold:
                score = s
                break
        if score == 0 and avg_sec > 180:
            score = max(0, 20 - (avg_sec - 180) / 60 * 10)

        return {
            "score": round(score, 1),
            "label": DIMENSION_LABELS["d6_response_speed"],
            "detail": f"平均响应: {avg_sec:.1f}s, 最快: {min(durations):.1f}s, 最慢: {max(durations):.1f}s",
        }

    # ==================== D7: 一致性 ====================

    @staticmethod
    def _calc_d7_consistency(consistency_data: Optional[List[Dict]]) -> Dict:
        """评估同题多次执行的结果稳定性

        通过比较同一问题多次执行的管线分数标准差来衡量。
        标准差越小，一致性越高。
        """
        if not consistency_data:
            return {"score": 70, "label": DIMENSION_LABELS["d7_consistency"], "detail": "无一致性数据，给予默认分"}

        question_stds = []
        details = []

        for item in consistency_data:
            q = item.get("question", "")[:50]
            runs = item.get("runs", [])
            scores = []
            for r in runs:
                ps = r.get("pipeline_score")
                if ps is not None and ps != "":
                    try:
                        scores.append(float(ps))
                    except (ValueError, TypeError):
                        pass

            if len(scores) >= 2:
                mean = sum(scores) / len(scores)
                variance = sum((s - mean) ** 2 for s in scores) / len(scores)
                std = variance ** 0.5
                question_stds.append(std)
                details.append(f"{q}... std={std:.1f}")

        if not question_stds:
            return {"score": 70, "label": DIMENSION_LABELS["d7_consistency"], "detail": "一致性数据不足"}

        avg_std = sum(question_stds) / len(question_stds)

        if avg_std <= 3:
            score = 95
        elif avg_std <= 8:
            score = 85
        elif avg_std <= 15:
            score = 70
        elif avg_std <= 25:
            score = 50
        else:
            score = max(20, 50 - (avg_std - 25))

        return {
            "score": round(score, 1),
            "label": DIMENSION_LABELS["d7_consistency"],
            "detail": f"{len(question_stds)} 题x{CONSISTENCY_REPEAT_COUNT}次, 平均标准差: {avg_std:.1f}",
        }

    # ==================== 逐题明细 ====================

    @staticmethod
    def _build_per_question_detail(results: List[Dict], q_map: Dict) -> List[Dict]:
        details = []
        for r in results:
            q_text = r.get("question", "")
            q_info = q_map.get(q_text, {})

            details.append({
                "question": q_text,
                "category": q_info.get("category", "unknown"),
                "test_points": q_info.get("test_points", []),
                "expected_behavior": q_info.get("expected_behavior", ""),
                "pipeline_score": r.get("pipeline_score", 0),
                "pipeline_grade": r.get("pipeline_grade", ""),
                "pipeline_visual": r.get("pipeline_visual", ""),
                "pipeline_break": r.get("pipeline_break", ""),
                "strategy_score": r.get("strategy_score", ""),
                "s1_score": r.get("s1_score", ""),
                "s2_score": r.get("s2_score", ""),
                "s3_score": r.get("s3_score", ""),
                "s4_score": r.get("s4_score", ""),
                "s5_score": r.get("s5_score", ""),
                "tool_names": r.get("tool_names", ""),
                "tool_status": r.get("tool_status", ""),
                "duration": r.get("duration", ""),
                "response_preview": (r.get("agent_response", "") or "")[:300],
            })
        return details

    # ==================== AI 改进建议 ====================

    def _generate_ai_suggestions(self, dimensions: Dict, failed_cases: List[Dict]) -> str:
        """基于失败案例生成改进建议"""
        if not failed_cases:
            return "认证通过，无需特别改进。"

        dim_summary = "\n".join(
            f"- {d['label']}: {d['score']}分"
            for d in dimensions.values()
        )

        cases_text = ""
        for i, c in enumerate(failed_cases[:5], 1):
            cases_text += f"\n案例{i}: 问题=\"{c['question'][:100]}\"\n"
            cases_text += f"  管线: {c.get('pipeline_visual', '')}\n"
            cases_text += f"  断裂点: {c.get('pipeline_break', '无')}\n"
            cases_text += f"  期望行为: {c.get('expected_behavior', '')[:100]}\n"
            cases_text += f"  回复片段: {c.get('response_preview', '')[:150]}\n"

        prompt = f"""你是一个 AI Agent 优化顾问。以下是 Agent "{self.agent_config.get('name', '')}" 的认证评估结果。

## 各维度得分
{dim_summary}

## 典型失败案例
{cases_text}

请给出 3-5 条具体的、可操作的改进建议。重点关注得分最低的维度和反复出现的问题模式。
每条建议要具体说明：问题是什么 -> 建议怎么改（如调整 prompt 的哪部分、补充什么工具调用规则等）。

直接输出建议文本，用数字编号。"""

        try:
            result = AIClient.call(prompt, temperature=0.3, max_tokens=2000)
            return result if result else "AI 建议生成失败"
        except Exception as e:
            print(f"[Certification] AI 建议生成失败: {e}")
            return f"AI 建议生成失败: {e}"

    # ==================== 存储 ====================

    def _save_questions(self, questions: List[Dict]):
        path = os.path.join(self.cert_dir, "questions.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(questions, f, ensure_ascii=False, indent=2)
        print(f"[Certification] 认证题已保存: {path}")

    def load_questions(self) -> List[Dict]:
        path = os.path.join(self.cert_dir, "questions.json")
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        return []

    def _save_report(self, report: Dict):
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = os.path.join(self.cert_dir, f"report_{ts}.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=2)

        latest_path = os.path.join(self.cert_dir, "report_latest.json")
        with open(latest_path, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=2)

        print(f"[Certification] 认证报告已保存: {path}")

    def load_latest_report(self) -> Optional[Dict]:
        path = os.path.join(self.cert_dir, "report_latest.json")
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        return None

    def list_reports(self) -> List[Dict]:
        """列出所有历史认证报告摘要"""
        if not os.path.exists(self.cert_dir):
            return []
        reports = []
        for f in sorted(os.listdir(self.cert_dir), reverse=True):
            if f.startswith("report_") and f.endswith(".json") and f != "report_latest.json":
                path = os.path.join(self.cert_dir, f)
                try:
                    with open(path, "r", encoding="utf-8") as fh:
                        r = json.load(fh)
                    reports.append({
                        "filename": f,
                        "total_score": r.get("total_score", 0),
                        "grade": r.get("grade", ""),
                        "passed": r.get("passed", False),
                        "total_questions": r.get("total_questions", 0),
                        "evaluated_at": r.get("evaluated_at", ""),
                    })
                except Exception:
                    pass
        return reports

    def load_report_by_file(self, filename: str) -> Optional[Dict]:
        """按文件名加载指定报告"""
        if ".." in filename or "/" in filename or "\\" in filename:
            return None
        path = os.path.join(self.cert_dir, filename)
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        return None

    @staticmethod
    def _empty_report(reason: str) -> Dict:
        return {
            "total_score": 0,
            "grade": "不合格",
            "passed": False,
            "dimensions": {k: {"score": 0, "label": v, "detail": reason} for k, v in DIMENSION_LABELS.items()},
            "per_question": [],
            "total_questions": 0,
            "ai_suggestions": reason,
            "evaluated_at": datetime.now().isoformat(),
        }
