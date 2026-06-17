import csv
import json
from dataclasses import dataclass, field
from html import escape
from io import StringIO
from pathlib import Path
from typing import Any, Dict, List

from .report_io import to_dict
from .signals import clean_business_text, compact, concrete_next_step, is_generic_recommendation, is_weak_business_signal, load_json


@dataclass
class WorkpackItem:
    priority: str
    project: str
    owner: str
    title: str
    next_action: str
    due_hint: str
    evidence: str
    source: str


@dataclass
class MessageDraft:
    recipient: str
    project: str
    purpose: str
    message: str
    evidence: str


@dataclass
class ProjectStatusSheet:
    project: str
    status: str
    progress: str
    blocker: str
    owner: str
    next_action: str
    meeting_question: str


@dataclass
class DailyReportDraft:
    title: str
    completed: List[str] = field(default_factory=list)
    risks: List[str] = field(default_factory=list)
    next_day: List[str] = field(default_factory=list)
    evidence_note: str = ""


@dataclass
class RetroChecklist:
    project: str
    issue: str
    root_cause_hypothesis: str
    prevention: List[str] = field(default_factory=list)
    questions: List[str] = field(default_factory=list)


@dataclass
class ActionableWorkpack:
    run_dir: str
    operating_summary: str
    top_actions: List[WorkpackItem]
    todo_drafts: List[WorkpackItem]
    message_drafts: List[MessageDraft]
    project_status: List[ProjectStatusSheet]
    daily_report: DailyReportDraft
    retro_checklist: List[RetroChecklist]
    preview_writebacks: List[Dict[str, Any]]
    generated_files: List[str] = field(default_factory=list)


def build_actionable_workpack(run_dir: Path) -> ActionableWorkpack:
    run_dir = Path(run_dir)
    reports = run_dir / "reports"
    narrative = load_json(reports / "narrative_summary.json")
    employee = load_json(reports / "employee_workbench.json")
    boss = load_json(reports / "boss_workbench.json")
    comprehensive = load_json(reports / "comprehensive_assistant.json")

    top_actions = _top_actions(employee, boss, narrative)
    todo_drafts = top_actions[:30]
    messages = _message_drafts(employee, comprehensive, top_actions)
    statuses = _project_status(narrative, boss, employee)
    daily = _daily_report(narrative, employee, comprehensive, top_actions)
    retros = _retro_checklist(comprehensive, narrative)
    writebacks = _preview_writebacks(todo_drafts, messages, daily)
    summary = _summary(narrative, top_actions, statuses, messages)
    return ActionableWorkpack(str(run_dir), summary, top_actions, todo_drafts, messages, statuses, daily, retros, writebacks, [])


