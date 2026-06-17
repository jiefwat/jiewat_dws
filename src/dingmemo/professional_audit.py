import json
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from html import escape
from pathlib import Path
from typing import Any, Dict, Iterable, List

from .report_io import write_json_html
from .signals import ACTION_WORDS, DECISION_WORDS, QUESTION_WORDS, RISK_WORDS, compact, extract_messages, load_json, message_content, message_sender, project_name


@dataclass
class AuditEvidence:
    source_type: str
    source_name: str
    actor: str
    text: str
    project: str
    signal: str
    raw_ref: str


@dataclass
class ProjectDossier:
    name: str
    status: str
    evidence_count: int
    people: List[str] = field(default_factory=list)
    channels: List[str] = field(default_factory=list)
    risks: List[AuditEvidence] = field(default_factory=list)
    actions: List[AuditEvidence] = field(default_factory=list)
    decisions: List[AuditEvidence] = field(default_factory=list)
    questions: List[AuditEvidence] = field(default_factory=list)
    evidence: List[AuditEvidence] = field(default_factory=list)
    assessment: str = ""
    recommended_moves: List[str] = field(default_factory=list)


@dataclass
class ProfessionalAudit:
    run_dir: str
    executive_findings: List[str]
    projects: List[ProjectDossier]
    people_load: List[Dict[str, Any]]
    channel_load: List[Dict[str, Any]]
    evidence_table: List[AuditEvidence]
    data_gaps: List[str]


def build_professional_audit(run_dir: Path) -> ProfessionalAudit:
    run_dir = Path(run_dir)
    evidence = list(_collect_evidence(run_dir))
    if not evidence:
        return ProfessionalAudit(str(run_dir), [], [], [], [], [], ["没有采集到可分析证据：需要先完成一周 self collect、enrich-day、doc search、minutes detail。"])

    by_project: Dict[str, List[AuditEvidence]] = defaultdict(list)
    for item in evidence:
        by_project[item.project].append(item)

    projects = [_build_dossier(name, items) for name, items in by_project.items()]
    projects = [p for p in projects if _is_material_project(p)]
    projects = sorted(projects, key=lambda x: (-len(x.risks), -x.evidence_count, x.name))[:18]
    people_load = _people_load(evidence)
    channel_load = _channel_load(evidence)
    findings = _executive_findings(projects, people_load, channel_load, evidence)
    gaps = _data_gaps(run_dir, evidence, projects)
    return ProfessionalAudit(str(run_dir), findings, projects, people_load, channel_load, evidence[:200], gaps)


def write_professional_audit_outputs(report: ProfessionalAudit, out_dir: Path):
    return write_json_html(out_dir, "professional_audit", report, render_professional_audit_html(report))


def render_professional_audit_html(report: ProfessionalAudit) -> str:
    findings = "".join(f"<li>{escape(x)}</li>" for x in report.executive_findings) or "<li>暂无结论</li>"
    projects = "".join(_project_card(p) for p in report.projects[:12]) or "<p>暂无项目证据</p>"
    people = "".join(f"<tr><td>{escape(x['name'])}</td><td>{x['evidence']}</td><td>{x['risks']}</td><td>{x['actions']}</td><td>{escape('、'.join(x['projects'][:4]))}</td></tr>" for x in report.people_load[:15])
    channels = "".join(f"<tr><td>{escape(x['name'])}</td><td>{x['evidence']}</td><td>{x['risks']}</td><td>{x['actions']}</td><td>{escape('、'.join(x['projects'][:4]))}</td></tr>" for x in report.channel_load[:12])
    ev_rows = "".join(_evidence_row(e) for e in report.evidence_table[:80])
    gaps = "".join(f"<li>{escape(x)}</li>" for x in report.data_gaps) or "<li>暂无关键数据缺口</li>"
    return f'''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>DingMemo 一周专业审计</title><style>{_css()}</style></head><body><main class="wrap"><header><span class="pill">Evidence-based Professional Audit · 一周真实证据</span><h1>一周工作专业审计</h1><p>这份报告只基于本地 dws 只读采集证据生成。每个判断都回到项目、人员、群聊/文档/会议/待办证据，不做空泛评价。</p></header><section class="hero"><h2>执行摘要</h2><ul>{findings}</ul></section><section><div class="section-head"><h2>项目审计卡片</h2><p>每个项目都有证据数量、风险、动作、决策、参与人和建议动作。</p></div><div class="grid">{projects}</div></section><section class="panel"><h2>人员负载与责任信号</h2><table><thead><tr><th>人</th><th>证据</th><th>风险</th><th>动作</th><th>项目</th></tr></thead><tbody>{people}</tbody></table></section><section class="panel"><h2>会话/渠道承载</h2><table><thead><tr><th>渠道</th><th>证据</th><th>风险</th><th>动作</th><th>项目</th></tr></thead><tbody>{channels}</tbody></table></section><section class="panel"><h2>证据流水</h2><table><thead><tr><th>项目</th><th>信号</th><th>来源</th><th>人</th><th>证据</th></tr></thead><tbody>{ev_rows}</tbody></table></section><section class="panel"><h2>数据缺口</h2><ul>{gaps}</ul></section></main></body></html>'''


