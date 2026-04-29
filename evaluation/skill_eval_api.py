# -*- coding: utf-8 -*-
"""
Skill 评测 API - 基于评测集对 Skill Agent 做路由准确性自动化评测

功能：
1. 解析 Markdown 格式评测集为结构化数据
2. 逐题调用 Agent，收集实际 skill/tool 调用信息
3. AI 裁判对比 actual vs expected 判定匹配结果
4. 按 Skill / 题型聚合统计，输出评测报告
"""

import json
import os
import re
import time
import uuid
import threading
from datetime import datetime
from typing import Dict, List, Any, Optional

from flask import Blueprint, request, jsonify

from ai_test import AITest
from gemini_client import AIClient
from agents import load_agent_configs
from config import RESULT_FOLDER

skill_eval_bp = Blueprint('skill_eval', __name__)

SKILL_EVAL_DIR = os.path.join(RESULT_FOLDER, 'skill_eval')
os.makedirs(SKILL_EVAL_DIR, exist_ok=True)

_running_tasks: Dict[str, dict] = {}
_task_lock = threading.Lock()

QUESTION_TIMEOUT = 300
JUDGE_TIMEOUT = 60


# ==================== Markdown 评测集解析器 ====================

def parse_test_suite(md_text: str) -> List[Dict[str, Any]]:
    """解析 Markdown 评测集为结构化数据

    支持格式：
        ## Skill: skill_name
        **Git folder:** ...
        **Description:** ...
        | # | Type | Question | Expected Path | Expected Skill Triggered |
    """
    skills = []
    skill_blocks = re.split(r'(?=^## Skill:\s)', md_text, flags=re.MULTILINE)

    for block in skill_blocks:
        block = block.strip()
        if not block.startswith('## Skill:'):
            continue

        header_match = re.match(r'## Skill:\s*(\S+)', block)
        if not header_match:
            continue
        skill_name = header_match.group(1)

        git_match = re.search(r'\*\*Git folder:\*\*\s*`?([^`\n]+)`?', block)
        git_folder = git_match.group(1).strip() if git_match else ""

        desc_match = re.search(r'\*\*Description:\*\*\s*(.+)', block)
        description = desc_match.group(1).strip() if desc_match else ""

        questions = _parse_table_rows(block, skill_name)
        if questions:
            skills.append({
                "skill_name": skill_name,
                "git_folder": git_folder,
                "description": description,
                "question_count": len(questions),
                "questions": questions,
            })

    return skills


def _parse_table_rows(block: str, default_skill: str) -> List[Dict[str, Any]]:
    """从 Markdown 表格中解析题目行"""
    questions = []
    lines = block.split('\n')
    in_table = False

    for line in lines:
        line = line.strip()
        if not line.startswith('|'):
            if in_table:
                break
            continue

        cells = [c.strip() for c in line.split('|')]
        cells = [c for c in cells if c != '']

        if len(cells) < 5:
            continue

        if cells[0] in ('#', '---') or re.match(r'^-+$', cells[0]):
            in_table = True
            continue

        try:
            q_id = int(cells[0])
        except (ValueError, IndexError):
            in_table = True
            continue

        in_table = True
        q_type = cells[1].strip()
        question_text = cells[2].strip()
        expected_path = cells[3].strip()
        expected_skill = cells[4].strip()

        questions.append({
            "id": q_id,
            "type": q_type,
            "question": question_text,
            "expected_path": expected_path,
            "expected_skill": expected_skill,
        })

    return questions


# ==================== AI 裁判 ====================

