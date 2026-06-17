import json
from dataclasses import dataclass, field
from html import escape
from pathlib import Path
from typing import List

from .signals import (
    ACTION_WORDS,
    DECISION_WORDS,
    QUESTION_WORDS,
    RISK_WORDS,
    add_unique,
    classify_work_text,
    compact,
    iter_calendar_events,
    iter_enriched_direct_messages,
    iter_enriched_group_messages,
    iter_mentions,
    iter_todos,
    message_content,
    message_sender,
    project_name,
)
from .report_io import to_dict



@dataclass
class LedgerItem:
    kind: str
    priority: str
    status: str
    project: str
    owner: str
    source: str
    text: str
    evidence: List[str] = field(default_factory=list)


@dataclass
class ActionLedgerReport:
    run_dir: str
    items: List[LedgerItem]
    open_count: int
    risk_count: int
    decision_count: int
    recommendations: List[str]


def build_action_ledger_report(run_dir: Path) -> ActionLedgerReport:
    run_dir = Path(run_dir)
    items: List[LedgerItem] = []

    def add_item(kind: str, source: str, text: str, owner: str = "", context: str = "") -> None:
        text = compact(text, 220)
        if not text:
            return
        priority = "高" if kind == "risk" or any(word in text for word in ("告警", "阻塞", "失败", "异常")) else "中"
        status = "待处理" if kind in {"action", "risk", "question"} else "已记录"
        item = LedgerItem(kind=kind, priority=priority, status=status, project=project_name(f"{context} {text}"), owner=owner or "待识别", source=source, text=text)
        add_unique(item.evidence, f"{context}：{text}" if context else text, 4)
        items.append(item)

    for todo in iter_todos(run_dir):
        subject = todo.get("subject") or todo.get("title") or "未命名待办"
        add_item("action", "todo", f"待办：{subject}", todo.get("creatorName") or "待识别", "钉钉待办")

    for event in iter_calendar_events(run_dir):
        title = event.get("summary") or "未命名会议"
        if any(word in title for word in ACTION_WORDS + RISK_WORDS + QUESTION_WORDS + DECISION_WORDS):
            add_item(_kind_from_text(title), "calendar", title, "会议参与人", "日程")

    for group, msg in iter_mentions(run_dir):
        _add_from_message(items, "mention", group, msg)
    for group, msg in iter_enriched_group_messages(run_dir):
        _add_from_message(items, "group", group, msg)
    for peer, msg in iter_enriched_direct_messages(run_dir):
        _add_from_message(items, "direct", peer, msg)

    deduped = _dedupe_items(items)
    ordered = sorted(deduped, key=lambda x: (_priority_rank(x.priority), _kind_rank(x.kind), x.project, x.text))[:120]
    risk_count = sum(1 for x in ordered if x.kind == "risk")
    decision_count = sum(1 for x in ordered if x.kind == "decision")
    open_count = sum(1 for x in ordered if x.status == "待处理")
    return ActionLedgerReport(str(run_dir), ordered, open_count, risk_count, decision_count, _recommendations(ordered))