def _collect_evidence(run_dir: Path) -> Iterable[AuditEvidence]:
    raw = run_dir / "raw"
    for path in sorted((raw / "enriched").glob("group__*.json")) if (raw / "enriched").exists() else []:
        channel = path.stem.replace("group__", "").replace("_", " ")
        for msg in extract_messages(load_json(path)):
            yield _message_evidence("group", channel, msg, path)
    for path in sorted((raw / "enriched").glob("direct__*.json")) if (raw / "enriched").exists() else []:
        peer = path.stem.replace("direct__", "").replace("_", " ")
        for msg in extract_messages(load_json(path)):
            yield _message_evidence("direct", peer, msg, path)
    for msg in extract_messages(load_json(raw / "chat_time_range_week.json")):
        yield _message_evidence("time_range_message", msg.get("conversationTitle") or msg.get("title") or "一周消息搜索", msg, raw / "chat_time_range_week.json")
    for conv in (load_json(raw / "mentions.json").get("result", {}).get("conversationMessagesList") or []):
        channel = conv.get("title") or "@我"
        for msg in conv.get("messages") or []:
            yield _message_evidence("mention", channel, msg, raw / "mentions.json")
    for event in (load_json(raw / "calendar_events.json").get("result", {}).get("events") or []):
        title = event.get("summary") or "未命名日程"
        attendees = "、".join(a.get("displayName", "") for a in event.get("attendees") or [] if a.get("displayName"))
        text = f"会议：{title}；参会人：{attendees}"
        yield _make_evidence("calendar", title, "会议", text, title, "meeting", raw / "calendar_events.json")
    for todo in (load_json(raw / "todo_open.json").get("result", {}).get("todoCards") or []):
        text = todo.get("subject") or todo.get("title") or "未命名待办"
        yield _make_evidence("todo", "钉钉待办", todo.get("creatorName") or "待识别", text, text, "action", raw / "todo_open.json")
    for path in sorted((raw / "evidence").glob("doc_search__*.json")) if (raw / "evidence").exists() else []:
        keyword = path.stem.replace("doc_search__", "").replace("_", " ")
        for doc in _iter_dicts(load_json(path)):
            name = doc.get("name") or doc.get("title")
            summary = doc.get("summary") or doc.get("snippet") or doc.get("content") or ""
            if name or summary:
                yield _make_evidence("doc", keyword, doc.get("creatorName") or doc.get("ownerName") or "文档", f"{name}：{summary}", f"{keyword} {name} {summary}", "doc", path)
    for path in sorted((raw / "evidence" / "minutes").glob("*.json")) if (raw / "evidence" / "minutes").exists() else []:
        text = compact(json.dumps(load_json(path), ensure_ascii=False), 1000)
        if text and text != "{}":
            yield _make_evidence("minutes", path.stem, "AI听记", text, path.stem, _signal(text), path)


def _message_evidence(source_type: str, source_name: str, msg: dict, raw_ref: Path) -> AuditEvidence:
    text = message_content(msg)
    actor = message_sender(msg) or msg.get("senderNick") or "未知"
    return _make_evidence(source_type, source_name, actor, text, f"{source_name} {text}", _signal(text), raw_ref)


def _make_evidence(source_type: str, source_name: str, actor: str, text: str, project_text: str, signal: str, raw_ref: Path) -> AuditEvidence:
    project = project_name(project_text)
    return AuditEvidence(source_type, compact(source_name, 80), compact(actor, 60), compact(text, 260), project, signal, str(raw_ref))


def _signal(text: str) -> str:
    if any(w in text for w in RISK_WORDS):
        return "risk"
    if any(w in text for w in DECISION_WORDS):
        return "decision"
    if any(w in text for w in QUESTION_WORDS):
        return "question"
    if any(w in text for w in ACTION_WORDS):
        return "action"
    return "context"


