import json
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from html import escape
from pathlib import Path
from typing import Dict, List

from .signals import add_unique
from .report_io import to_dict



@dataclass
class ProjectMemory:
    name: str
    run_count: int = 0
    latest_status: str = "未知"
    risk_count: int = 0
    action_count: int = 0
    people: List[str] = field(default_factory=list)
    runs: List[str] = field(default_factory=list)


@dataclass
class LongMemoryReport:
    root_dir: str
    projects: List[ProjectMemory]
    ledger_counts: Dict[str, int]
    recommendations: List[str]


def build_long_memory_report(runs_root: Path) -> LongMemoryReport:
    runs_root = Path(runs_root)
    projects: Dict[str, ProjectMemory] = {}
    ledger_counts: Counter = Counter()
    for run in sorted([p for p in runs_root.iterdir() if p.is_dir()]) if runs_root.exists() else []:
        project_payload = _load(run / "reports" / "project_entities.json")
        for item in project_payload.get("projects", []) if isinstance(project_payload, dict) else []:
            name = item.get("name") or "未命名项目"
            mem = projects.setdefault(name, ProjectMemory(name=name))
            mem.run_count += 1
            mem.latest_status = item.get("status") or mem.latest_status
            mem.risk_count += len(item.get("risks") or [])
            mem.action_count += len(item.get("actions") or [])
            add_unique(mem.runs, run.name)
            for person in item.get("people") or []:
                add_unique(mem.people, person, 12)
        ledger_payload = _load(run / "reports" / "action_ledger.json")
        for item in ledger_payload.get("items", []) if isinstance(ledger_payload, dict) else []:
            ledger_counts[item.get("kind") or "unknown"] += 1
    ordered = sorted(projects.values(), key=lambda x: (-x.run_count, -x.risk_count, x.name))
    return LongMemoryReport(str(runs_root), ordered, dict(ledger_counts), _recommendations(ordered))


def write_long_memory_outputs(report: LongMemoryReport, out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "long_memory.json"
    html_path = out_dir / "long_memory.html"
    json_path.write_text(json.dumps(to_dict(report), ensure_ascii=False, indent=2), encoding="utf-8")
    html_path.write_text(render_long_memory_html(report), encoding="utf-8")
    return [json_path, html_path]


def render_long_memory_html(report: LongMemoryReport) -> str:
    cards = "".join(f"<article><h2>{escape(p.name)}</h2><p>出现 {p.run_count} 次 · 最新状态 {escape(p.latest_status)} · 风险 {p.risk_count} · 动作 {p.action_count}</p><p>相关人：{escape('、'.join(p.people) or '未识别')}</p></article>" for p in report.projects[:40]) or "<p>暂无跨天记忆</p>"
    return f'<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><title>DingMemo 跨天记忆</title><style>body{{font-family:Arial,"PingFang SC",sans-serif;background:#f7efdd;color:#17211d}}main{{max-width:1100px;margin:40px auto}}article{{background:#fffaf0;margin:12px 0;padding:18px;border-radius:20px}}</style></head><body><main><h1>跨天项目记忆</h1>{cards}</main></body></html>'


def _recommendations(projects: List[ProjectMemory]) -> List[str]:
    if not projects:
        return ["暂无可聚合 run，请先生成 project_entities 报告后再构建跨天记忆。"]
    items = ["将高频项目作为长期记忆主键，下一步可计算风险关闭率和里程碑变化。"]
    if any(p.risk_count for p in projects):
        items.append("存在跨天风险项目，建议建立风险 owner 和关闭状态字段。")
    return items


def _load(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}