JUDGE_PROMPT_TEMPLATE = """你是一个 Skill 路由评测裁判。你的任务是判定 Agent 的实际 skill 调用是否符合期望。

## 评测信息

**用户问题：**
{question}

**题目类型：** {question_type}

**期望触发的 Skill：** {expected_skill}
**期望调用路径：** {expected_path}

**实际触发的 Skill：** {actual_skills}
**实际调用的工具：** {actual_tools}

**Agent 回复摘要（前500字）：**
{response_summary}

## 判定规则

### 正例（应该触发期望 Skill）
- pass: 实际触发的 skill 包含了期望的核心 skill
- partial: 触发了相关 skill 但不是最佳匹配（如触发了辅助 skill 但遗漏了主 skill）
- fail: 完全未触发期望 skill，或触发了错误的 skill

### 反例（不应该触发该 Skill）
- pass: 正确地没有触发该 skill，而是路由到了期望的替代 skill
- partial: 没有触发该 skill，但也没有路由到最佳的替代 skill
- fail: 错误地触发了该 skill（应该去别的 skill）

### 边界（模糊地带）
- pass: 路由到了期望标注中提到的任一合理 skill
- partial: 路由到了相关但非最优的 skill，或正确触发了部分但遗漏了另一部分
- fail: 路由完全不合理

注意：
- 期望 Skill 字段可能包含多个 skill（如 "A + B"），只要核心 skill 命中即可判 pass
- 期望 Skill 含"需澄清"时，Agent 如果主动 ask_user 或给出合理选择也算 pass
- "不触发"或"不应完成"的情况，如果 Agent 拒绝执行或给出纠偏建议也算 pass

请输出严格 JSON：
{{
    "skill_match": "pass|partial|fail",
    "reason": "一句话判定理由"
}}
"""


def judge_single_result(
    question: str,
    question_type: str,
    expected_skill: str,
    expected_path: str,
    actual_skills: str,
    actual_tools: str,
    response_summary: str,
) -> Dict[str, str]:
    """AI 裁判：判定单题的 skill 路由是否正确"""
    prompt = JUDGE_PROMPT_TEMPLATE.format(
        question=question,
        question_type=question_type,
        expected_skill=expected_skill,
        expected_path=expected_path,
        actual_skills=actual_skills or "(无 skill 调用)",
        actual_tools=actual_tools or "(无工具调用)",
        response_summary=response_summary[:500] if response_summary else "(无回复)",
    )

    try:
        result = AIClient.call_with_json(prompt, temperature=0.1, max_tokens=512)
        if result and isinstance(result, dict):
            return {
                "skill_match": result.get("skill_match", "fail"),
                "reason": result.get("reason", "AI 裁判未返回理由"),
            }
    except Exception as e:
        print(f"[SkillEval] AI 裁判调用失败: {e}")

    return {"skill_match": "fail", "reason": f"AI 裁判调用异常"}


# ==================== 评测执行器 ====================

def _run_eval_task(task_id: str, agent_id: str, user_id: str, skills_data: List[Dict], thread_count: int = 1):
    """后台线程：执行评测任务"""
    task = _running_tasks.get(task_id)
    if not task:
        return

    total_questions = sum(s["question_count"] for s in skills_data)
    task["total"] = total_questions
    task["status"] = "running"
    _save_checkpoint(task_id, task)

    all_results = []
    completed = 0

    for skill_info in skills_data:
        skill_name = skill_info["skill_name"]
        if task.get("stop_requested"):
            task["status"] = "stopped"
            break

        print(f"\n[SkillEval] ========== 开始评测 Skill: {skill_name} ({len(skill_info['questions'])} 题) ==========")

        for q in skill_info["questions"]:
            if task.get("stop_requested"):
                break

            q_id = f"{skill_name}_Q{q['id']}"
            print(f"[SkillEval] [{q_id}] 发送问题: {q['question'][:60]}...")

            result = _eval_single_question(
                agent_id=agent_id,
                user_id=user_id,
                skill_name=skill_name,
                question_data=q,
                task_id=task_id,
            )

            all_results.append(result)
            completed += 1
            task["completed"] = completed
            task["results"] = all_results
            task["current_skill"] = skill_name
            task["current_question"] = q["question"][:60]

            if completed % 5 == 0 or completed == total_questions:
                _save_checkpoint(task_id, task)

            print(f"[SkillEval] [{q_id}] 判定: {result['skill_match']} | {result['reason']}")

    if not task.get("stop_requested"):
        task["status"] = "completed"

    task["report"] = _aggregate_report(all_results, skills_data)
    task["completed_at"] = datetime.now().isoformat()
    _save_checkpoint(task_id, task)
    print(f"\n[SkillEval] 评测完成: {completed}/{total_questions} 题")


