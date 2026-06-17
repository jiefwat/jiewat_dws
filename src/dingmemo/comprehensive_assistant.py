import json
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from html import escape
from pathlib import Path
from typing import Any, Dict, Iterable, List

from .report_io import write_json_html
from .signals import clean_business_text, compact, concrete_next_step, is_generic_recommendation, is_weak_business_signal, load_json, normalize_person_name, project_name


@dataclass
class ColleagueProfile:
    name: str
    role_summary: str
    collaboration_mode: str
    projects: List[str] = field(default_factory=list)
    channels: List[str] = field(default_factory=list)
    risks: int = 0
    actions: int = 0
    evidence_count: int = 0
    engagement_suggestions: List[str] = field(default_factory=list)
    evidence: List[str] = field(default_factory=list)


@dataclass
class ProjectOperatingRoom:
    name: str
    state: str
    progress_summary: str
    owners: List[str] = field(default_factory=list)
    channels: List[str] = field(default_factory=list)
    blockers: List[str] = field(default_factory=list)
    decisions: List[str] = field(default_factory=list)
    next_actions: List[str] = field(default_factory=list)
    review_questions: List[str] = field(default_factory=list)
    evidence_count: int = 0


@dataclass
class WorkLogSignal:
    source: str
    author: str
    title: str
    summary: str
    project: str
    signal: str
    raw_ref: str


@dataclass
class FollowUpPlan:
    priority: str
    project: str
    owner: str
    task: str
    suggested_next_step: str
    source: str
    evidence: str


@dataclass
class RetrospectiveIssue:
    project: str
    issue: str
    severity: str
    likely_cause: str
    evidence: List[str] = field(default_factory=list)
    prevention: List[str] = field(default_factory=list)
    review_questions: List[str] = field(default_factory=list)


@dataclass
class ComprehensiveAssistantReport:
    run_dir: str
    assistant_positioning: List[str]
    colleague_profiles: List[ColleagueProfile]
    project_rooms: List[ProjectOperatingRoom]
    work_logs: List[WorkLogSignal]
    follow_ups: List[FollowUpPlan]
    retrospectives: List[RetrospectiveIssue]
    operating_cadence: List[str]
    coverage_gaps: List[str]


def build_comprehensive_assistant(run_dir: Path) -> ComprehensiveAssistantReport:
    run_dir = Path(run_dir)
    reports = run_dir / "reports"
    audit = load_json(reports / "professional_audit.json")
    people = load_json(reports / "person_graph.json")
    identity = load_json(reports / "identity_layer.json")
    ledger = load_json(reports / "action_ledger.json")
    meetings = load_json(reports / "meeting_brief.json")
    projects = load_json(reports / "project_entities.json")

    colleague_profiles = _build_colleagues(audit, people, identity)
    project_rooms = _build_project_rooms(audit, projects, ledger, meetings)
    work_logs = _build_work_logs(run_dir)
    follow_ups = _build_follow_ups(ledger, audit)
    retrospectives = _build_retrospectives(audit, ledger)
    gaps = _coverage_gaps(run_dir, audit, work_logs, colleague_profiles, project_rooms)
    cadence = _operating_cadence(project_rooms, follow_ups, retrospectives, work_logs)
    positioning = [
        "同事信息：从群聊、单聊、身份层、项目证据中形成工作协作画像，只描述职责、项目、风险/动作信号，不做隐私评价。",
        "项目信息：每个项目进入 operating room，持续跟踪进展、阻塞、决策、负责人、下一步动作和复盘问题。",
        "日志与事项：把钉钉日志、待办、会议行动项、群聊动作信号合并为 follow-up 队列。",
        "问题复盘：对高风险、无动作闭环、多人/多群反复出现的问题生成根因假设、预防动作和复盘问题。",
    ]
    return ComprehensiveAssistantReport(str(run_dir), positioning, colleague_profiles, project_rooms, work_logs, follow_ups, retrospectives, cadence, gaps)