def write_action_ledger_outputs(report: ActionLedgerReport, out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "action_ledger.json"
    html_path = out_dir / "action_ledger.html"
    json_path.write_text(json.dumps(to_dict(report), ensure_ascii=False, indent=2), encoding="utf-8")
    html_path.write_text(render_action_ledger_html(report), encoding="utf-8")
    return [json_path, html_path]


def render_action_ledger_html(report: ActionLedgerReport) -> str:
    rows = "".join(_row(item) for item in report.items[:80]) or '<tr><td colspan="7">暂无任务账本</td></tr>'
    recs = "".join(f"<li>{escape(x)}</li>" for x in report.recommendations) or "<li>暂无建议</li>"
    return f'''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>DingMemo 任务风险账本</title><style>
:root{{--ink:#14211d;--muted:#63736a;--paper:#f5ecd8;--card:#fffaf0;--green:#285f50;--amber:#bd741b;--red:#99351f;--line:#ddc9a6;--shadow:0 22px 70px rgba(58,43,20,.14)}}*{{box-sizing:border-box}}body{{margin:0;font-family:"Avenir Next","PingFang SC",sans-serif;color:var(--ink);background:radial-gradient(circle at 8% 0,rgba(189,116,27,.22),transparent 28rem),linear-gradient(135deg,#fbf4e3,#ecdfc4)}}.wrap{{width:min(1200px,calc(100% - 34px));margin:auto}}header{{padding:56px 0 28px;display:grid;grid-template-columns:1.1fr .9fr;gap:22px;align-items:end}}h1,h2,h3{{margin:0}}h1{{font-family:"Songti SC",serif;font-size:clamp(44px,7vw,86px);line-height:.94;letter-spacing:-.06em;margin-top:14px}}.lead{{color:var(--muted);font-size:18px;line-height:1.75}}.pill,.tag{{display:inline-flex;border-radius:999px;padding:7px 10px;font-size:12px;font-weight:900}}.pill{{border:1px solid rgba(189,116,27,.35);background:rgba(255,224,163,.45);color:#73440b}}.tag{{background:rgba(40,95,80,.10);color:var(--green);margin:3px}}.hero,.card{{background:rgba(255,250,240,.82);border:1px solid rgba(20,33,29,.10);border-radius:30px;box-shadow:var(--shadow);padding:22px}}.metrics{{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:18px 0 34px}}.metric{{background:var(--card);border:1px solid rgba(20,33,29,.10);border-radius:24px;padding:18px}}.metric b{{font-family:"Songti SC",serif;font-size:42px;line-height:.9;display:block}}.metric span{{color:var(--muted);font-size:13px}}section{{padding:30px 0}}table{{width:100%;border-collapse:separate;border-spacing:0 10px}}th{{text-align:left;color:var(--muted);font-size:12px}}td{{background:rgba(255,250,240,.88);border-top:1px solid rgba(20,33,29,.09);border-bottom:1px solid rgba(20,33,29,.09);padding:14px;vertical-align:top}}td:first-child{{border-left:1px solid rgba(20,33,29,.09);border-radius:18px 0 0 18px}}td:last-child{{border-right:1px solid rgba(20,33,29,.09);border-radius:0 18px 18px 0}}.high{{color:var(--red);font-weight:900}}ul{{padding-left:20px;color:var(--muted);line-height:1.65}}footer{{padding:42px 0 68px;color:var(--muted);text-align:center;font-size:13px}}@media(max-width:760px){{header,.metrics{{grid-template-columns:1fr}}table{{font-size:13px}}}}
</style></head><body><main class="wrap"><header><div><span class="pill">Action Ledger · Follow-up Agent</span><h1>任务风险账本</h1><p class="lead">把群聊、@我、单聊、待办和会议里的动作、风险、问题、决策抽成可追踪账本，为下一步执行 Agent 做准备。</p></div><div class="hero"><h3>Run</h3><p>{escape(report.run_dir)}</p><p style="color:var(--muted)">只读生成；写回待办/消息必须另行确认。</p></div></header><div class="metrics"><div class="metric"><b>{len(report.items)}</b><span>账本条目</span></div><div class="metric"><b>{report.open_count}</b><span>待处理</span></div><div class="metric"><b>{report.risk_count}</b><span>风险</span></div><div class="metric"><b>{report.decision_count}</b><span>决策</span></div></div><section><div class="card"><table><thead><tr><th>类型</th><th>优先级</th><th>状态</th><th>项目</th><th>owner</th><th>来源</th><th>内容</th></tr></thead><tbody>{rows}</tbody></table></div></section><section><div class="card"><h3>建议</h3><ul>{recs}</ul></div></section></main><footer class="wrap">DingMemo Action Ledger · 本地只读生成。</footer></body></html>'''


def _add_from_message(items: List[LedgerItem], source: str, context: str, msg: dict) -> None:
    text = message_content(msg)
    if not text:
        return
    labels = classify_work_text(text)
    for label in labels:
        kind = label if label in {"risk", "decision", "question"} else "action"
        priority = "高" if kind == "risk" or any(word in text for word in ("告警", "阻塞", "失败", "异常")) else "中"
        status = "待处理" if kind in {"action", "risk", "question"} else "已记录"
        owner = message_sender(msg) or "待识别"
        item = LedgerItem(kind=kind, priority=priority, status=status, project=project_name(f"{context} {text}"), owner=owner, source=source, text=compact(text, 220))
        add_unique(item.evidence, f"{context}：{compact(text, 220)}", 4)
        items.append(item)


def _kind_from_text(text: str) -> str:
    labels = classify_work_text(text)
    if "risk" in labels:
        return "risk"
    if "decision" in labels:
        return "decision"
    if "question" in labels:
        return "question"
    return "action"


def _dedupe_items(items: List[LedgerItem]) -> List[LedgerItem]:
    seen = {}
    for item in items:
        key = (item.kind, item.project, item.owner, item.text[:80])
        if key not in seen:
            seen[key] = item
        else:
            for ev in item.evidence:
                add_unique(seen[key].evidence, ev, 6)
    return list(seen.values())


def _priority_rank(priority: str) -> int:
    return {"高": 0, "中": 1, "低": 2}.get(priority, 3)


def _kind_rank(kind: str) -> int:
    return {"risk": 0, "action": 1, "question": 2, "decision": 3}.get(kind, 9)


def _recommendations(items: List[LedgerItem]) -> List[str]:
    recs: List[str] = []
    risks = [x for x in items if x.kind == "risk"]
    actions = [x for x in items if x.kind == "action"]
    if risks:
        recs.append("先处理高优先级风险，再把处理结论沉淀回项目卡片。")
    if actions:
        recs.append("将动作项按 owner 分组，下一版可生成待办草稿并走确认后写回。")
    if any(x.owner == "待识别" for x in items):
        recs.append("部分条目缺少 owner，需要结合上下文窗口和 @对象做责任人推断。")
    if any(x.kind == "decision" for x in items):
        recs.append("决策类条目应进入项目记忆，避免后续会议重复讨论。")
    return recs


def _row(item: LedgerItem) -> str:
    priority_class = ' class="high"' if item.priority == "高" else ""
    return f'<tr><td>{escape(item.kind)}</td><td{priority_class}>{escape(item.priority)}</td><td>{escape(item.status)}</td><td>{escape(item.project)}</td><td>{escape(item.owner)}</td><td>{escape(item.source)}</td><td>{escape(item.text)}</td></tr>'