def write_actionable_workpack_outputs(pack: ActionableWorkpack, out_dir: Path) -> List[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    paths: List[Path] = []
    json_path = out_dir / "actionable_workpack.json"
    html_path = out_dir / "actionable_workpack.html"
    md_today = out_dir / "workpack_today_brief.md"
    md_messages = out_dir / "workpack_followup_messages.md"
    md_projects = out_dir / "workpack_project_status.md"
    md_boss = out_dir / "workpack_boss_update.md"
    md_retro = out_dir / "workpack_retro_checklist.md"
    csv_todos = out_dir / "workpack_todo_drafts.csv"

    generated = [md_today, md_messages, md_projects, md_boss, md_retro, csv_todos, html_path, json_path]
    pack.generated_files = [str(p) for p in generated]
    json_path.write_text(json.dumps(to_dict(pack), ensure_ascii=False, indent=2), encoding="utf-8")
    html_path.write_text(render_actionable_workpack_html(pack), encoding="utf-8")
    md_today.write_text(render_today_brief_md(pack), encoding="utf-8")
    md_messages.write_text(render_messages_md(pack), encoding="utf-8")
    md_projects.write_text(render_project_status_md(pack), encoding="utf-8")
    md_boss.write_text(render_boss_update_md(pack), encoding="utf-8")
    md_retro.write_text(render_retro_md(pack), encoding="utf-8")
    csv_todos.write_text(render_todo_csv(pack), encoding="utf-8")
    paths.extend(generated)
    return paths


def render_actionable_workpack_html(pack: ActionableWorkpack) -> str:
    actions = "".join(_action_card(x) for x in pack.top_actions[:12]) or _empty("暂无动作")
    todos = "".join(_todo_row(x) for x in pack.todo_drafts[:25]) or _row_empty(7)
    messages = "".join(_message_block(x) for x in pack.message_drafts[:12]) or _empty("暂无跟进消息")
    projects = "".join(_project_block(x) for x in pack.project_status[:8]) or _empty("暂无项目状态")
    daily = escape(_daily_text(pack.daily_report))
    retros = "".join(_retro_block(x) for x in pack.retro_checklist[:8]) or _empty("暂无复盘")
    files = "".join(f"<li><code>{escape(path)}</code></li>" for path in pack.generated_files)
    writebacks = "".join(f"<li><b>{escape(x.get('kind', ''))}</b> · {escape(x.get('target', ''))} · preview_only</li>" for x in pack.preview_writebacks[:20])
    return f'''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>DingMemo 可执行工作包</title><style>{_css()}</style></head><body><main class="wrap"><header><span class="pill">Actionable Workpack · Not a dashboard</span><h1>今天可以直接用的工作包</h1><p>{escape(pack.operating_summary)}</p></header><section class="panel"><h2>生成文件</h2><ul>{files}</ul></section><section><h2>今天先做这几件事</h2><div class="grid">{actions}</div></section><section class="panel"><h2>待办草稿 CSV</h2><p class="muted">可复制到表格或人工确认后写回钉钉；当前不自动创建。</p><table><thead><tr><th>优先级</th><th>项目</th><th>Owner</th><th>标题</th><th>下一步</th><th>时间</th><th>证据</th></tr></thead><tbody>{todos}</tbody></table></section><section><h2>跟进消息草稿</h2><div class="grid">{messages}</div></section><section><h2>项目状态单</h2><div class="grid">{projects}</div></section><section class="panel"><h2>日报/周报草稿</h2><pre>{daily}</pre></section><section><h2>问题复盘清单</h2><div class="grid">{retros}</div></section><section class="panel"><h2>写回预览</h2><p class="muted">这些是可写回动作草稿，不会自动执行。需要用户确认后才调用 dws。</p><ul>{writebacks}</ul></section></main></body></html>'''


def render_today_brief_md(pack: ActionableWorkpack) -> str:
    lines = ["# 今日工作简报", "", pack.operating_summary, "", "## 先做这几件事"]
    for i, item in enumerate(pack.top_actions[:10], 1):
        lines.extend(["", f"### {i}. [{item.priority}] {item.project} - {item.title}", f"- Owner: {item.owner}", f"- 下一步: {item.next_action}", f"- 时间建议: {item.due_hint}", f"- 证据: {item.evidence}"])
    lines.extend(["", "## 今日注意", "- 先处理高优事项，再处理同步类消息。", "- 写回钉钉前先人工确认内容、对象和影响范围。"])
    return "\n".join(lines) + "\n"


def render_messages_md(pack: ActionableWorkpack) -> str:
    lines = ["# 可复制追人/确认话术", ""]
    for i, msg in enumerate(pack.message_drafts[:20], 1):
        lines.extend([f"## {i}. 发给：{msg.recipient}", f"- 项目: {msg.project}", f"- 目的: {msg.purpose}", "", "```text", msg.message, "```", f"- 证据: {msg.evidence}", ""])
    return "\n".join(lines)


def render_project_status_md(pack: ActionableWorkpack) -> str:
    lines = ["# 项目状态单", ""]
    for p in pack.project_status:
        lines.extend([f"## {p.project}", f"- 状态: {p.status}", f"- 进度: {p.progress}", f"- 阻塞: {p.blocker}", f"- Owner: {p.owner}", f"- 下一步: {p.next_action}", f"- 会上要问: {p.meeting_question}", ""])
    return "\n".join(lines)


def render_boss_update_md(pack: ActionableWorkpack) -> str:
    lines = ["# 老板/负责人汇报稿", "", "## 结论", pack.operating_summary, "", "## 需要管理关注"]
    for item in pack.top_actions[:8]:
        if item.priority == "高":
            lines.append(f"- {item.project}: {item.title}；Owner {item.owner}；下一步 {item.next_action}")
    lines.extend(["", "## 项目状态"])
    for p in pack.project_status[:6]:
        lines.append(f"- {p.project}: {p.status}；阻塞 {p.blocker}；下一步 {p.next_action}")
    return "\n".join(lines) + "\n"


def render_retro_md(pack: ActionableWorkpack) -> str:
    lines = ["# 问题复盘清单", ""]
    for r in pack.retro_checklist:
        lines.extend([f"## {r.project}", f"- 问题: {r.issue}", f"- 根因假设: {r.root_cause_hypothesis}", "- 预防动作:"])
        lines.extend([f"  - {x}" for x in r.prevention])
        lines.append("- 复盘问题:")
        lines.extend([f"  - {x}" for x in r.questions])
        lines.append("")
    return "\n".join(lines)


def render_todo_csv(pack: ActionableWorkpack) -> str:
    buf = StringIO()
    writer = csv.writer(buf)
    writer.writerow(["priority", "project", "owner", "title", "next_action", "due_hint", "evidence", "source"])
    for item in pack.todo_drafts:
        writer.writerow([item.priority, item.project, item.owner, item.title, item.next_action, item.due_hint, item.evidence, item.source])
    return buf.getvalue()


def _top_actions(employee: Dict[str, Any], boss: Dict[str, Any], narrative: Dict[str, Any]) -> List[WorkpackItem]:
    items: List[WorkpackItem] = []
    for d in boss.get("execution_controls", []) or []:
        issue = clean_business_text(d.get("issue") or d.get("decision") or "需要跟进", 140)
        if is_weak_business_signal(issue):
            continue
        next_action = clean_business_text(d.get("closure_standard") or "", 160)
        if not next_action or is_generic_recommendation(next_action):
            next_action = concrete_next_step(d.get("project") or "日常协作", next_action)
        items.append(WorkpackItem(
            d.get("priority") or "中",
            d.get("project") or "日常协作",
            d.get("owner") or "待识别",
            _task_title(issue, d.get("project") or "日常协作"),
            _next_action_text(next_action, d.get("project") or "日常协作"),
            "今天" if d.get("priority") == "高" else "本周内",
            clean_business_text(d.get("escalation_path") or d.get("source") or "boss_workbench", 120),
            "boss_workbench",
        ))
    for d in employee.get("focus_inbox", []) or []:
        msg = clean_business_text(d.get("message") or "需要跟进", 140)
        if is_weak_business_signal(msg):
            continue
        action = clean_business_text(d.get("action") or "确认下一步。", 160)
        if is_generic_recommendation(action):
            action = concrete_next_step(d.get("project") or "日常协作", action)
        items.append(WorkpackItem(
            d.get("priority") or "中",
            d.get("project") or "日常协作",
            d.get("owner") or "待识别",
            _task_title(msg, d.get("project") or "日常协作"),
            _next_action_text(action, d.get("project") or "日常协作"),
            "今天" if d.get("priority") == "高" else "本周内",
            msg,
            "employee_workbench",
        ))
    for d in narrative.get("decision_points", []) or []:
        rationale = clean_business_text(d.get("rationale") or "确认决策。", 140)
        if is_weak_business_signal(rationale):
            continue
        items.append(WorkpackItem(
            d.get("priority") or "中",
            _project_from_decision(d.get("decision", "")),
            d.get("owner") or "待识别",
            _task_title(d.get("decision") or "需要拍板", _project_from_decision(d.get("decision", ""))),
            _next_action_text(rationale, _project_from_decision(d.get("decision", ""))),
            d.get("due_hint") or "今天",
            "narrative_summary",
            "narrative_summary",
        ))
    return _dedupe_items(items)[:60]


def _message_drafts(employee: Dict[str, Any], comprehensive: Dict[str, Any], actions: List[WorkpackItem]) -> List[MessageDraft]:
    drafts: List[MessageDraft] = []
    for p in employee.get("people_briefs", []) or []:
        name = p.get("name") or "相关人"
        projects = _project_list(p.get("talk_about", [])) or ["相关事项"]
        msg = clean_business_text(p.get("suggested_message") or f"我想和你确认一下{projects[0]}当前状态、阻塞点和下一步时间。", 220)
        if is_weak_business_signal(msg):
            continue
        drafts.append(MessageDraft(name, projects[0], "确认状态/阻塞/下一步", msg, clean_business_text("；".join(p.get("evidence", [])[:2]), 120)))
    for item in actions[:12]:
        if item.owner and item.owner != "待识别":
            drafts.append(MessageDraft(item.owner, item.project, "推进高优事项", f"我看到【{item.project}】还有一个事项需要确认：{item.title}。\n建议下一步：{item.next_action}\n你这边今天能否给一下当前状态、阻塞点和预计关闭时间？", item.evidence))
    return _dedupe_messages(drafts)[:30]


def _project_status(narrative: Dict[str, Any], boss: Dict[str, Any], employee: Dict[str, Any]) -> List[ProjectStatusSheet]:
    statuses: List[ProjectStatusSheet] = []
    boss_by_name = {p.get("name"): p for p in boss.get("portfolio", []) or []}
    for p in narrative.get("progress", []) or []:
        name = p.get("project") or "未命名项目"
        b = boss_by_name.get(name, {})
        statuses.append(ProjectStatusSheet(
            name,
            p.get("stage") or b.get("state") or "观察中",
            compact(p.get("progress") or b.get("management_signal") or "", 180),
            compact(p.get("blocker") or _first(b.get("blockers")), 150),
            p.get("owner_hint") or "、".join(b.get("owners", [])[:3]) or "待识别",
            compact(p.get("next_milestone") or _first(b.get("next_moves")), 150),
            compact(_first(p.get("questions_to_ask")) or f"{name} 的 owner、关闭标准和下一次复盘时间是什么？", 150),
        ))
    for p in employee.get("project_context_packs", []) or []:
        if p.get("name") not in {x.project for x in statuses}:
            statuses.append(ProjectStatusSheet(p.get("name", ""), p.get("state", "观察中"), compact(p.get("one_liner", ""), 180), _first(p.get("blockers")), "、".join(p.get("people", [])[:3]) or "待识别", _first(p.get("next_actions")), _first(p.get("questions_to_ask"))))
    return statuses[:20]


def _daily_report(narrative: Dict[str, Any], employee: Dict[str, Any], comprehensive: Dict[str, Any], actions: List[WorkpackItem]) -> DailyReportDraft:
    completed = [compact(x.get("title", ""), 120) for x in employee.get("today_cards", [])[:4] if x.get("priority") != "高"]
    risks = [f"{a.project}: {a.title}" for a in actions if a.priority == "高"][:8]
    next_day = [f"{a.project}: {a.next_action}" for a in actions[:8]]
    note = f"基于 {len(comprehensive.get('work_logs', []) or [])} 条同步信号、{len(employee.get('focus_inbox', []) or [])} 条聚焦事项生成；需人工确认后再提交钉钉日志。"
    return DailyReportDraft("工作日报草稿", completed or ["整理项目风险、事项和会议上下文。"], risks, next_day, note)


def _retro_checklist(comprehensive: Dict[str, Any], narrative: Dict[str, Any]) -> List[RetroChecklist]:
    out: List[RetroChecklist] = []
    for r in comprehensive.get("retrospectives", []) or []:
        if is_weak_business_signal(r.get("issue", "")):
            continue
        out.append(RetroChecklist(r.get("project", ""), compact(r.get("issue", ""), 130), r.get("likely_cause", "需要补充根因"), r.get("prevention", [])[:4], r.get("review_questions", [])[:4]))
    for q in narrative.get("open_questions", [])[:6]:
        project = q.split(" 的")[0] if " 的" in q else "通用问题"
        if project not in {x.project for x in out}:
            out.append(RetroChecklist(project, q, "仍需人工追问确认。", ["把结论沉淀为 owner、关闭标准、截止时间。"], [q]))
    return out[:20]


def _preview_writebacks(todos: List[WorkpackItem], messages: List[MessageDraft], daily: DailyReportDraft) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for t in todos[:20]:
        out.append({"kind": "todo", "target": t.owner, "payload": {"title": t.title, "project": t.project, "next_action": t.next_action, "due_hint": t.due_hint}, "mode": "preview_only"})
    for m in messages[:15]:
        out.append({"kind": "message", "target": m.recipient, "payload": {"message": m.message, "project": m.project}, "mode": "preview_only"})
    out.append({"kind": "report", "target": "钉钉日志", "payload": {"title": daily.title, "content": _daily_text(daily)}, "mode": "preview_only"})
    return out


def _summary(narrative: Dict[str, Any], actions: List[WorkpackItem], statuses: List[ProjectStatusSheet], messages: List[MessageDraft]) -> str:
    base = narrative.get("board_conclusion") or narrative.get("one_sentence") or "已生成可执行工作包。"
    lead = clean_business_text(base, 220)
    high = len([x for x in actions if x.priority == "高"])
    top_projects = "、".join(dict.fromkeys(x.project for x in actions[:5] if x.project)) or "当前事项"
    return f"{lead} 今日应优先处理 {high} 个高优动作，重点项目：{top_projects}；输出待办草稿、项目状态单、跟进消息草稿和复盘清单。"


def _daily_text(daily: DailyReportDraft) -> str:
    lines = [daily.title, "", "已完成/已整理："]
    lines += [f"- {x}" for x in daily.completed]
    lines += ["", "风险/阻塞："] + [f"- {x}" for x in daily.risks]
    lines += ["", "明日/下一步："] + [f"- {x}" for x in daily.next_day]
    lines += ["", f"说明：{daily.evidence_note}"]
    return "\n".join(lines)


def _dedupe_items(items: List[WorkpackItem]) -> List[WorkpackItem]:
    seen = set()
    out = []
    for item in sorted(items, key=lambda x: (0 if x.priority == "高" else 1, x.project, x.owner, x.title)):
        key = (item.priority, item.project, item.owner, item.title[:70])
        if item.title and key not in seen:
            seen.add(key)
            out.append(item)
    return out


def _dedupe_messages(items: List[MessageDraft]) -> List[MessageDraft]:
    seen = set()
    out = []
    for item in items:
        key = (item.recipient, item.project, item.message[:70])
        if item.message and key not in seen:
            seen.add(key)
            out.append(item)
    return out


def _task_title(raw: str, project: str) -> str:
    raw = clean_business_text(raw, 90)
    project = project or "相关事项"
    lower = raw.lower()
    if any(word in raw for word in ("告警", "异常", "失败", "报错")):
        return f"排查 {project} 异常/告警并给出处理结论"
    if any(word in raw for word in ("风险", "明确问题", "影响范围")):
        return f"确认 {project} 问题影响范围和关闭方案"
    if any(word in raw for word in ("阻塞", "卡住", "延期")):
        return f"解除 {project} 阻塞并明确恢复时间"
    if any(word in raw for word in ("owner", "负责人", "闭环")):
        return f"明确 {project} owner、关闭标准和复盘时间"
    if any(word in raw for word in ("确认", "跟进", "处理", "推进")) or any(word in lower for word in ("todo", "action")):
        return f"跟进 {project}: {raw}"
    return f"确认 {project}: {raw}"


def _next_action_text(raw: str, project: str) -> str:
    raw = clean_business_text(raw, 140)
    project = project or "相关事项"
    if is_generic_recommendation(raw):
        return concrete_next_step(project, raw)
    if "owner" in raw or "关闭" in raw or "截止" in raw:
        return f"为 {project} 明确 owner、截止时间、处理结果和可验证证据。"
    if "升级" in raw:
        return f"确认 {project} 当前响应状态；未响应则按升级路径处理。"
    if any(word in raw for word in ("问题", "有问题", "gpt", "GPT", "异常", "告警", "风险")):
        return f"请 owner 说明 {project} 的影响范围、当前状态、处理方案和预计关闭时间。"
    if raw:
        return raw
    return f"确认 {project} 当前状态、阻塞点和下一步时间。"


def _project_from_decision(text: str) -> str:
    text = text or "日常协作"
    if "推进 " in text:
        return compact(text.split("推进 ", 1)[1].split(" 的", 1)[0], 60)
    if "为 " in text:
        return compact(text.split("为 ", 1)[1].split(" 指定", 1)[0], 60)
    return "日常协作"


def _project_list(items: List[str]) -> List[str]:
    out: List[str] = []
    for item in items:
        for token in ("HMS", "WMS", "海外仓", "Agent", "数据算法", "BI"):
            if token in item and token not in out:
                out.append(token)
    return out


def _first(items: Any) -> str:
    if isinstance(items, list) and items:
        return compact(items[0], 140)
    if isinstance(items, str):
        return compact(items, 140)
    return ""


def _action_card(x: WorkpackItem) -> str:
    cls = " high" if x.priority == "高" else ""
    return f'''<article class="card{cls}"><span>{escape(x.priority)}</span><h3>{escape(x.project)}</h3><p><b>{escape(x.title)}</b></p><p>{escape(x.next_action)}</p><p class="muted">Owner: {escape(x.owner)} · {escape(x.due_hint)}</p></article>'''


def _todo_row(x: WorkpackItem) -> str:
    cls = " class='high'" if x.priority == "高" else ""
    return f"<tr{cls}><td>{escape(x.priority)}</td><td>{escape(x.project)}</td><td>{escape(x.owner)}</td><td>{escape(x.title)}</td><td>{escape(x.next_action)}</td><td>{escape(x.due_hint)}</td><td>{escape(x.evidence)}</td></tr>"


def _message_block(x: MessageDraft) -> str:
    return f'''<article class="card"><h3>{escape(x.recipient)}</h3><p class="muted">{escape(x.project)} · {escape(x.purpose)}</p><pre>{escape(x.message)}</pre><p class="muted">证据：{escape(x.evidence)}</p></article>'''


def _project_block(x: ProjectStatusSheet) -> str:
    return f'''<article class="card"><h3>{escape(x.project)}</h3><p class="muted">{escape(x.status)} · Owner {escape(x.owner)}</p><p>{escape(x.progress)}</p><h4>阻塞</h4><p>{escape(x.blocker)}</p><h4>下一步</h4><p>{escape(x.next_action)}</p><h4>会上要问</h4><p>{escape(x.meeting_question)}</p></article>'''


def _retro_block(x: RetroChecklist) -> str:
    prevention = [clean_business_text(p, 140) for p in x.prevention if not is_generic_recommendation(p)]
    questions = [clean_business_text(q, 140) for q in x.questions]
    return f'''<article class="card"><h3>{escape(x.project)}</h3><p>{escape(clean_business_text(x.issue, 140))}</p><h4>根因假设</h4><p>{escape(clean_business_text(x.root_cause_hypothesis, 140))}</p><h4>预防动作</h4><ul>{''.join(f'<li>{escape(p)}</li>' for p in prevention) or '<li>暂无</li>'}</ul><h4>复盘问题</h4><ul>{''.join(f'<li>{escape(q)}</li>' for q in questions) or '<li>暂无</li>'}</ul></article>'''


def _empty(text: str) -> str:
    return f"<p class='empty'>{escape(text)}</p>"


def _row_empty(cols: int) -> str:
    return f"<tr><td colspan='{cols}' class='empty'>暂无数据</td></tr>"


def _css() -> str:
    return """
:root{--ink:#10221d;--muted:#61736a;--paper:#f7ecd8;--card:#fffaf0;--green:#255d4e;--amber:#b76f16;--red:#96351f;--shadow:0 24px 80px rgba(54,39,14,.14)}*{box-sizing:border-box}body{margin:0;font-family:'Avenir Next','PingFang SC',sans-serif;color:var(--ink);background:linear-gradient(140deg,#fbf3e2,#e5cfaa 58%,#dbe8da)}body:before{content:"";position:fixed;inset:0;background:radial-gradient(circle at 8% 6%,rgba(183,111,22,.22),transparent 30rem),radial-gradient(circle at 92% 16%,rgba(37,93,78,.22),transparent 32rem),repeating-linear-gradient(90deg,rgba(16,34,29,.03) 0 1px,transparent 1px 88px);pointer-events:none}.wrap{position:relative;width:min(1360px,calc(100% - 34px));margin:auto;padding:62px 0 72px}.pill{display:inline-flex;border-radius:999px;border:1px solid rgba(183,111,22,.35);background:rgba(255,226,166,.5);padding:8px 12px;font-size:12px;font-weight:900;color:#70410d}h1,h2,h3,h4{margin:0}h1{font-family:'Songti SC',serif;font-size:clamp(54px,8vw,108px);line-height:.88;letter-spacing:-.075em;margin:14px 0 20px}header p{max-width:980px;color:var(--muted);font-size:20px;line-height:1.75}section{margin:28px 0}.panel,.card{background:rgba(255,250,240,.9);border:1px solid rgba(16,34,29,.1);border-radius:30px;box-shadow:var(--shadow);padding:22px}.grid{display:grid;grid-template-columns:repeat(2,1fr);gap:16px}h2{font-family:'Songti SC',serif;font-size:clamp(31px,4vw,54px);letter-spacing:-.05em;margin-bottom:16px}h3{font-size:22px;margin-bottom:8px}h4{font-size:12px;color:var(--amber);letter-spacing:.1em;text-transform:uppercase;margin-top:14px}.card span{display:inline-flex;border-radius:999px;background:rgba(37,93,78,.1);color:var(--green);padding:6px 9px;font-size:12px;font-weight:900;margin-bottom:10px}.high td,.card.high p{color:var(--red);font-weight:800}p,li,td{color:var(--muted);line-height:1.65}pre{white-space:pre-wrap;background:rgba(16,34,29,.06);padding:14px;border-radius:18px;color:var(--ink);line-height:1.55}code{background:rgba(16,34,29,.06);padding:3px 6px;border-radius:8px}table{width:100%;border-collapse:collapse;background:rgba(255,250,240,.72);border-radius:22px;overflow:hidden}th,td{text-align:left;padding:12px;border-bottom:1px solid rgba(16,34,29,.08);vertical-align:top}th{background:rgba(37,93,78,.08);color:var(--green);font-size:12px;letter-spacing:.08em;text-transform:uppercase}.muted,.empty{color:var(--muted)}@media(max-width:880px){.grid{grid-template-columns:1fr}th,td{font-size:12px;padding:9px}}
"""
