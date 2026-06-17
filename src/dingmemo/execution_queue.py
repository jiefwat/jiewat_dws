import json
from dataclasses import dataclass, field
from html import escape
from pathlib import Path
from typing import List

from .signals import load_json
from .report_io import to_dict



@dataclass
class ExecutionPreview:
    action_type: str
    mode: str
    requires_confirmation: bool
    target: str
    title: str
    body: str
    source: str
    risk_level: str
    audit_note: str


@dataclass
class ExecutionQueue:
    run_dir: str
    policy: str
    items: List[ExecutionPreview] = field(default_factory=list)
    recommendations: List[str] = field(default_factory=list)


def build_execution_queue(run_dir: Path) -> ExecutionQueue:
    run_dir = Path(run_dir)
    ledger = load_json(run_dir / "reports" / "action_ledger.json")
    items: List[ExecutionPreview] = []
    for entry in ledger.get("items", []) if isinstance(ledger, dict) else []:
        kind = entry.get("kind") or "action"
        action_type = "create_todo" if kind in {"action", "risk", "question"} else "record_decision"
        title = f"{entry.get('project') or '未命名'}：{entry.get('text') or ''}"[:80]
        risk_level = "high" if kind == "risk" else "medium"
        items.append(ExecutionPreview(
            action_type=action_type,
            mode="preview_only",
            requires_confirmation=True,
            target=entry.get("owner") or "待识别",
            title=title,
            body=entry.get("text") or "",
            source=entry.get("source") or "ledger",
            risk_level=risk_level,
            audit_note="只生成执行预览，不调用 dws 写接口；执行前必须展示 diff 并获得明确确认。",
        ))
    return ExecutionQueue(str(run_dir), "preview-confirm-audit", items, _recommendations(items))


def write_execution_queue_outputs(queue: ExecutionQueue, out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "execution_queue.json"
    html_path = out_dir / "execution_queue.html"
    json_path.write_text(json.dumps(to_dict(queue), ensure_ascii=False, indent=2), encoding="utf-8")
    html_path.write_text(render_execution_queue_html(queue), encoding="utf-8")
    return [json_path, html_path]


def render_execution_queue_html(queue: ExecutionQueue) -> str:
    rows = "".join(f"<tr><td>{escape(i.action_type)}</td><td>{escape(i.target)}</td><td>{escape(i.title)}</td><td>{escape(i.risk_level)}</td><td>{escape(i.mode)}</td></tr>" for i in queue.items) or '<tr><td colspan="5">暂无执行草稿</td></tr>'
    recs = "".join(f"<li>{escape(x)}</li>" for x in queue.recommendations)
    return f'<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><title>DingMemo 可控执行队列</title><style>body{{font-family:Arial,"PingFang SC",sans-serif;background:#f7efdd;color:#17211d}}main{{max-width:1100px;margin:40px auto}}table{{width:100%;border-spacing:0 10px}}td,th{{background:#fffaf0;padding:12px;text-align:left}}.box{{background:#fffaf0;padding:18px;border-radius:20px}}</style></head><body><main><h1>可控执行队列</h1><p>策略：{escape(queue.policy)}。当前只生成预览，不写回钉钉。</p><table><thead><tr><th>动作</th><th>目标</th><th>标题</th><th>风险</th><th>模式</th></tr></thead><tbody>{rows}</tbody></table><div class="box"><h2>建议</h2><ul>{recs}</ul></div></main></body></html>'


def _recommendations(items: List[ExecutionPreview]) -> List[str]:
    if not items:
        return ["没有 action_ledger，可先运行 action-ledger 后再生成执行预览。"]
    recs = ["所有执行项保持 preview_only，真正写回必须用户确认并记录审计。"]
    if any(i.risk_level == "high" for i in items):
        recs.append("高风险项建议先生成群内同步草稿，而不是直接创建外部动作。")
    return recs