def _build_dossier(name: str, items: List[AuditEvidence]) -> ProjectDossier:
    people = _top_unique([i.actor for i in items if i.actor and i.actor not in {"未知", "文档", "AI听记", "会议"}], 10)
    channels = _top_unique([i.source_name for i in items if i.source_type in {"group", "direct", "mention", "time_range_message"}], 8)
    risks = [i for i in items if i.signal == "risk"][:8]
    actions = [i for i in items if i.signal == "action"][:8]
    decisions = [i for i in items if i.signal == "decision"][:8]
    questions = [i for i in items if i.signal == "question"][:8]
    if risks and actions:
        status = "有风险且有人推进"
    elif risks:
        status = "风险暴露但闭环不足"
    elif actions:
        status = "推进中"
    else:
        status = "信息同步/观察中"
    assessment = _assessment(name, len(items), risks, actions, decisions, channels)
    moves = _moves(risks, actions, decisions, people, channels)
    return ProjectDossier(name, status, len(items), people, channels, risks, actions, decisions, questions, items[:12], assessment, moves)


def _assessment(name, count, risks, actions, decisions, channels) -> str:
    parts = [f"{name} 一周内有 {count} 条证据"]
    if channels:
        parts.append(f"主要发生在 {'、'.join(channels[:3])}")
    if risks:
        parts.append(f"风险信号 {len(risks)} 条")
    if actions:
        parts.append(f"动作信号 {len(actions)} 条")
    if decisions:
        parts.append(f"决策信号 {len(decisions)} 条")
    if risks and not actions:
        parts.append("但缺少明确处理动作，需要补责任闭环")
    return "；".join(parts) + "。"


def _moves(risks, actions, decisions, people, channels) -> List[str]:
    moves = []
    if risks:
        moves.append("把风险逐条补 owner、关闭条件、下次检查时间。")
    if actions:
        moves.append("把动作项从聊天里抽到待办账本，避免只停留在群消息。")
    if decisions:
        moves.append("把已形成的结论沉淀到项目文档，减少重复讨论。")
    if people:
        moves.append(f"优先找 {'、'.join(people[:3])} 确认当前状态。")
    if channels:
        moves.append(f"回看 {'、'.join(channels[:2])} 的上下文，补齐遗漏证据。")
    return moves[:5]


def _is_material_project(project: ProjectDossier) -> bool:
    if _looks_like_artifact_label(project.name):
        return False
    if project.evidence_count >= 3:
        return True
    if len(project.risks) >= 2:
        return True
    return False


def _looks_like_artifact_label(name: str) -> bool:
    value = name or ""
    if "__" in value:
        return True
    if value[:5].count("-") == 1 and any(token in value.lower() for token in ("summary", "keywords", "todos")):
        return True
    return False


def _people_load(evidence: List[AuditEvidence]) -> List[Dict[str, Any]]:
    grouped = defaultdict(list)
    for item in evidence:
        if item.actor and item.actor not in {"未知", "文档", "AI听记", "会议"}:
            grouped[item.actor].append(item)
    return [_load_row(name, items) for name, items in sorted(grouped.items(), key=lambda kv: -len(kv[1]))[:30]]


def _channel_load(evidence: List[AuditEvidence]) -> List[Dict[str, Any]]:
    grouped = defaultdict(list)
    for item in evidence:
        if item.source_type in {"group", "direct", "mention", "time_range_message"}:
            grouped[item.source_name].append(item)
    return [_load_row(name, items) for name, items in sorted(grouped.items(), key=lambda kv: -len(kv[1]))[:20]]


def _load_row(name: str, items: List[AuditEvidence]) -> Dict[str, Any]:
    return {
        "name": name,
        "evidence": len(items),
        "risks": sum(1 for i in items if i.signal == "risk"),
        "actions": sum(1 for i in items if i.signal == "action"),
        "projects": _top_unique([i.project for i in items], 8),
    }


def _executive_findings(projects, people, channels, evidence) -> List[str]:
    findings = []
    risk_projects = [p for p in projects if p.risks]
    if risk_projects:
        findings.append(f"一周内风险不是孤立事件：{len(risk_projects)} 个项目出现风险信号，最高风险项目是 {risk_projects[0].name}（{len(risk_projects[0].risks)} 条风险证据）。")
    if projects:
        findings.append(f"证据最密集的项目是 {projects[0].name}，共有 {projects[0].evidence_count} 条跨聊天/会议/文档/待办证据。")
    if people:
        findings.append(f"协作负载最高的人是 {people[0]['name']}，关联 {people[0]['evidence']} 条证据、{len(people[0]['projects'])} 个项目。")
    if channels:
        findings.append(f"信息主要承载在 {channels[0]['name']}，该渠道有 {channels[0]['evidence']} 条证据，说明项目进展仍高度依赖群聊上下文。")
    findings.append(f"本报告共纳入 {len(evidence)} 条证据，所有判断都可追溯到本地 raw artifact。")
    return findings


