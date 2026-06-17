import json
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from html import escape
from pathlib import Path
from typing import Dict, List, Tuple

from .report_io import to_dict, write_json_html
from .signals import compact, get_path, load_json


@dataclass
class EntityNode:
    id: str
    type: str
    name: str
    weight: int = 1
    evidence: List[str] = field(default_factory=list)


@dataclass
class EntityEdge:
    source: str
    target: str
    relation: str
    weight: int = 1
    evidence: List[str] = field(default_factory=list)


@dataclass
class EntityCluster:
    name: str
    node_ids: List[str]
    summary: str


@dataclass
class EntityNetworkReport:
    run_dir: str
    nodes: List[EntityNode]
    edges: List[EntityEdge]
    clusters: List[EntityCluster]
    hubs: List[EntityNode]
    risk_hotspots: List[EntityNode]
    metrics: Dict[str, float]
    recommendations: List[str]


def build_entity_network_report(run_dir: Path) -> EntityNetworkReport:
    run_dir = Path(run_dir)
    nodes: Dict[str, EntityNode] = {}
    edges: Dict[Tuple[str, str, str], EntityEdge] = {}

    def add_node(type_: str, name: str, weight: int = 1, evidence: str = "") -> EntityNode:
        name = compact(name or "未知", 80)
        node_id = f"{type_}:{name}"
        node = nodes.setdefault(node_id, EntityNode(id=node_id, type=type_, name=name))
        node.weight += weight
        _add(node.evidence, evidence)
        return node

    def add_edge(source: EntityNode, target: EntityNode, relation: str, weight: int = 1, evidence: str = "") -> None:
        key = (source.id, target.id, relation)
        edge = edges.setdefault(key, EntityEdge(source=source.id, target=target.id, relation=relation))
        edge.weight += weight
        _add(edge.evidence, evidence)

    identity = load_json(run_dir / "reports" / "identity_layer.json")
    for item in identity.get("identities", []) if isinstance(identity, dict) else []:
        person = add_node("person", item.get("display_name") or item.get("name"), 2, "身份层")
        for dept in item.get("departments") or []:
            org = add_node("org", dept, 2, "通讯录部门")
            add_edge(person, org, "belongs_to", 2, "通讯录归属")
        for role in item.get("roles") or []:
            role_node = add_node("role", role, 1, "画像角色")
            add_edge(person, role_node, "has_role", 1, "角色识别")

    projects = load_json(run_dir / "reports" / "project_entities.json")
    for item in projects.get("projects", []) if isinstance(projects, dict) else []:
        project = add_node("project", item.get("name"), 4 + len(item.get("risks") or []), item.get("status") or "项目")
        for person_name in item.get("people") or []:
            person = add_node("person", person_name, 2, f"参与项目 {project.name}")
            add_edge(person, project, "works_on", 2, "项目相关人")
        for risk_text in item.get("risks") or []:
            risk = add_node("risk", compact(risk_text, 60), 3, project.name)
            add_edge(project, risk, "has_risk", 3, risk_text)
        for action_text in item.get("actions") or []:
            action = add_node("action", compact(action_text, 60), 2, project.name)
            add_edge(project, action, "has_action", 2, action_text)

    ledger = load_json(run_dir / "reports" / "action_ledger.json")
    for item in ledger.get("items", []) if isinstance(ledger, dict) else []:
        project = add_node("project", item.get("project"), 2, "账本项目")
        owner = add_node("person", item.get("owner") or "待识别", 2, "账本 owner")
        add_edge(owner, project, "owns", 2, item.get("text") or "")
        if item.get("kind") == "risk":
            risk = add_node("risk", compact(item.get("text"), 60), 2, item.get("source") or "ledger")
            add_edge(project, risk, "has_risk", 2, item.get("text") or "")

    top = load_json(run_dir / "raw" / "top_conversations.json")
    for conv in get_path(top, "result", "conversations", default=[]) or []:
        channel = add_node("channel", conv.get("title") or "未知会话", 1 + int(conv.get("unreadPoint") or 0), "置顶会话")
        for project in [n for n in nodes.values() if n.type == "project" and _related(n.name, channel.name)]:
            add_edge(project, channel, "discussed_in", 2, "会话名匹配项目")

    node_list = sorted(nodes.values(), key=lambda x: (-x.weight, x.type, x.name))
    edge_list = sorted(edges.values(), key=lambda x: (-x.weight, x.relation, x.source, x.target))
    degree = Counter()
    for edge in edge_list:
        degree[edge.source] += edge.weight
        degree[edge.target] += edge.weight
    hubs = sorted(node_list, key=lambda n: (0 if n.type in {"person", "org"} else 1, -degree[n.id], -n.weight, n.name))[:10]
    risk_hotspots = [n for n in node_list if n.type == "project" and any(e.source == n.id and e.relation == "has_risk" for e in edge_list)][:10]
    clusters = _clusters(node_list, edge_list)
    node_count = len(node_list)
    density = round(len(edge_list) / max(1, node_count * (node_count - 1)), 4)
    metrics = {"node_count": node_count, "edge_count": len(edge_list), "density": density, "hub_count": len(hubs), "risk_hotspot_count": len(risk_hotspots)}
    return EntityNetworkReport(str(run_dir), node_list, edge_list, clusters, hubs, risk_hotspots, metrics, _recommendations(hubs, risk_hotspots, metrics))