def write_comprehensive_assistant_outputs(report: ComprehensiveAssistantReport, out_dir: Path):
    return write_json_html(out_dir, "comprehensive_assistant", report, render_comprehensive_assistant_html(report))


def render_comprehensive_assistant_html(report: ComprehensiveAssistantReport) -> str:
    metrics = {
        "同事画像": len(report.colleague_profiles),
        "项目进展卡": len(report.project_rooms),
        "日志信号": len(report.work_logs),
        "跟进事项": len(report.follow_ups),
        "问题复盘": len(report.retrospectives),
        "覆盖缺口": len(report.coverage_gaps),
    }
    metric_cards = "".join(f"<div class='metric'><b>{v}</b><span>{escape(k)}</span></div>" for k, v in metrics.items())
    colleagues = "".join(_colleague_card(x) for x in report.colleague_profiles[:18]) or _empty("暂无同事画像")
    projects = "".join(_project_room_card(x) for x in report.project_rooms[:12]) or _empty("暂无项目进展卡")
    logs = "".join(_log_row(x) for x in report.work_logs[:30] if not is_weak_business_signal(x.summary or x.title)) or _row_empty(6)
    follow = "".join(_follow_row(x) for x in report.follow_ups[:35] if not is_weak_business_signal(x.task)) or _row_empty(7)
    retros = "".join(_retro_card(x) for x in report.retrospectives[:12] if not is_weak_business_signal(x.issue)) or _empty("暂无复盘问题")
    gaps = _list(report.coverage_gaps)
    return f'''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>DingMemo 综合分析</title><style>{_css()}</style></head><body><main class="wrap"><header><span class="pill">Comprehensive Analysis · Evidence First</span><h1>综合分析</h1><p>按项目、人员、事项和复盘组织本次钉钉留痕。</p></header><section class="metrics">{metric_cards}</section><section><h2>项目进展卡</h2><div class="grid">{projects}</div></section><section class="panel"><h2>事项进展跟进</h2><table><thead><tr><th>优先级</th><th>项目</th><th>负责人</th><th>事项</th><th>下一步</th><th>来源</th><th>证据</th></tr></thead><tbody>{follow}</tbody></table></section><section><h2>问题复盘</h2><div class="grid">{retros}</div></section><section><h2>同事协作画像</h2><div class="grid">{colleagues}</div></section><section class="panel"><h2>日志与同步信号</h2><table><thead><tr><th>来源</th><th>作者</th><th>标题</th><th>项目</th><th>信号</th><th>摘要</th></tr></thead><tbody>{logs}</tbody></table></section><section class="panel"><h2>覆盖缺口</h2><ul>{gaps}</ul></section></main></body></html>'''