def _eval_single_question(
    agent_id: str,
    user_id: str,
    skill_name: str,
    question_data: Dict,
    task_id: str,
) -> Dict[str, Any]:
    """评测单道题：发送问题 -> 获取日志 -> AI 裁判"""
    q = question_data
    result = {
        "skill_name": skill_name,
        "question_id": q["id"],
        "question_type": q["type"],
        "question": q["question"],
        "expected_skill": q["expected_skill"],
        "expected_path": q["expected_path"],
        "actual_skills": "",
        "actual_tools": "",
        "response_summary": "",
        "skill_match": "fail",
        "reason": "",
        "success": False,
        "response_time": 0,
    }

    try:
        ai = AITest(user_id=user_id, agent_id=agent_id, task_id=task_id)
        start_time = time.time()
        log = ai.process_single_question(q["question"])
        elapsed = round(time.time() - start_time, 1)
        result["response_time"] = elapsed

        if not log.get("success"):
            result["reason"] = f"Agent 调用失败: {log.get('error', '未知错误')}"
            return result

        result["success"] = True
        result["actual_skills"] = log.get("skill_names", "")
        result["actual_tools"] = log.get("real_tool_names", "") or log.get("tool_names", "")
        result["response_summary"] = (log.get("agent_response", "") or "")[:500]

        judge = judge_single_result(
            question=q["question"],
            question_type=q["type"],
            expected_skill=q["expected_skill"],
            expected_path=q["expected_path"],
            actual_skills=result["actual_skills"],
            actual_tools=result["actual_tools"],
            response_summary=result["response_summary"],
        )
        result["skill_match"] = judge["skill_match"]
        result["reason"] = judge["reason"]

    except Exception as e:
        result["reason"] = f"评测异常: {str(e)[:200]}"
        print(f"[SkillEval] 评测异常: {e}")

    return result


# ==================== 报告聚合 ====================

def _aggregate_report(results: List[Dict], skills_data: List[Dict]) -> Dict[str, Any]:
    """聚合评测结果为报告"""
    total = len(results)
    if total == 0:
        return {"total": 0, "summary": "无评测结果"}

    pass_count = sum(1 for r in results if r["skill_match"] == "pass")
    partial_count = sum(1 for r in results if r["skill_match"] == "partial")
    fail_count = sum(1 for r in results if r["skill_match"] == "fail")
    success_count = sum(1 for r in results if r["success"])

    by_type = {}
    for t in ["正例", "反例", "边界"]:
        typed = [r for r in results if r["question_type"] == t]
        if typed:
            by_type[t] = {
                "total": len(typed),
                "pass": sum(1 for r in typed if r["skill_match"] == "pass"),
                "partial": sum(1 for r in typed if r["skill_match"] == "partial"),
                "fail": sum(1 for r in typed if r["skill_match"] == "fail"),
                "pass_rate": round(sum(1 for r in typed if r["skill_match"] == "pass") / len(typed) * 100, 1),
            }

    by_skill = {}
    skill_desc_map = {s["skill_name"]: s.get("description", "") for s in skills_data}
    all_skill_names = list(skill_desc_map.keys()) if skills_data else list(set(r["skill_name"] for r in results))
    for sn in all_skill_names:
        skill_results = [r for r in results if r["skill_name"] == sn]
        if skill_results:
            s_pass = sum(1 for r in skill_results if r["skill_match"] == "pass")
            s_partial = sum(1 for r in skill_results if r["skill_match"] == "partial")
            s_fail = sum(1 for r in skill_results if r["skill_match"] == "fail")
            by_skill[sn] = {
                "description": skill_desc_map.get(sn, ""),
                "total": len(skill_results),
                "pass": s_pass,
                "partial": s_partial,
                "fail": s_fail,
                "pass_rate": round(s_pass / len(skill_results) * 100, 1),
                "pass_partial_rate": round((s_pass + s_partial) / len(skill_results) * 100, 1),
            }

    error_patterns = {}
    for r in results:
        if r["skill_match"] == "fail" and r["actual_skills"]:
            key = f"{r['expected_skill']} -> {r['actual_skills']}"
            error_patterns[key] = error_patterns.get(key, 0) + 1
    top_errors = sorted(error_patterns.items(), key=lambda x: -x[1])[:10]

    return {
        "total": total,
        "agent_call_success": success_count,
        "pass": pass_count,
        "partial": partial_count,
        "fail": fail_count,
        "pass_rate": round(pass_count / total * 100, 1),
        "pass_partial_rate": round((pass_count + partial_count) / total * 100, 1),
        "by_type": by_type,
        "by_skill": by_skill,
        "top_error_patterns": [{"pattern": p, "count": c} for p, c in top_errors],
        "details": results,
    }