def write_entity_network_outputs(report: EntityNetworkReport, out_dir: Path):
    return write_json_html(out_dir, "entity_network", report, render_entity_network_html(report))


def render_entity_network_html(report: EntityNetworkReport) -> str:
    graph = _render_svg(report)
    hubs = "".join(f"<li><b>{escape(n.name)}</b> · {escape(n.type)} · weight {n.weight}</li>" for n in report.hubs[:8]) or "<li>暂无枢纽</li>"
    risks = "".join(f"<li><b>{escape(n.name)}</b> · weight {n.weight}</li>" for n in report.risk_hotspots[:8]) or "<li>暂无风险热点</li>"
    clusters = "".join(f"<li><b>{escape(c.name)}</b>：{escape(c.summary)}</li>" for c in report.clusters[:8]) or "<li>暂无社群</li>"
    recs = "".join(f"<li>{escape(x)}</li>" for x in report.recommendations)
    return f'''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>DingMemo 异构关系图</title><style>{_css()}</style></head><body><main class="wrap"><header><span class="pill">Entity Network · 人 / 项目 / 组织 / 风险 / 会话</span><h1>工作知识网络</h1><p>这不是单纯人员关系图，而是把人、项目、组织、会话、风险、任务放进同一张工作网络里，分析协作结构和风险传播。</p></header><div class="metrics"><div><b>{int(report.metrics['node_count'])}</b><span>节点</span></div><div><b>{int(report.metrics['edge_count'])}</b><span>关系</span></div><div><b>{int(report.metrics['risk_hotspot_count'])}</b><span>风险项目</span></div><div><b>{report.metrics['density']}</b><span>网络密度</span></div></div><section class="panel">{graph}</section><section class="grid"><article><h2>枢纽节点</h2><ul>{hubs}</ul></article><article><h2>风险热点</h2><ul>{risks}</ul></article><article><h2>结构社群</h2><ul>{clusters}</ul></article></section><section class="panel"><h2>专业建议</h2><ul>{recs}</ul></section></main></body></html>'''


def _render_svg(report: EntityNetworkReport) -> str:
    nodes = report.nodes[:36]
    by_id = {n.id: i for i, n in enumerate(nodes)}
    width, height, cx, cy = 980, 620, 490, 310
    rings = {"project": 120, "person": 210, "org": 280, "channel": 280, "risk": 160, "action": 250, "role": 300}
    colors = {"project": "#bd741b", "person": "#285f50", "org": "#1f5d7a", "channel": "#6d5d8f", "risk": "#99351f", "action": "#8a7a25", "role": "#647269"}
    import math
    positions = {}
    for i, node in enumerate(nodes):
        angle = 2 * math.pi * i / max(1, len(nodes))
        radius = rings.get(node.type, 260)
        positions[node.id] = (cx + math.cos(angle) * radius, cy + math.sin(angle) * radius)
    edge_svg = []
    for edge in report.edges[:80]:
        if edge.source in positions and edge.target in positions:
            x1, y1 = positions[edge.source]
            x2, y2 = positions[edge.target]
            edge_svg.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="rgba(20,33,29,.18)" stroke-width="{min(5, 1 + edge.weight / 2):.1f}" />')
    node_svg = []
    for node in nodes:
        x, y = positions[node.id]
        r = min(24, 8 + node.weight / 2)
        color = colors.get(node.type, "#647269")
        label = escape(node.name[:12])
        node_svg.append(f'<g><circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" fill="{color}" opacity=".92"/><text x="{x + r + 4:.1f}" y="{y + 4:.1f}" font-size="12" fill="#17211d">{label}</text></g>')
    legend = ''.join(f'<span><i style="background:{color}"></i>{escape(kind)}</span>' for kind, color in colors.items())
    return f'<div class="legend">{legend}</div><svg viewBox="0 0 {width} {height}" role="img" aria-label="实体关系图">{"".join(edge_svg)}{"".join(node_svg)}</svg>'