def _build_colleagues(audit: Dict[str, Any], person_graph: Dict[str, Any], identity: Dict[str, Any]) -> List[ColleagueProfile]:
    by_name: Dict[str, Dict[str, Any]] = defaultdict(lambda: {"projects": Counter(), "channels": Counter(), "roles": Counter(), "risks": 0, "actions": 0, "evidence": 0, "snippets": []})
    for row in audit.get("people_load", []) or []:
        name = normalize_person_name(row.get("name"))
        if not name:
            continue
        d = by_name[name]
        d["risks"] += int(row.get("risks") or 0)
        d["actions"] += int(row.get("actions") or 0)
        d["evidence"] += int(row.get("evidence") or 0)
        for p in row.get("projects", []) or []:
            d["projects"][p] += 1
    for p in person_graph.get("people", []) or []:
        name = normalize_person_name(p.get("name"))
        if not name:
            continue
        d = by_name[name]
        d["evidence"] = max(d["evidence"], int(p.get("score") or 0))
        for role in p.get("roles", []) or []:
            d["roles"][role] += 1
        for project in p.get("projects", []) or []:
            d["projects"][project] += 1
        for channel in p.get("channels", []) or []:
            d["channels"][channel] += 1
        for ev in p.get("evidence", []) or []:
            if len(d["snippets"]) < 4:
                d["snippets"].append(str(ev))
    for item in identity.get("identities", []) or []:
        name = normalize_person_name(item.get("display_name"))
        if not name:
            continue
        d = by_name[name]
        for role in item.get("roles", []) or []:
            d["roles"][role] += 1
        for src in item.get("sources", []) or []:
            d["channels"][src] += 1
    profiles = []
    for name, d in by_name.items():
        projects = [x for x, _ in d["projects"].most_common(6)]
        channels = [x for x, _ in d["channels"].most_common(5)]
        roles = [x for x, _ in d["roles"].most_common(4)]
        risks = int(d["risks"])
        actions = int(d["actions"])
        role_summary = "、".join(roles) or _infer_role(risks, actions, projects)
        mode = _collaboration_mode(risks, actions, channels)
        profiles.append(ColleagueProfile(
            name=name,
            role_summary=role_summary,
            collaboration_mode=mode,
            projects=projects,
            channels=channels,
            risks=risks,
            actions=actions,
            evidence_count=int(d["evidence"]),
            engagement_suggestions=_engagement_suggestions(name, risks, actions, projects),
            evidence=[compact(x, 120) for x in d["snippets"][:4]],
        ))
    return sorted(profiles, key=lambda x: (-x.evidence_count, -x.risks, -x.actions, x.name))[:60]


def _build_project_rooms(audit: Dict[str, Any], projects: Dict[str, Any], ledger: Dict[str, Any], meetings: Dict[str, Any]) -> List[ProjectOperatingRoom]:
    ledger_by_project: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for item in ledger.get("items", []) or []:
        ledger_by_project[item.get("project") or "日常协作"].append(item)
    meeting_by_project: Dict[str, List[str]] = defaultdict(list)
    for m in meetings.get("meetings", []) or []:
        name = project_name(f"{m.get('title', '')} {m.get('summary', '')}")
        if m.get("title"):
            meeting_by_project[name].append(m.get("title"))
    source = audit.get("projects") or projects.get("projects") or []
    rooms = []
    for p in source:
        name = p.get("name", "日常协作")
        risks = [_evidence_text(x) for x in p.get("risks", [])[:6]]
        actions = [_evidence_text(x) for x in p.get("actions", [])[:6]]
        decisions = [_evidence_text(x) for x in p.get("decisions", [])[:5]]
        ledger_items = ledger_by_project.get(name, [])[:8]
        if not actions:
            actions = [compact(x.get("text", ""), 100) for x in ledger_items if x.get("kind") in {"action", "动作", "待办"}][:5]
        blockers = risks or [compact(x.get("text", ""), 100) for x in ledger_items if x.get("kind") in {"risk", "风险"}][:5]
        state = p.get("status") or _project_state(blockers, actions, decisions)
        progress = p.get("assessment") or f"{name} 有 {p.get('evidence_count', 0)} 条证据，当前状态：{state}。"
        rooms.append(ProjectOperatingRoom(
            name=name,
            state=state,
            progress_summary=progress,
            owners=(p.get("people") or [])[:8],
            channels=(p.get("channels") or p.get("sources") or [])[:6],
            blockers=blockers[:6],
            decisions=decisions[:5],
            next_actions=(p.get("recommended_moves") or actions or _default_project_actions(name, blockers))[:6],
            review_questions=_review_questions(name, blockers, actions, decisions, meeting_by_project.get(name, [])),
            evidence_count=int(p.get("evidence_count") or 0),
        ))
    return sorted(rooms, key=lambda x: (-len(x.blockers), -x.evidence_count, x.name))[:30]