# ==================== Checkpoint 持久化 ====================

def _save_checkpoint(task_id: str, task: dict):
    """保存评测进度到磁盘"""
    try:
        path = os.path.join(SKILL_EVAL_DIR, f"{task_id}.json")
        save_data = {k: v for k, v in task.items() if k != "thread"}
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(save_data, f, ensure_ascii=False, indent=2, default=str)
    except Exception as e:
        print(f"[SkillEval] 保存 checkpoint 失败: {e}")


def _load_checkpoint(task_id: str) -> Optional[dict]:
    """从磁盘加载评测进度"""
    path = os.path.join(SKILL_EVAL_DIR, f"{task_id}.json")
    if not os.path.exists(path):
        return None
    try:
        with open(path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return None


# ==================== API 端点 ====================

@skill_eval_bp.route('/api/skill-eval/parse', methods=['POST'])
def parse_eval_suite():
    """解析评测集 Markdown，返回 Skill 列表供前端选择"""
    md_text = None

    if 'file' in request.files:
        file = request.files['file']
        if file and file.filename:
            md_text = file.read().decode('utf-8')

    if not md_text:
        data = request.get_json(silent=True) or {}
        md_text = data.get("content", "")

    if not md_text or not md_text.strip():
        return jsonify({"success": False, "error": "请提供评测集内容（上传文件或粘贴 Markdown）"}), 400

    try:
        skills = parse_test_suite(md_text)
        if not skills:
            return jsonify({"success": False, "error": "未能解析出任何 Skill 评测题，请检查 Markdown 格式"}), 400

        total_questions = sum(s["question_count"] for s in skills)
        summary = []
        for s in skills:
            type_counts = {}
            for q in s["questions"]:
                type_counts[q["type"]] = type_counts.get(q["type"], 0) + 1
            summary.append({
                "skill_name": s["skill_name"],
                "git_folder": s["git_folder"],
                "description": s["description"],
                "question_count": s["question_count"],
                "type_distribution": type_counts,
            })

        return jsonify({
            "success": True,
            "total_skills": len(skills),
            "total_questions": total_questions,
            "skills": summary,
            "_parsed_data": skills,
        })
    except Exception as e:
        return jsonify({"success": False, "error": f"解析失败: {str(e)}"}), 500


@skill_eval_bp.route('/api/skill-eval/start', methods=['POST'])
def start_eval():
    """启动评测任务"""
    data = request.get_json() or {}

    agent_id = data.get("agent_id", "").strip()
    selected_skills = data.get("selected_skills", [])
    all_skills_data = data.get("skills_data", [])
    thread_count = data.get("thread_count", 1)

    if not agent_id:
        return jsonify({"success": False, "error": "请提供 Agent ID"}), 400

    configs = load_agent_configs()
    agent_config = configs.get(agent_id)
    if not agent_config:
        return jsonify({"success": False, "error": f"Agent {agent_id} 不存在"}), 404

    user_id = agent_config.get("user_id", "")
    if not user_id:
        return jsonify({"success": False, "error": f"Agent {agent_id} 未配置 user_id"}), 400

    if selected_skills:
        skills_to_eval = [s for s in all_skills_data if s["skill_name"] in selected_skills]
    else:
        skills_to_eval = all_skills_data

    if not skills_to_eval:
        return jsonify({"success": False, "error": "没有选择任何 Skill 进行评测"}), 400

    total_questions = sum(s["question_count"] for s in skills_to_eval)
    task_id = f"seval_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"

    task = {
        "task_id": task_id,
        "agent_id": agent_id,
        "agent_name": agent_config.get("name", agent_id),
        "status": "starting",
        "total": total_questions,
        "completed": 0,
        "results": [],
        "report": None,
        "selected_skills": [s["skill_name"] for s in skills_to_eval],
        "current_skill": "",
        "current_question": "",
        "created_at": datetime.now().isoformat(),
        "completed_at": None,
        "stop_requested": False,
    }

    with _task_lock:
        _running_tasks[task_id] = task

    t = threading.Thread(
        target=_run_eval_task,
        args=(task_id, agent_id, user_id, skills_to_eval, thread_count),
        daemon=True,
    )
    t.start()
    task["thread"] = t

    return jsonify({
        "success": True,
        "task_id": task_id,
        "total_questions": total_questions,
        "selected_skills": [s["skill_name"] for s in skills_to_eval],
    })


@skill_eval_bp.route('/api/skill-eval/status/<task_id>')
def eval_status(task_id):
    """查询评测进度"""
    task = _running_tasks.get(task_id)
    if not task:
        task = _load_checkpoint(task_id)
        if not task:
            return jsonify({"success": False, "error": "任务不存在"}), 404

    return jsonify({
        "success": True,
        "task_id": task_id,
        "status": task.get("status", "unknown"),
        "total": task.get("total", 0),
        "completed": task.get("completed", 0),
        "current_skill": task.get("current_skill", ""),
        "current_question": task.get("current_question", ""),
        "agent_name": task.get("agent_name", ""),
        "created_at": task.get("created_at", ""),
        "completed_at": task.get("completed_at"),
        "progress": round(task["completed"] / task["total"] * 100, 1) if task.get("total") else 0,
    })


@skill_eval_bp.route('/api/skill-eval/report/<task_id>')
def eval_report(task_id):
    """获取评测报告"""
    task = _running_tasks.get(task_id)
    if not task:
        task = _load_checkpoint(task_id)
        if not task:
            return jsonify({"success": False, "error": "任务不存在"}), 404

    report = task.get("report")
    if not report and task.get("results"):
        report = _aggregate_report(task["results"], [])

    return jsonify({
        "success": True,
        "task_id": task_id,
        "status": task.get("status", "unknown"),
        "agent_id": task.get("agent_id", ""),
        "agent_name": task.get("agent_name", ""),
        "report": report,
    })


@skill_eval_bp.route('/api/skill-eval/stop/<task_id>', methods=['POST'])
def stop_eval(task_id):
    """停止评测任务"""
    task = _running_tasks.get(task_id)
    if not task:
        return jsonify({"success": False, "error": "任务不存在或已结束"}), 404

    task["stop_requested"] = True
    return jsonify({"success": True, "message": "已发送停止请求，当前题目完成后停止"})


@skill_eval_bp.route('/api/skill-eval/history')
def eval_history():
    """获取历史评测列表"""
    history = []
    if os.path.exists(SKILL_EVAL_DIR):
        for fname in sorted(os.listdir(SKILL_EVAL_DIR), reverse=True):
            if fname.endswith('.json'):
                try:
                    path = os.path.join(SKILL_EVAL_DIR, fname)
                    with open(path, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                    report = data.get("report", {})
                    history.append({
                        "task_id": data.get("task_id", fname.replace('.json', '')),
                        "agent_id": data.get("agent_id", ""),
                        "agent_name": data.get("agent_name", ""),
                        "status": data.get("status", ""),
                        "total": data.get("total", 0),
                        "completed": data.get("completed", 0),
                        "pass_rate": report.get("pass_rate", 0) if report else 0,
                        "created_at": data.get("created_at", ""),
                        "completed_at": data.get("completed_at", ""),
                    })
                except Exception:
                    continue

    return jsonify({"success": True, "history": history[:20]})
