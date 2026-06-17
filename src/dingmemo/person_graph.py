import json
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from html import escape
from itertools import combinations
from pathlib import Path
from typing import Dict, List, Tuple

from .signals import (
    ACTION_WORDS,
    RISK_WORDS,
    add_unique,
    compact,
    iter_calendar_events,
    iter_contact_candidates,
    iter_enriched_direct_messages,
    iter_enriched_group_messages,
    iter_mentions,
    message_content,
    message_sender,
    normalize_person_name,
    project_name,
)
from .report_io import to_dict



@dataclass
class PersonNode:
    name: str
    score: int = 0
    channels: List[str] = field(default_factory=list)
    roles: List[str] = field(default_factory=list)
    projects: List[str] = field(default_factory=list)
    risks: List[str] = field(default_factory=list)
    actions: List[str] = field(default_factory=list)
    evidence: List[str] = field(default_factory=list)


@dataclass
class PersonEdge:
    source: str
    target: str
    weight: int = 0
    contexts: List[str] = field(default_factory=list)


@dataclass
class PersonGraphReport:
    run_dir: str
    people: List[PersonNode]
    edges: List[PersonEdge]
    role_counts: Dict[str, int]
    recommendations: List[str]


def build_person_graph_report(run_dir: Path) -> PersonGraphReport:
    run_dir = Path(run_dir)
    people: Dict[str, PersonNode] = {}
    edges: Dict[Tuple[str, str], PersonEdge] = {}
    group_senders: Dict[str, List[str]] = defaultdict(list)

    def node(name: str) -> PersonNode:
        people.setdefault(name, PersonNode(name=name))
        return people[name]

    def add_person(name: str, channel: str, role: str, evidence: str, project_text: str = "", score: int = 1) -> None:
        name = normalize_person_name(name)
        if not name:
            return
        p = node(name)
        p.score += score
        add_unique(p.channels, channel, 8)
        add_unique(p.roles, role, 10)
        add_unique(p.evidence, evidence, 10)
        if project_text:
            add_unique(p.projects, project_name(project_text), 8)
        if any(word in evidence for word in RISK_WORDS):
            add_unique(p.risks, compact(evidence, 120), 8)
            add_unique(p.roles, "风险信号源", 10)
        if any(word in evidence for word in ACTION_WORDS):
            add_unique(p.actions, compact(evidence, 120), 8)
            add_unique(p.roles, "动作发起者", 10)
        if "robot" in name.lower() or "机器人" in name or "告警" in evidence:
            add_unique(p.roles, "机器人/告警源", 10)

    def add_edge(a: str, b: str, context: str, weight: int = 1) -> None:
        a = normalize_person_name(a)
        b = normalize_person_name(b)
        if not a or not b or a == b:
            return
        key = tuple(sorted((a, b)))
        edge = edges.setdefault(key, PersonEdge(source=key[0], target=key[1]))
        edge.weight += weight
        add_unique(edge.contexts, context, 8)

    for event in iter_calendar_events(run_dir):
        title = event.get("summary") or "未命名会议"
        attendees = [normalize_person_name(a.get("displayName")) for a in event.get("attendees") or []]
        attendees = [a for a in attendees if a]
        for attendee in attendees:
            add_person(attendee, "calendar", "会议参与者", f"参会：{title}", title, 3)
        for a, b in combinations(attendees[:12], 2):
            add_edge(a, b, f"共同参会：{title}", 2)

    for name, item in iter_contact_candidates(run_dir):
        title = item.get("title") or item.get("deptName") or item.get("department") or "通讯录候选"
        add_person(name, "contact", "组织成员", f"通讯录：{compact(title, 80)}", "", 1)

    for group, msg in iter_mentions(run_dir):
        sender = message_sender(msg)
        text = message_content(msg)
        add_person(sender, "mention", "直接触达我", f"{group}：{compact(text)}", text, 4)
        group_senders[group].append(sender)

    for group, msg in iter_enriched_group_messages(run_dir):
        sender = message_sender(msg)
        text = message_content(msg)
        add_person(sender, "group", "群聊参与者", f"{group}：{compact(text)}", f"{group} {text}", 2)
        group_senders[group].append(sender)

    for peer, msg in iter_enriched_direct_messages(run_dir):
        sender = message_sender(msg) or peer
        text = message_content(msg)
        add_person(peer, "direct", "直接协作对象", f"单聊：{compact(text)}", text, 4)
        add_person(sender, "direct", "单聊发言人", f"单聊/{peer}：{compact(text)}", text, 3)
        add_edge(peer, sender, f"单聊：{peer}", 3)

    for group, senders in group_senders.items():
        top = [name for name, _ in Counter(s for s in senders if s).most_common(8)]
        for a, b in combinations(top, 2):
            add_edge(a, b, f"共同活跃群：{group}", 1)

    role_counts = Counter(role for p in people.values() for role in p.roles)
    ordered_people = sorted(people.values(), key=lambda x: (-x.score, x.name))[:50]
    ordered_edges = sorted(edges.values(), key=lambda x: (-x.weight, x.source, x.target))[:80]
    return PersonGraphReport(str(run_dir), ordered_people, ordered_edges, dict(role_counts), _recommendations(ordered_people, ordered_edges))