def _build_work_logs(run_dir: Path) -> List[WorkLogSignal]:
    raw = Path(run_dir) / "raw"
    logs: List[WorkLogSignal] = []
    for name in ("report_sent.json", "report_received.json"):
        path = raw / name
        payload = load_json(path)
        for item in _flatten_dicts(payload):
            text = _join_fields(item, ("title", "subject", "content", "summary", "remark", "text", "templateName"))
            if not text:
                continue
            author = normalize_person_name(item.get("creatorName") or item.get("authorName") or item.get("userName") or item.get("senderName")) or "日志"
            title = compact(item.get("title") or item.get("subject") or item.get("templateName") or "钉钉日志", 80)
            logs.append(WorkLogSignal(
                source="我发出的日志" if name == "report_sent.json" else "我收到的日志",
                author=author,
                title=title,
                summary=compact(text, 180),
                project=project_name(text),
                signal=_signal(text),
                raw_ref=str(path),
            ))
    reports = Path(run_dir) / "reports"
    meetings = load_json(reports / "meeting_brief.json")
    for meeting in meetings.get("meetings", []) or []:
        text = _join_fields(meeting, ("title", "summary"))
        if text:
            logs.append(WorkLogSignal("会议同步", "会议", compact(meeting.get("title") or "未命名会议", 80), compact(text, 180), project_name(text), _signal(text), str(reports / "meeting_brief.json")))
    audit = load_json(reports / "professional_audit.json")
    for item in audit.get("evidence_table", [])[:80] or []:
        if item.get("source_type") in {"doc", "minutes", "todo"}:
            text = item.get("text", "")
            logs.append(WorkLogSignal(_source_label(item.get("source_type")), item.get("actor") or "证据", compact(item.get("source_name") or item.get("project") or "同步", 80), compact(text, 180), item.get("project") or project_name(text), item.get("signal") or _signal(text), item.get("raw_ref") or str(reports / "professional_audit.json")))
    ledger = load_json(reports / "action_ledger.json")
    for item in ledger.get("items", [])[:80] or []:
        text = item.get("text", "")
        if text:
            logs.append(WorkLogSignal("事项同步", item.get("owner") or "待识别", compact(item.get("kind") or "事项", 80), compact(text, 180), item.get("project") or project_name(text), item.get("kind") or _signal(text), str(reports / "action_ledger.json")))
    return _dedupe_logs(logs)[:100]


def _source_label(source_type: str) -> str:
    return {"doc": "文档同步", "minutes": "听记同步", "todo": "待办同步"}.get(source_type or "", "同步信号")


def _build_follow_ups(ledger: Dict[str, Any], audit: Dict[str, Any]) -> List[FollowUpPlan]:
    plans: List[FollowUpPlan] = []
    for item in ledger.get("items", []) or []:
        text = compact(item.get("text", ""), 140)
        project = item.get("project") or project_name(text)
        owner = item.get("owner") or "待识别"
        priority = item.get("priority") or ("高" if item.get("kind") in {"risk", "风险"} else "中")
        plans.append(FollowUpPlan(priority, project, owner, text, _next_step(priority, project, owner, text), item.get("source", "ledger"), compact(item.get("evidence", text), 120)))
    for p in audit.get("projects", []) or []:
        if p.get("risks") and not p.get("actions"):
            name = p.get("name", "日常协作")
            owner = "、".join((p.get("people") or ["待识别"] )[:3])
            issue = _evidence_text(p.get("risks", [{}])[0])
            plans.append(FollowUpPlan("高", name, owner, issue, f"约定 {name} 的 owner、关闭标准和下一次复盘时间。", "professional_audit", issue))
    return sorted(_dedupe_followups(plans), key=lambda x: (0 if x.priority == "高" else 1, x.project, x.owner))[:120]


