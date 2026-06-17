import json
from collections import Counter
from dataclasses import dataclass, field
from html import escape
from pathlib import Path
from typing import Dict, List

from .signals import (
    ACTION_WORDS,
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
class ProjectEntity:
    name: str
    status: str = "观察中"
    confidence: int = 0
    evidence_count: int = 0
    sources: List[str] = field(default_factory=list)
    people: List[str] = field(default_factory=list)
    risks: List[str] = field(default_factory=list)
    actions: List[str] = field(default_factory=list)
    decisions: List[str] = field(default_factory=list)
    questions: List[str] = field(default_factory=list)
    timeline: List[str] = field(default_factory=list)
    evidence: List[str] = field(default_factory=list)


@dataclass
class ProjectEntityReport:
    run_dir: str
    projects: List[ProjectEntity]
    source_counts: Dict[str, int]
    recommendations: List[str]


def build_project_entity_report(run_dir: Path) -> ProjectEntityReport:
    run_dir = Path(run_dir)
    projects: Dict[str, ProjectEntity] = {}
    source_counts: Counter = Counter()

    def entity(name: str) -> ProjectEntity:
        projects.setdefault(name, ProjectEntity(name=name))
        return projects[name]

    def add_signal(name: str, source: str, text: str, people: List[str] = None, prefix: str = "") -> None:
        p = entity(project_name(name or text))
        p.evidence_count += 1
        source_counts[source] += 1
        add_unique(p.sources, source)
        for person in people or []:
            add_unique(p.people, person, 16)
        evidence = f"{prefix}{compact(text or name, 180)}"
        add_unique(p.evidence, evidence, 12)
        add_unique(p.timeline, f"{source}：{compact(text or name, 120)}", 14)
        labels = classify_work_text(text)
        if "risk" in labels:
            add_unique(p.risks, compact(text, 140), 10)
        if "action" in labels:
            add_unique(p.actions, compact(text, 140), 10)
        if "decision" in labels:
            add_unique(p.decisions, compact(text, 140), 8)
        if "question" in labels:
            add_unique(p.questions, compact(text, 140), 8)

    for event in iter_calendar_events(run_dir):
        title = event.get("summary") or "未命名日程"
        attendees = [a.get("displayName") for a in event.get("attendees") or [] if a.get("displayName")]
        add_signal(title, "calendar", title, attendees, "会议：")

    for todo in iter_todos(run_dir):
        subject = todo.get("subject") or todo.get("title") or "未命名待办"
        creator = todo.get("creatorName") or todo.get("creator")
        add_signal(subject, "todo", f"待办：{subject}", [creator] if creator else [], "待办：")

    for group, msg in iter_mentions(run_dir):
        text = message_content(msg)
        sender = message_sender(msg)
        add_signal(f"{group} {text}", "mention", text, [sender] if sender else [], f"@我/{group}：")

    for group, msg in iter_enriched_group_messages(run_dir):
        text = message_content(msg)
        sender = message_sender(msg)
        add_signal(f"{group} {text}", "group", text, [sender] if sender else [], f"群聊/{group}：")

    for peer, msg in iter_enriched_direct_messages(run_dir):
        text = message_content(msg)
        sender = message_sender(msg) or peer
        add_signal(f"{peer} {text}", "direct", text, [sender, peer], f"单聊/{peer}：")

    for p in projects.values():
        p.confidence = min(100, p.evidence_count * 6 + len(p.sources) * 12 + len(p.people) * 2)
        if p.risks:
            p.status = "风险处理中"
        elif p.actions or p.questions:
            p.status = "推进中"
        elif "calendar" in p.sources and p.evidence_count <= 2:
            p.status = "会议同步"
        elif p.evidence_count >= 4:
            p.status = "活跃"
        else:
            p.status = "观察中"

    ordered = sorted(projects.values(), key=lambda x: (-x.confidence, -x.evidence_count, x.name))[:36]
    recommendations = _recommendations(ordered, source_counts)
    return ProjectEntityReport(str(run_dir), ordered, dict(source_counts), recommendations)


def write_project_entity_outputs(report: ProjectEntityReport, out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "project_entities.json"
    html_path = out_dir / "project_entities.html"
    json_path.write_text(json.dumps(to_dict(report), ensure_ascii=False, indent=2), encoding="utf-8")
    html_path.write_text(render_project_entity_html(report), encoding="utf-8")
    return [json_path, html_path]


def render_project_entity_html(report: ProjectEntityReport) -> str:
    cards = "".join(_project_card(p) for p in report.projects[:18]) or '<div class="empty">暂无项目实体</div>'
    recs = "".join(f"<li>{escape(x)}</li>" for x in report.recommendations) or "<li>暂无建议</li>"
    sources = "".join(f'<span class="tag">{escape(k)} {v}</span>' for k, v in report.source_counts.items()) or '<span class="tag">no source</span>'
    return f'''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>DingMemo 项目实体分析</title><style>
:root{{--ink:#18201d;--muted:#657269;--paper:#f8f0dc;--card:#fffaf0;--green:#285f50;--blue:#1f5d7a;--amber:#bd741b;--red:#99351f;--line:#ddc9a6;--shadow:0 22px 70px rgba(58,43,20,.16)}}*{{box-sizing:border-box}}body{{margin:0;font-family:"Avenir Next","PingFang SC",sans-serif;color:var(--ink);background:linear-gradient(135deg,#fbf4e3,#ecdfc4)}}body:before{{content:"";position:fixed;inset:0;background:radial-gradient(circle at 12% 8%,rgba(189,116,27,.24),transparent 26rem),radial-gradient(circle at 84% 20%,rgba(40,95,80,.20),transparent 28rem);pointer-events:none}}.wrap{{position:relative;width:min(1200px,calc(100% - 34px));margin:auto}}header{{padding:56px 0 28px;display:grid;grid-template-columns:1.15fr .85fr;gap:22px;align-items:end}}.pill,.tag{{display:inline-flex;border-radius:999px;padding:7px 10px;font-size:12px;font-weight:900}}.pill{{border:1px solid rgba(189,116,27,.35);background:rgba(255,224,163,.45);color:#73440b}}.tag{{background:rgba(40,95,80,.10);color:var(--green);margin:3px}}h1,h2,h3{{margin:0}}h1{{font-family:"Songti SC",serif;font-size:clamp(44px,7vw,86px);line-height:.94;letter-spacing:-.06em;margin-top:14px}}.lead{{color:var(--muted);font-size:18px;line-height:1.75}}.hero,.card{{background:rgba(255,250,240,.82);border:1px solid rgba(24,32,29,.10);border-radius:30px;box-shadow:var(--shadow);padding:22px}}.metrics{{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:18px 0 34px}}.metric{{background:var(--card);border:1px solid rgba(24,32,29,.10);border-radius:24px;padding:18px}}.metric b{{font-family:"Songti SC",serif;font-size:42px;line-height:.9;display:block}}.metric span{{color:var(--muted);font-size:13px}}section{{padding:30px 0}}.head{{display:flex;justify-content:space-between;gap:20px;align-items:end;margin-bottom:16px}}.k{{color:var(--amber);font-weight:900;letter-spacing:.14em;font-size:12px;text-transform:uppercase}}h2{{font-family:"Songti SC",serif;font-size:clamp(32px,4vw,54px);line-height:1;letter-spacing:-.05em;margin-top:8px}}.desc{{max-width:650px;color:var(--muted);line-height:1.7}}.grid{{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}}.status{{display:inline-flex;border-radius:999px;padding:7px 10px;background:#e2efdd;color:var(--green);font-size:12px;font-weight:900}}.status.hot{{background:#ffe0d1;color:var(--red)}}ul{{padding-left:20px;color:var(--muted);line-height:1.65}}.empty{{padding:20px;border-radius:22px;background:rgba(40,95,80,.08);color:var(--muted)}}footer{{padding:42px 0 68px;color:var(--muted);text-align:center;font-size:13px}}@media(max-width:900px){{header,.grid,.metrics{{grid-template-columns:1fr 1fr}}}}@media(max-width:640px){{header,.grid,.metrics{{grid-template-columns:1fr}}.head{{display:block}}}}
</style></head><body><main class="wrap"><header><div><span class="pill">Project Entity · Market-inspired PM Agent</span><h1>项目实体分析</h1><p class="lead">借鉴 Copilot / Gemini / Slack AI / Glean 的“跨应用上下文 + 摘要 + 企业搜索”模式，把钉钉一天的数据聚合为可追溯项目实体。</p></div><div class="hero"><h3>来源覆盖</h3><p>{sources}</p><p style="color:var(--muted)">Run: {escape(report.run_dir)}</p></div></header><div class="metrics"><div class="metric"><b>{len(report.projects)}</b><span>项目实体</span></div><div class="metric"><b>{sum(report.source_counts.values())}</b><span>证据信号</span></div><div class="metric"><b>{sum(1 for p in report.projects if p.risks)}</b><span>风险项目</span></div><div class="metric"><b>{sum(1 for p in report.projects if p.actions)}</b><span>有动作项目</span></div></div><section><div class="head"><div><div class="k">Projects</div><h2>项目进展卡片</h2></div><p class="desc">每张卡片给出状态、置信度、相关人、风险、动作、决策和原始证据摘要。</p></div><div class="grid">{cards}</div></section><section><div class="card"><h3>建议</h3><ul>{recs}</ul></div></section></main><footer class="wrap">DingMemo Project Entity · 只读分析，本地生成。</footer></body></html>'''


def _project_card(p: ProjectEntity) -> str:
    status_class = " hot" if p.status == "风险处理中" else ""
    people = "、".join(p.people[:6]) or "未识别"
    sources = "".join(f'<span class="tag">{escape(s)}</span>' for s in p.sources)
    risks = "".join(f"<li>{escape(x)}</li>" for x in p.risks[:3]) or "<li>暂无风险</li>"
    actions = "".join(f"<li>{escape(x)}</li>" for x in p.actions[:3]) or "<li>暂无动作</li>"
    evidence = "".join(f"<li>{escape(x)}</li>" for x in p.evidence[:3]) or "<li>暂无证据</li>"
    return f'<article class="card"><h3>{escape(p.name)}</h3><span class="status{status_class}">{escape(p.status)}</span><span class="tag">置信度 {p.confidence}</span><div>{sources}</div><p style="color:var(--muted)">相关人：{escape(people)}</p><h4>风险</h4><ul>{risks}</ul><h4>动作</h4><ul>{actions}</ul><h4>证据</h4><ul>{evidence}</ul></article>'


def _recommendations(projects: List[ProjectEntity], source_counts: Counter) -> List[str]:
    items: List[str] = []
    risky = [p for p in projects if p.risks]
    if risky:
        items.append(f"优先复盘 {len(risky)} 个风险项目，按负责人、阻塞点、下一步动作生成 follow-up。")
    no_people = [p.name for p in projects if not p.people]
    if no_people:
        items.append("部分项目缺少明确相关人，建议补齐稳定人员实体和 owner 推断。")
    if source_counts.get("group", 0) and not source_counts.get("direct", 0):
        items.append("今天项目证据主要来自群聊，单聊信号不足；可以扩大直接协作人补采范围。")
    if source_counts.get("calendar", 0):
        items.append("将会议标题与群聊主题合并为项目时间线，可进一步生成会前 brief 和会后纪要。")
    return items