def write_person_graph_outputs(report: PersonGraphReport, out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "person_graph.json"
    html_path = out_dir / "person_graph.html"
    json_path.write_text(json.dumps(to_dict(report), ensure_ascii=False, indent=2), encoding="utf-8")
    html_path.write_text(render_person_graph_html(report), encoding="utf-8")
    return [json_path, html_path]


def render_person_graph_html(report: PersonGraphReport) -> str:
    people = "".join(_person_card(p) for p in report.people[:18]) or '<div class="empty">暂无人员节点</div>'
    edges = "".join(_edge_row(e) for e in report.edges[:30]) or '<li>暂无协作边</li>'
    role_counts = "".join(f'<span class="tag">{escape(k)} {v}</span>' for k, v in report.role_counts.items()) or '<span class="tag">无角色</span>'
    recs = "".join(f"<li>{escape(x)}</li>" for x in report.recommendations) or "<li>暂无建议</li>"
    return f'''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>DingMemo 人员关系分析</title><style>
:root{{--ink:#14211d;--muted:#63736a;--paper:#f5ecd8;--card:#fffaf0;--green:#285f50;--amber:#bd741b;--line:#ddc9a6;--shadow:0 22px 70px rgba(58,43,20,.14)}}*{{box-sizing:border-box}}body{{margin:0;font-family:"Avenir Next","PingFang SC",sans-serif;color:var(--ink);background:radial-gradient(circle at 10% 0,rgba(189,116,27,.22),transparent 28rem),radial-gradient(circle at 92% 18%,rgba(40,95,80,.20),transparent 28rem),linear-gradient(135deg,#fbf4e3,#ecdfc4)}}.wrap{{width:min(1200px,calc(100% - 34px));margin:auto}}header{{padding:56px 0 28px;display:grid;grid-template-columns:1.1fr .9fr;gap:22px;align-items:end}}h1,h2,h3{{margin:0}}h1{{font-family:"Songti SC",serif;font-size:clamp(44px,7vw,86px);line-height:.94;letter-spacing:-.06em;margin-top:14px}}.lead{{color:var(--muted);font-size:18px;line-height:1.75}}.pill,.tag{{display:inline-flex;border-radius:999px;padding:7px 10px;font-size:12px;font-weight:900}}.pill{{border:1px solid rgba(189,116,27,.35);background:rgba(255,224,163,.45);color:#73440b}}.tag{{background:rgba(40,95,80,.10);color:var(--green);margin:3px}}.hero,.card{{background:rgba(255,250,240,.82);border:1px solid rgba(20,33,29,.10);border-radius:30px;box-shadow:var(--shadow);padding:22px}}.metrics{{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:18px 0 34px}}.metric{{background:var(--card);border:1px solid rgba(20,33,29,.10);border-radius:24px;padding:18px}}.metric b{{font-family:"Songti SC",serif;font-size:42px;line-height:.9;display:block}}.metric span{{color:var(--muted);font-size:13px}}section{{padding:30px 0}}.head{{display:flex;justify-content:space-between;gap:20px;align-items:end;margin-bottom:16px}}.k{{color:var(--amber);font-weight:900;letter-spacing:.14em;font-size:12px;text-transform:uppercase}}h2{{font-family:"Songti SC",serif;font-size:clamp(32px,4vw,54px);line-height:1;letter-spacing:-.05em;margin-top:8px}}.desc{{max-width:650px;color:var(--muted);line-height:1.7}}.grid{{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}}ul{{padding-left:20px;color:var(--muted);line-height:1.65}}.edge{{padding:12px 0;border-bottom:1px solid rgba(20,33,29,.08)}}.empty{{padding:20px;border-radius:22px;background:rgba(40,95,80,.08);color:var(--muted)}}footer{{padding:42px 0 68px;color:var(--muted);text-align:center;font-size:13px}}@media(max-width:900px){{header,.grid,.metrics{{grid-template-columns:1fr 1fr}}}}@media(max-width:640px){{header,.grid,.metrics{{grid-template-columns:1fr}}.head{{display:block}}}}
</style></head><body><main class="wrap"><header><div><span class="pill">Person Graph · People Intelligence</span><h1>人员关系分析</h1><p class="lead">从日程、群聊、@我、通讯录候选和单聊样本中识别协作角色、项目关联和协作强度。</p></div><div class="hero"><h3>角色分布</h3><p>{role_counts}</p><p style="color:var(--muted)">Run: {escape(report.run_dir)}</p></div></header><div class="metrics"><div class="metric"><b>{len(report.people)}</b><span>人员节点</span></div><div class="metric"><b>{len(report.edges)}</b><span>团队协作</span></div><div class="metric"><b>{sum(1 for p in report.people if p.risks)}</b><span>风险信号源</span></div><div class="metric"><b>{sum(1 for p in report.people if p.actions)}</b><span>动作发起人</span></div></div><section><div class="head"><div><div class="k">People</div><h2>人员画像卡片</h2></div><p class="desc">这里不是绩效评判，而是可追溯的工作留痕视图：TA 在哪些渠道出现、关联哪些项目、发起了什么动作或风险。</p></div><div class="grid">{people}</div></section><section><div class="card"><h3>协作边</h3><ul>{edges}</ul></div></section><section><div class="card"><h3>建议</h3><ul>{recs}</ul></div></section></main><footer class="wrap">DingMemo Person Graph · 本地只读生成。</footer></body></html>'''


def _person_card(p: PersonNode) -> str:
    roles = "".join(f'<span class="tag">{escape(r)}</span>' for r in p.roles) or '<span class="tag">观察中</span>'
    channels = "、".join(p.channels) or "无"
    projects = "、".join(p.projects[:5]) or "未识别"
    evidence = "".join(f"<li>{escape(x)}</li>" for x in p.evidence[:4]) or "<li>暂无证据</li>"
    return f'<article class="card"><h3>{escape(p.name)}</h3><div>{roles}</div><p style="color:var(--muted)">分数 {p.score} · 渠道：{escape(channels)} · 项目：{escape(projects)}</p><ul>{evidence}</ul></article>'


def _edge_row(e: PersonEdge) -> str:
    contexts = "；".join(e.contexts[:3])
    return f'<li class="edge"><b>{escape(e.source)}</b> ↔ <b>{escape(e.target)}</b> · 强度 {e.weight}<br><span>{escape(contexts)}</span></li>'


def _recommendations(people: List[PersonNode], edges: List[PersonEdge]) -> List[str]:
    items: List[str] = []
    top_risk = [p.name for p in people if p.risks][:5]
    if top_risk:
        items.append("风险信号源需要优先回看上下文：" + "、".join(top_risk))
    top_actions = [p.name for p in people if p.actions][:5]
    if top_actions:
        items.append("动作发起人可用于生成今日 follow-up 列表：" + "、".join(top_actions))
    if edges:
        items.append("高强度协作边可反推项目核心小组，用于生成会前背景和跨人同步摘要。")
    if not any("direct" in p.channels for p in people):
        items.append("单聊样本不足，当前画像偏群聊/会议；若要更准，需要扩大单聊补采或按指定人补采。")
    return items