def _build_retrospectives(audit: Dict[str, Any], ledger: Dict[str, Any]) -> List[RetrospectiveIssue]:
    issues: List[RetrospectiveIssue] = []
    for p in audit.get("projects", []) or []:
        name = p.get("name", "日常协作")
        risks = [_evidence_text(x) for x in p.get("risks", [])[:6]]
        actions = [_evidence_text(x) for x in p.get("actions", [])[:4]]
        if not risks:
            continue
        issue = risks[0]
        severity = "高" if len(risks) >= 3 and not actions else "中"
        issues.append(RetrospectiveIssue(
            project=name,
            issue=issue,
            severity=severity,
            likely_cause=_likely_cause(risks, actions, p.get("channels", [])),
            evidence=risks[:5],
            prevention=_prevention(name, risks, actions),
            review_questions=_review_questions(name, risks, actions, [_evidence_text(x) for x in p.get("decisions", [])], []),
        ))
    if not issues:
        risk_items = [x for x in ledger.get("items", []) or [] if x.get("kind") in {"risk", "风险"}]
        for item in risk_items[:10]:
            text = compact(item.get("text", ""), 140)
            name = item.get("project") or project_name(text)
            issues.append(RetrospectiveIssue(name, text, item.get("priority") or "中", "风险来自任务账本，但缺少项目级数据依据，需要回到群聊/会议/日志补证据。", [text], _prevention(name, [text], []), _review_questions(name, [text], [], [], [])))
    return issues[:30]