def _clusters(nodes: List[EntityNode], edges: List[EntityEdge]) -> List[EntityCluster]:
    related = defaultdict(set)
    for edge in edges:
        related[edge.source].add(edge.target)
        related[edge.target].add(edge.source)
    clusters = []
    for project in [n for n in nodes if n.type == "project"][:10]:
        members = sorted(related.get(project.id, set()))[:16]
        summary = f"围绕 {project.name} 连接 {len(members)} 个实体，包含人员、风险、任务或会话。"
        clusters.append(EntityCluster(project.name, [project.id, *members], summary))
    return clusters


def _recommendations(hubs: List[EntityNode], risk_hotspots: List[EntityNode], metrics: Dict[str, float]) -> List[str]:
    items = []
    if hubs:
        items.append(f"优先保护枢纽节点 {hubs[0].name} 的注意力：TA 连接了最多项目/风险/组织信号。")
    if risk_hotspots:
        items.append("风险热点项目需要建立 owner、关闭条件和下一次复盘时间，而不是只停留在群聊讨论。")
    if metrics.get("density", 0) < 0.05:
        items.append("网络较稀疏，说明依据中心还不够完整；建议补单聊、文档和会议听记详情。")
    else:
        items.append("网络已有明显结构，可用于生成项目会前 brief 和跨组织同步清单。")
    return items


def _related(a: str, b: str) -> bool:
    a = (a or "").lower().replace(" ", "")
    b = (b or "").lower().replace(" ", "")
    return bool(a and b and (a in b or b in a or any(token and token in b for token in a.split("/"))))


def _add(items: List[str], value: str) -> None:
    value = compact(value or "", 160)
    if value and value not in items:
        items.append(value)


def _css() -> str:
    return ':root{--ink:#14211d;--muted:#63736a;--card:#fffaf0;--green:#285f50;--amber:#bd741b;--red:#99351f}*{box-sizing:border-box}body{margin:0;font-family:"Avenir Next","PingFang SC",sans-serif;color:var(--ink);background:radial-gradient(circle at 8% 0,rgba(189,116,27,.22),transparent 28rem),linear-gradient(135deg,#fbf4e3,#ecdfc4)}.wrap{width:min(1220px,calc(100% - 34px));margin:auto}header{padding:58px 0 24px}h1{font-family:"Songti SC",serif;font-size:clamp(46px,7vw,92px);line-height:.9;margin:14px 0;letter-spacing:-.06em}p,li{color:var(--muted);line-height:1.65}.pill{display:inline-flex;border-radius:999px;background:#ffe4ad;color:#70420e;padding:8px 12px;font-weight:900;font-size:12px}.metrics{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:16px 0 26px}.metrics div,.panel,article{background:rgba(255,250,240,.84);border:1px solid rgba(20,33,29,.1);border-radius:28px;padding:20px;box-shadow:0 20px 60px rgba(58,43,20,.12)}.metrics b{font-family:"Songti SC",serif;font-size:42px;display:block}.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin:16px 0}.legend{display:flex;gap:10px;flex-wrap:wrap;margin-bottom:10px}.legend span{font-size:12px;color:var(--muted)}.legend i{display:inline-block;width:10px;height:10px;border-radius:999px;margin-right:5px}svg{width:100%;height:auto;background:rgba(255,255,255,.25);border-radius:22px}@media(max-width:900px){.grid,.metrics{grid-template-columns:1fr}}'
