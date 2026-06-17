import json
from dataclasses import dataclass, field
from html import escape
from pathlib import Path
from typing import Dict, List

from .inspector import inspect_run


MODULE_FILES = {
    "day_portrait": "day_portrait.json",
    "multi_angle": "multi_angle.json",
    "project_entities": "project_entities.json",
    "person_graph": "person_graph.json",
    "action_ledger": "action_ledger.json",
    "identity_layer": "identity_layer.json",
    "meeting_brief": "meeting_brief.json",
    "execution_queue": "execution_queue.json",
    "entity_network": "entity_network.json",
    "professional_analysis": "professional_analysis.json",
    "executive_dashboard": "executive_dashboard.json",
    "search_index": "search_results.json",
}

MODULE_WEIGHTS = {
    "day_portrait": 12,
    "multi_angle": 6,
    "project_entities": 14,
    "person_graph": 14,
    "action_ledger": 14,
    "identity_layer": 8,
    "meeting_brief": 8,
    "execution_queue": 8,
    "entity_network": 12,
    "professional_analysis": 12,
    "executive_dashboard": 16,
    "search_index": 6,
}

CORE_MODULES = {"day_portrait", "project_entities", "person_graph", "action_ledger", "executive_dashboard"}
from .report_io import to_dict



@dataclass
class RunEvaluation:
    run_dir: str
    score: int
    module_status: Dict[str, str]
    data_quality_score: int
    recommendations: List[str] = field(default_factory=list)


def evaluate_run(run_dir: Path) -> RunEvaluation:
    run_dir = Path(run_dir)
    reports = run_dir / "reports"
    module_status = {name: "present" if (reports / file_name).exists() else "missing" for name, file_name in MODULE_FILES.items()}
    present_weight = sum(MODULE_WEIGHTS[name] for name, value in module_status.items() if value == "present")
    total_weight = sum(MODULE_WEIGHTS.values())
    try:
        inspection = inspect_run(run_dir)
        data_quality_score = int(max(0, min(100, inspection.coverage_ratio * 100 - len(inspection.issues) * 5)))
    except Exception:
        data_quality_score = 0
    score = int(round(present_weight / total_weight * 70 + data_quality_score * 0.30))
    if all(module_status[name] == "present" for name in CORE_MODULES):
        score = max(score, 80)
    return RunEvaluation(str(run_dir), score, module_status, data_quality_score, _recommendations(module_status, score))


def write_evaluation_outputs(report: RunEvaluation, out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "run_evaluation.json"
    html_path = out_dir / "run_evaluation.html"
    json_path.write_text(json.dumps(to_dict(report), ensure_ascii=False, indent=2), encoding="utf-8")
    html_path.write_text(render_evaluation_html(report), encoding="utf-8")
    return [json_path, html_path]


def render_evaluation_html(report: RunEvaluation) -> str:
    modules = "".join(f"<li><b>{escape(name)}</b>：{escape(status)}</li>" for name, status in report.module_status.items())
    recs = "".join(f"<li>{escape(x)}</li>" for x in report.recommendations)
    return f'<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><title>DingMemo 运行评测</title><style>body{{font-family:Arial,"PingFang SC",sans-serif;background:#f7efdd;color:#17211d}}main{{max-width:900px;margin:40px auto}}.score{{font-size:72px;font-weight:900}}section{{background:#fffaf0;padding:20px;border-radius:24px;margin:14px 0}}</style></head><body><main><h1>运行评测</h1><div class="score">{report.score}</div><section><h2>模块状态</h2><ul>{modules}</ul></section><section><h2>建议</h2><ul>{recs}</ul></section></main></body></html>'


def _recommendations(module_status: Dict[str, str], score: int) -> List[str]:
    missing = [name for name, status in module_status.items() if status == "missing"]
    items = []
    if missing:
        items.append("补齐缺失模块：" + "、".join(missing))
    if score < 80:
        items.append("当前 run 未达到高质量展示标准，建议先生成总控台、身份层、会议 Brief、执行队列和搜索索引。")
    else:
        items.append("当前 run 已具备较完整展示能力，可进入跨天记忆和人工验收。")
    return items