def _coverage_gaps(run_dir: Path, audit: Dict[str, Any], logs: List[WorkLogSignal], colleagues: List[ColleagueProfile], projects: List[ProjectOperatingRoom]) -> List[str]:
    raw = Path(run_dir) / "raw"
    gaps = list(audit.get("data_gaps", []) or [])
    if not logs:
        gaps.append("日志数据不足：需要稳定采集 report_sent/report_received，用日报/周报校验聊天推断。")
    if not (raw / "report_received.json").exists():
        gaps.append("缺少我收到的日志原始文件 report_received.json，团队日报/周报视角不完整。")
    if not colleagues:
        gaps.append("同事画像不足：需要补通讯录、群成员、单聊和参与项目证据。")
    if not projects:
        gaps.append("项目进展卡不足：需要更多群聊、文档、会议听记和待办证据。")
    if len([p for p in projects if p.owners]) < max(1, len(projects) // 3):
        gaps.append("多数项目缺少明确 owner，需要从群成员、待办创建人、会议主持人中补责任归属。")
    return _unique(gaps)


def _operating_cadence(projects: List[ProjectOperatingRoom], followups: List[FollowUpPlan], retros: List[RetrospectiveIssue], logs: List[WorkLogSignal]) -> List[str]:
    high = sum(1 for x in followups if x.priority == "高")
    return [
        f"每日早上：读取未闭环高优事项 {high} 条，生成今日关注人、关注项目和建议沟通话术。",
        f"每日下班前：基于 {len(logs)} 条日志/同步信号和事项账本生成日报草稿，并标出缺证据内容。",
        f"项目会前：打开 {len(projects)} 个项目进展卡，按进展、阻塞、决策、下一步逐项过会。",
        f"每周复盘：聚合 {len(retros)} 个问题复盘，沉淀根因、预防动作和下周检查点。",
    ]


def _flatten_dicts(payload: Any) -> Iterable[Dict[str, Any]]:
    if isinstance(payload, dict):
        if any(k in payload for k in ("title", "subject", "content", "summary", "templateName", "creatorName", "authorName")):
            yield payload
        for v in payload.values():
            yield from _flatten_dicts(v)
    elif isinstance(payload, list):
        for item in payload:
            yield from _flatten_dicts(item)


def _join_fields(item: Dict[str, Any], keys: Iterable[str]) -> str:
    values = []
    for k in keys:
        v = item.get(k)
        if isinstance(v, (str, int, float)) and str(v).strip():
            values.append(str(v))
        elif isinstance(v, list):
            values.extend(str(x) for x in v if isinstance(x, (str, int, float)))
    return compact("；".join(values), 1000)


def _signal(text: str) -> str:
    if any(w in text for w in ("风险", "问题", "阻塞", "异常", "失败", "告警")):
        return "风险/问题"
    if any(w in text for w in ("完成", "已", "上线", "交付")):
        return "进展"
    if any(w in text for w in ("需要", "跟进", "处理", "确认", "排查")):
        return "事项"
    return "同步"


def _dedupe_logs(logs: List[WorkLogSignal]) -> List[WorkLogSignal]:
    seen = set()
    out = []
    for log in logs:
        key = (log.source, log.author, log.title, log.summary[:80])
        if key not in seen:
            seen.add(key)
            out.append(log)
    return out


def _dedupe_followups(plans: List[FollowUpPlan]) -> List[FollowUpPlan]:
    seen = set()
    out = []
    for plan in plans:
        key = (plan.project, plan.owner, plan.task[:80])
        if key not in seen and plan.task:
            seen.add(key)
            out.append(plan)
    return out


def _evidence_text(item: Any) -> str:
    if isinstance(item, dict):
        return clean_business_text(item.get("text") or item.get("summary") or item.get("title") or json.dumps(item, ensure_ascii=False), 140)
    return clean_business_text(item, 140)


def _infer_role(risks: int, actions: int, projects: List[str]) -> str:
    if risks and actions:
        return "风险处理/推进协作"
    if risks:
        return "风险信号源"
    if actions:
        return "动作推进者"
    if projects:
        return "项目参与者"
    return "协作对象"


def _collaboration_mode(risks: int, actions: int, channels: List[str]) -> str:
    if risks >= 3 and actions == 0:
        return "风险暴露多，需明确闭环责任"
    if actions >= 3:
        return "推进动作多，适合作为 follow-up 对接人"
    if channels:
        return "主要通过群聊协作，需要保留上下文证据"
    return "协作证据较少，需补充上下文"


def _engagement_suggestions(name: str, risks: int, actions: int, projects: List[str]) -> List[str]:
    target = "、".join(projects[:2]) or "相关事项"
    items = []
    if risks:
        items.append(f"找 {name} 对齐 {target} 的风险现状、影响范围和关闭标准。")
    if actions:
        items.append(f"请 {name} 明确 {target} 下一步动作、时间点和需要谁配合。")
    if not items:
        items.append(f"补充 {name} 与 {target} 的群聊/会议/文档证据后再形成稳定画像。")
    return items


def _project_state(blockers: List[str], actions: List[str], decisions: List[str]) -> str:
    if blockers and actions:
        return "有风险但正在推进"
    if blockers:
        return "风险暴露但闭环不足"
    if decisions and actions:
        return "已有决策并推进"
    if actions:
        return "推进中"
    return "观察中"


def _default_project_actions(name: str, blockers: List[str]) -> List[str]:
    if blockers:
        return [concrete_next_step(name)]
    return [f"为 {name} 补充进展证据、负责人和下一步动作。"]


def _review_questions(name: str, blockers: List[str], actions: List[str], decisions: List[str], meetings: List[str]) -> List[str]:
    questions = [f"{name} 的当前 owner 是谁，关闭标准是什么？"]
    if blockers:
        questions.append("风险是否已量化影响范围、影响对象和截止时间？")
    if not actions:
        questions.append("是否存在风险有讨论但没有明确动作的情况？")
    if decisions:
        questions.append("已有决策是否同步到文档/待办，避免只停留在聊天里？")
    if meetings:
        questions.append("会议结论是否已经转成待办并分配负责人？")
    return questions[:5]


def _likely_cause(risks: List[str], actions: List[str], channels: List[str]) -> str:
    if risks and not actions:
        return "风险有暴露，但缺少 owner、动作和复盘时间，导致闭环不足。"
    if len(channels) > 3:
        return "信息分散在多个渠道，容易造成责任边界和上下文丢失。"
    return "风险与动作同时存在，需要检查动作是否真正关闭问题而非只完成同步。"


def _prevention(name: str, risks: List[str], actions: List[str]) -> List[str]:
    items = [f"为 {name} 建立风险账本：问题、owner、影响、下一步、复盘时间。"]
    if risks and not actions:
        items.append("任何风险信号必须在 24 小时内补一条明确动作或升级路径。")
    items.append("把关键结论沉淀到文档/待办，减少只在群聊里滚动。")
    return items


def _next_step(priority: str, project: str, owner: str, text: str) -> str:
    if priority == "高":
        return f"今天确认 {owner} 是否负责 {project}，并要求给出关闭时间和阻塞点。"
    return f"本周内追踪 {project} 事项状态，必要时补充到待办或周报。"


def _unique(items: List[str]) -> List[str]:
    out = []
    for item in items:
        item = clean_business_text(item, 180)
        if is_weak_business_signal(item):
            continue
        if is_generic_recommendation(item):
            continue
        if item and item not in out:
            out.append(item)
    return out


def _colleague_card(x: ColleagueProfile) -> str:
    projects = "、".join(clean_business_text(p, 50) for p in x.projects[:5] if not is_weak_business_signal(p)) or "暂无"
    return f'''<article class="card"><h3>{escape(x.name)}</h3><p class="tag">{escape(clean_business_text(x.role_summary, 80))} · {escape(clean_business_text(x.collaboration_mode, 80))}</p><div class="meta"><span>证据 {x.evidence_count}</span><span>风险 {x.risks}</span><span>动作 {x.actions}</span></div><h4>项目</h4><p>{escape(projects)}</p><h4>建议</h4><ul>{_list(x.engagement_suggestions)}</ul></article>'''


def _project_room_card(x: ProjectOperatingRoom) -> str:
    blockers = [b for b in x.blockers[:4] if not is_weak_business_signal(b)]
    actions = [concrete_next_step(x.name, a) if is_generic_recommendation(a) else a for a in x.next_actions[:4]]
    return f'''<article class="card project"><h3>{escape(x.name)}</h3><p class="tag">{escape(x.state)} · 证据 {x.evidence_count}</p><p>{escape(clean_business_text(x.progress_summary, 180))}</p><h4>Owner/相关人</h4><p>{escape('、'.join(x.owners[:6]) or '待识别')}</p><h4>阻塞</h4><ul>{_list(blockers or ['暂无明确阻塞'])}</ul><h4>下一步</h4><ul>{_list(actions)}</ul><h4>复盘问题</h4><ul>{_list(x.review_questions[:4])}</ul></article>'''


def _log_row(x: WorkLogSignal) -> str:
    return f"<tr><td>{escape(x.source)}</td><td>{escape(x.author)}</td><td>{escape(clean_business_text(x.title, 80))}</td><td>{escape(x.project)}</td><td>{escape(x.signal)}</td><td>{escape(clean_business_text(x.summary, 140))}</td></tr>"


def _follow_row(x: FollowUpPlan) -> str:
    cls = " class='high'" if x.priority == "高" else ""
    action = concrete_next_step(x.project, x.suggested_next_step) if is_generic_recommendation(x.suggested_next_step) else clean_business_text(x.suggested_next_step, 140)
    return f"<tr{cls}><td>{escape(x.priority)}</td><td>{escape(x.project)}</td><td>{escape(x.owner)}</td><td>{escape(clean_business_text(x.task, 140))}</td><td>{escape(action)}</td><td>{escape(x.source)}</td><td>{escape(clean_business_text(x.evidence, 120))}</td></tr>"


def _retro_card(x: RetrospectiveIssue) -> str:
    return f'''<article class="card retro"><h3>{escape(x.project)}</h3><p class="tag">{escape(x.severity)} · {escape(clean_business_text(x.issue, 140))}</p><h4>可能根因</h4><p>{escape(clean_business_text(x.likely_cause, 140))}</p><h4>证据</h4><ul>{_list(x.evidence[:4])}</ul><h4>预防动作</h4><ul>{_list(x.prevention[:4])}</ul><h4>复盘问题</h4><ul>{_list(x.review_questions[:4])}</ul></article>'''


def _list(items: List[str]) -> str:
    cleaned = []
    for x in items:
        text = clean_business_text(x, 160)
        if is_weak_business_signal(text) or is_generic_recommendation(text):
            continue
        cleaned.append(text)
    return "".join(f"<li>{escape(x)}</li>" for x in cleaned) or "<li>暂无</li>"


def _empty(text: str) -> str:
    return f"<p class='empty'>{escape(text)}</p>"


def _row_empty(cols: int) -> str:
    return f"<tr><td colspan='{cols}' class='empty'>暂无数据</td></tr>"


def _css() -> str:
    return """
:root{--ink:#12231d;--muted:#63746c;--paper:#f6ecd8;--card:#fffaf0;--green:#255d4e;--amber:#b76f16;--red:#96351f;--line:#decaa8;--shadow:0 22px 70px rgba(58,43,20,.14)}*{box-sizing:border-box}body{margin:0;font-family:'Avenir Next','PingFang SC',sans-serif;color:var(--ink);background:linear-gradient(135deg,#fbf3e2,#e7d4b2 55%,#d9e4d5)}body:before{content:"";position:fixed;inset:0;background:radial-gradient(circle at 8% 8%,rgba(183,111,22,.22),transparent 28rem),radial-gradient(circle at 90% 18%,rgba(37,93,78,.22),transparent 30rem),repeating-linear-gradient(90deg,rgba(18,35,29,.03) 0 1px,transparent 1px 88px);pointer-events:none}.wrap{position:relative;width:min(1320px,calc(100% - 34px));margin:auto;padding:58px 0 70px}.pill{display:inline-flex;border-radius:999px;border:1px solid rgba(183,111,22,.35);background:rgba(255,226,166,.5);padding:8px 12px;font-size:12px;font-weight:900;color:#70420d}h1,h2,h3,h4{margin:0}h1{font-family:'Songti SC',serif;font-size:clamp(48px,8vw,96px);line-height:.9;letter-spacing:-.07em;margin:14px 0 18px}header p{color:var(--muted);font-size:20px;line-height:1.75;max-width:860px}section{margin:26px 0}.metrics{display:grid;grid-template-columns:repeat(6,1fr);gap:12px}.metric,.panel,.card{background:rgba(255,250,240,.88);border:1px solid rgba(18,35,29,.1);border-radius:28px;box-shadow:var(--shadow);padding:20px}.metric b{display:block;font-family:'Songti SC',serif;font-size:44px;color:var(--green);line-height:.95}.metric span{color:var(--muted);font-weight:900;font-size:13px}.two{display:grid;grid-template-columns:1fr 1fr;gap:16px}.grid{display:grid;grid-template-columns:repeat(2,1fr);gap:16px}h2{font-family:'Songti SC',serif;font-size:clamp(30px,4vw,52px);letter-spacing:-.05em;margin-bottom:16px}h3{font-size:22px}h4{font-size:12px;color:var(--amber);letter-spacing:.1em;text-transform:uppercase;margin-top:14px}.tag{color:var(--green);font-weight:900}.meta{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0}.meta span{display:inline-flex;border-radius:999px;background:rgba(37,93,78,.08);color:var(--green);padding:6px 9px;font-size:12px;font-weight:900}p,li,td{color:var(--muted);line-height:1.65}ul,ol{padding-left:20px}table{width:100%;border-collapse:collapse;background:rgba(255,250,240,.72);border-radius:22px;overflow:hidden}th,td{text-align:left;padding:12px;border-bottom:1px solid rgba(18,35,29,.08);vertical-align:top}th{background:rgba(37,93,78,.08);color:var(--green);font-size:12px;letter-spacing:.08em;text-transform:uppercase}.high td{color:var(--red);font-weight:800}.empty{font-style:italic;color:var(--muted)}@media(max-width:980px){.metrics{grid-template-columns:repeat(2,1fr)}.two,.grid{grid-template-columns:1fr}}@media(max-width:560px){.metrics{grid-template-columns:1fr}th,td{font-size:12px;padding:9px}}
"""