def _data_gaps(run_dir: Path, evidence: List[AuditEvidence], projects: List[ProjectDossier]) -> List[str]:
    gaps = []
    if not any(e.source_type == "doc" for e in evidence):
        gaps.append("缺少文档证据：需要 doc search / doc read 才能判断项目沉淀是否充分。")
    if not any(e.source_type == "minutes" for e in evidence):
        gaps.append("缺少听记详情：会议结论和行动项可能仍埋在会议转写中。")
    if sum(1 for e in evidence if e.source_type == "direct") == 0:
        gaps.append("单聊证据不足：人员画像可能偏群聊视角。")
    if projects and any(p.risks and not p.actions for p in projects):
        gaps.append("存在有风险但缺少动作证据的项目，需要继续补采或人工确认。")
    return gaps


def _project_card(p: ProjectDossier) -> str:
    risks = "".join(_mini_evidence(e) for e in p.risks[:3]) or "<li>暂无风险</li>"
    actions = "".join(_mini_evidence(e) for e in p.actions[:3]) or "<li>暂无动作</li>"
    decisions = "".join(_mini_evidence(e) for e in p.decisions[:2]) or "<li>暂无决策</li>"
    moves = "".join(f"<li>{escape(x)}</li>" for x in p.recommended_moves) or "<li>继续观察</li>"
    return f'<article><h3>{escape(p.name)}</h3><span>{escape(p.status)}</span><p>{escape(p.assessment)}</p><p><b>相关人：</b>{escape("、".join(p.people) or "未识别")}</p><p><b>渠道：</b>{escape("、".join(p.channels) or "无")}</p><h4>风险</h4><ul>{risks}</ul><h4>动作</h4><ul>{actions}</ul><h4>决策</h4><ul>{decisions}</ul><h4>建议动作</h4><ol>{moves}</ol></article>'


def _mini_evidence(e: AuditEvidence) -> str:
    return f"<li><b>{escape(e.actor)}</b> · {escape(e.source_name)}：{escape(e.text)}</li>"


def _evidence_row(e: AuditEvidence) -> str:
    return f"<tr><td>{escape(e.project)}</td><td>{escape(e.signal)}</td><td>{escape(e.source_type)} / {escape(e.source_name)}</td><td>{escape(e.actor)}</td><td>{escape(e.text)}</td></tr>"


def _top_unique(values: List[str], limit: int) -> List[str]:
    counts = Counter(v for v in values if v)
    return [k for k, _ in counts.most_common(limit)]


def _iter_dicts(payload: Any):
    if isinstance(payload, dict):
        if any(k in payload for k in ("name", "title", "summary", "snippet", "content")):
            yield payload
        for value in payload.values():
            yield from _iter_dicts(value)
    elif isinstance(payload, list):
        for item in payload:
            yield from _iter_dicts(item)


def _css() -> str:
    return ':root{--ink:#111f1b;--muted:#5f7168;--card:#fffaf0;--green:#285f50;--amber:#bd741b;--red:#99351f}*{box-sizing:border-box}body{margin:0;font-family:"Avenir Next","PingFang SC",sans-serif;color:var(--ink);background:radial-gradient(circle at 8% 0,rgba(153,53,31,.16),transparent 28rem),linear-gradient(135deg,#fbf4e3,#ecdfc4)}.wrap{width:min(1280px,calc(100% - 34px));margin:auto}header{padding:58px 0 24px}h1{font-family:"Songti SC",serif;font-size:clamp(48px,7vw,96px);line-height:.9;margin:14px 0;letter-spacing:-.06em}.pill{display:inline-flex;border-radius:999px;background:#ffe4ad;color:#70420e;padding:8px 12px;font-weight:900;font-size:12px}.hero,.panel,article{background:rgba(255,250,240,.86);border:1px solid rgba(20,33,29,.1);border-radius:28px;padding:20px;margin:14px 0;box-shadow:0 20px 60px rgba(58,43,20,.12)}.grid{display:grid;grid-template-columns:repeat(2,1fr);gap:14px}.section-head{display:flex;justify-content:space-between;gap:20px;align-items:end}p,li,td{color:var(--muted);line-height:1.65}article span{display:inline-flex;border-radius:999px;background:rgba(153,53,31,.1);color:var(--red);padding:5px 9px;font-weight:900;font-size:12px}table{width:100%;border-collapse:separate;border-spacing:0 8px}th{text-align:left;color:var(--ink)}td,th{padding:10px;background:rgba(255,255,255,.35)}td:first-child,th:first-child{border-radius:12px 0 0 12px}td:last-child,th:last-child{border-radius:0 12px 12px 0}@media(max-width:900px){.grid{grid-template-columns:1fr}.section-head{display:block}}'
