import json
from dataclasses import dataclass, field
from html import escape
from pathlib import Path
from typing import Any, Dict, List

from .report_io import write_json_html
from .signals import clean_business_text, compact, concrete_next_step, is_generic_recommendation, is_weak_business_signal, load_json


@dataclass
class EmployeeNeed:
    title: str
    pain: str
    platform_feature: str
    current_support: str
    next_iteration: str


@dataclass
class WorkMoment:
    name: str
    question: str
    assistant_response: str
    data_sources: List[str] = field(default_factory=list)


@dataclass
class TodayCard:
    title: str
    priority: str
    reason: str
    suggested_action: str
    evidence: List[str] = field(default_factory=list)


@dataclass
class FocusInboxItem:
    kind: str
    priority: str
    project: str
    owner: str
    message: str
    action: str
    source: str


@dataclass
class PeopleBrief:
    name: str
    why_now: str
    talk_about: List[str] = field(default_factory=list)
    suggested_message: str = ""
    evidence: List[str] = field(default_factory=list)


@dataclass
class ProjectContextPack:
    name: str
    state: str
    one_liner: str
    blockers: List[str] = field(default_factory=list)
    next_actions: List[str] = field(default_factory=list)
    questions_to_ask: List[str] = field(default_factory=list)
    people: List[str] = field(default_factory=list)


@dataclass
class AutomationIdea:
    title: str
    trigger: str
    output: str
    safety: str
    maturity: str


@dataclass
class EmployeeWorkbenchReport:
    run_dir: str
    product_thesis: str
    employee_needs: List[EmployeeNeed]
    work_moments: List[WorkMoment]
    today_cards: List[TodayCard]
    focus_inbox: List[FocusInboxItem]
    people_briefs: List[PeopleBrief]
    project_context_packs: List[ProjectContextPack]
    automation_backlog: List[AutomationIdea]
    safety_rules: List[str]
    rebuild_notes: List[str]


def build_employee_workbench(run_dir: Path) -> EmployeeWorkbenchReport:
    run_dir = Path(run_dir)
    reports = run_dir / "reports"
    audit = load_json(reports / "professional_audit.json")
    comprehensive = load_json(reports / "comprehensive_assistant.json")
    ledger = load_json(reports / "action_ledger.json")
    meetings = load_json(reports / "meeting_brief.json")
    evaluation = load_json(reports / "run_evaluation.json")

    needs = _employee_needs()
    moments = _work_moments()
    inbox = _focus_inbox(comprehensive, ledger, audit)
    projects = _project_packs(comprehensive, audit)
    people = _people_briefs(comprehensive)
    cards = _today_cards(inbox, projects, people, meetings, evaluation)
    automation = _automation_backlog()
    safety = [
        "同事画像只描述工作协作事实：项目、渠道、风险/动作信号、建议沟通，不做人品/性格/隐私判断。",
        "所有写回钉钉动作默认 preview_only，必须让员工确认目标、内容和影响范围。",
        "任何结论都能回到原始证据或报告来源，不能把模型猜测包装成事实。",
        "员工可以删除、修正或冻结长期记忆，避免一次性噪声固化成画像。",
        "平台优先降低工作负担，不制造更多看板；默认只推送需要行动的少数事项。",
    ]
    notes = [
        "把旧系统从报告集合重构为个人工作台：先回答我今天做什么、找谁、为什么。",
        "保留管理汇报能力，但第一入口变成个人的今日事项、聚焦收件箱和项目上下文包。",
        "把全面助手作为中间层，employee_workbench 作为最终产品体验层。",
    ]
    return EmployeeWorkbenchReport(
        run_dir=str(run_dir),
        product_thesis="如果我是员工，我不希望再多一个看板；我希望它每天自动告诉我：今天最该处理什么、该找谁、项目发生了什么、哪些问题需要复盘，并在我确认后帮我写回钉钉。",
        employee_needs=needs,
        work_moments=moments,
        today_cards=cards,
        focus_inbox=inbox,
        people_briefs=people,
        project_context_packs=projects,
        automation_backlog=automation,
        safety_rules=safety,
        rebuild_notes=notes,
    )


def write_employee_workbench_outputs(report: EmployeeWorkbenchReport, out_dir: Path):
    return write_json_html(out_dir, "employee_workbench", report, render_employee_workbench_html(report))


def render_employee_workbench_html(report: EmployeeWorkbenchReport) -> str:
    metrics = {
        "今日卡片": len(report.today_cards),
        "聚焦事项": len(report.focus_inbox),
        "建议找人": len(report.people_briefs),
        "项目上下文包": len(report.project_context_packs),
    }
    metric_cards = "".join(f"<div class='metric'><b>{v}</b><span>{escape(k)}</span></div>" for k, v in metrics.items())
    cards = "".join(_today_card(x) for x in report.today_cards) or _empty("暂无今日卡片")
    inbox = "".join(_inbox_row(x) for x in report.focus_inbox[:40]) or _row_empty(7)
    people = "".join(_people_card(x) for x in report.people_briefs[:16]) or _empty("暂无建议找人")
    projects = "".join(_project_card(x) for x in report.project_context_packs[:12]) or _empty("暂无项目上下文包")
    return f'''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>DingMemo 个人工作台</title><style>{_css()}</style></head><body><main class="wrap"><header><span class="pill">Personal Workbench · Today / Inbox / People / Projects</span><h1>个人工作台</h1><p>按今天可执行的工作来组织：先看必须处理的事项，再看聚焦收件箱、要找的人和项目上下文。</p></header><section class="metrics">{metric_cards}</section><section><h2>今日必须处理</h2><div class="grid">{cards}</div></section><section class="panel"><h2>聚焦收件箱</h2><table><thead><tr><th>类型</th><th>优先级</th><th>项目</th><th>负责人</th><th>消息</th><th>建议动作</th><th>来源</th></tr></thead><tbody>{inbox}</tbody></table></section><section><h2>今天建议找谁</h2><div class="grid compact">{people}</div></section><section><h2>项目上下文包</h2><div class="grid">{projects}</div></section></main></body></html>'''


def _employee_needs() -> List[EmployeeNeed]:
    return [
        EmployeeNeed("早上 5 分钟进入状态", "消息太多，不知道先看哪个群、哪个项目、哪条风险。", "今日事项：只给 5-8 张必须处理的卡片。", "已从风险、待办、会议、项目审计中生成 TodayCard。", "接入日历触发，每天上班前自动生成。"),
        EmployeeNeed("把碎片消息变成任务", "群里说了很多‘需要/跟进/确认’，但没有进入待办。", "聚焦收件箱：把问题、动作、决策分流，并给出建议下一步。", "已从 action_ledger / professional_audit 生成 focus inbox。", "增加确认后创建钉钉待办/发 DING。"),
        EmployeeNeed("开会前快速补上下文", "进会前不知道项目最新风险、谁在推进、上次结论是什么。", "项目上下文包：进展、阻塞、相关人、问题清单、证据。", "已基于 project_rooms 和审计卡片生成。", "按具体会议自动绑定相关项目包。"),
        EmployeeNeed("知道今天该找谁", "很多问题不是自己做，而是要找到对的人确认。", "People Brief：为什么找他、聊什么、建议话术。", "已从同事画像和 follow-up 生成找人建议。", "结合组织架构、群成员、单聊历史优化责任归属。"),
        EmployeeNeed("下班不用重写日报", "一天工作散落在聊天、会议、文档、待办里，日报很难还原。", "工作日志草稿：自动归纳完成、风险、待办、明日计划。", "已形成日志与同步信号基础。", "生成可编辑日报/周报草稿，确认后通过 report 写回。"),
        EmployeeNeed("问题不要重复发生", "问题解决后没有复盘，下周继续踩坑。", "问题复盘：根因假设、预防动作、复盘问题。", "已基于风险项目生成 retrospective。", "引入跨周趋势，识别重复风险模式。"),
    ]


def _work_moments() -> List[WorkMoment]:
    return [
        WorkMoment("上班前", "今天我应该先处理什么？", "给出今日卡片：高风险项目、需要确认的人、临近会议、未闭环事项。", ["待办", "群聊", "会议", "项目审计"]),
        WorkMoment("处理消息时", "哪些消息需要我回复？", "把消息分成风险、问题、动作、决策、普通同步，隐藏低价值噪声。", ["群聊", "单聊", "@我"]),
        WorkMoment("会议前", "这个会我该带着哪些上下文进去？", "生成会议包：项目背景、上次结论、风险、相关人、要问的问题。", ["日历", "听记", "项目进展卡"]),
        WorkMoment("推进项目时", "这个项目现在卡在哪里？", "展示项目上下文包和下一步动作，按 owner/渠道/证据组织。", ["项目审计", "文档", "待办", "群聊"]),
        WorkMoment("下班前", "今天做了什么，明天还剩什么？", "生成日报草稿、未闭环事项和明日优先级。", ["日志", "事项账本", "会议", "同步信号"]),
        WorkMoment("周复盘", "哪些问题反复出现？", "生成复盘清单：根因、预防动作、下周检查点。", ["长期记忆", "风险账本", "项目趋势"]),
    ]


def _focus_inbox(comprehensive: Dict[str, Any], ledger: Dict[str, Any], audit: Dict[str, Any]) -> List[FocusInboxItem]:
    items: List[FocusInboxItem] = []
    for f in comprehensive.get("follow_ups", []) or []:
        msg = clean_business_text(f.get("task", ""), 140)
        if is_weak_business_signal(msg):
            continue
        action = clean_business_text(f.get("suggested_next_step", ""), 140)
        if is_generic_recommendation(action):
            action = concrete_next_step(f.get("project", ""), action)
        items.append(FocusInboxItem("跟进", f.get("priority", "中"), f.get("project", ""), f.get("owner", ""), msg, action, f.get("source", "")))
    for row in ledger.get("items", []) or []:
        kind = str(row.get("kind") or "事项")
        if kind.lower() in {"risk", "风险", "question", "问题", "action", "动作"}:
            msg = clean_business_text(row.get("text", ""), 140)
            if is_weak_business_signal(msg):
                continue
            items.append(FocusInboxItem(kind, row.get("priority") or ("高" if "risk" in kind.lower() or kind == "风险" else "中"), row.get("project", ""), row.get("owner", ""), msg, _action_for(kind, row.get("project", ""), row.get("owner", "")), row.get("source", "ledger")))
    for project in audit.get("projects", []) or []:
        if project.get("risks") and not project.get("actions"):
            msg = _evidence_text(project.get("risks", [{}])[0])
            if is_weak_business_signal(msg):
                continue
            items.append(FocusInboxItem("风险未闭环", "高", project.get("name", ""), "、".join((project.get("people") or ["待识别"])[:3]), msg, concrete_next_step(project.get("name", "")), "professional_audit"))
    return _dedupe_inbox(items)[:80]


def _project_packs(comprehensive: Dict[str, Any], audit: Dict[str, Any]) -> List[ProjectContextPack]:
    source = comprehensive.get("project_rooms") or audit.get("projects") or []
    packs: List[ProjectContextPack] = []
    for p in source:
        blockers = [_evidence_text(x) for x in (p.get("blockers") or p.get("risks") or [])[:5]]
        blockers = [x for x in blockers if not is_weak_business_signal(x)]
        next_actions = [_clean_move(p.get("name", ""), x) for x in (p.get("next_actions") or p.get("recommended_moves") or p.get("actions") or [])[:5]]
        packs.append(ProjectContextPack(
            name=p.get("name", ""),
            state=p.get("state") or p.get("status") or "观察中",
            one_liner=clean_business_text(p.get("progress_summary") or p.get("assessment") or "", 220),
            blockers=blockers,
            next_actions=next_actions,
            questions_to_ask=[clean_business_text(x, 160) for x in (p.get("review_questions") or [])[:5]],
            people=(p.get("owners") or p.get("people") or [])[:8],
        ))
    return packs[:30]


def _people_briefs(comprehensive: Dict[str, Any]) -> List[PeopleBrief]:
    out: List[PeopleBrief] = []
    for p in comprehensive.get("colleague_profiles", []) or []:
        suggestions = p.get("engagement_suggestions", []) or []
        projects = p.get("projects", []) or []
        why = clean_business_text(p.get("collaboration_mode") or p.get("role_summary") or "近期有协作信号", 140)
        topic = suggestions[:3] or [f"确认 {'、'.join(projects[:2]) or '相关事项'} 的下一步。"]
        suggested = f"我看到你这边和{'、'.join(projects[:2]) or '相关事项'}有关，想确认一下当前状态、阻塞点和下一步时间。"
        evidence = [clean_business_text(x, 120) for x in p.get("evidence", [])[:3] if not is_weak_business_signal(x)]
        out.append(PeopleBrief(p.get("name", ""), why, topic, suggested, evidence))
    return out[:40]


def _today_cards(inbox: List[FocusInboxItem], projects: List[ProjectContextPack], people: List[PeopleBrief], meetings: Dict[str, Any], evaluation: Dict[str, Any]) -> List[TodayCard]:
    cards: List[TodayCard] = []
    for item in inbox[:5]:
        cards.append(TodayCard(f"处理：{item.project or item.kind}", item.priority, item.message, item.action, [item.source]))
    for project in projects[:4]:
        if project.blockers:
            cards.append(TodayCard(f"项目阻塞：{project.name}", "高", project.blockers[0], project.next_actions[0] if project.next_actions else "补充 owner 和关闭标准。", project.questions_to_ask[:2]))
    for person in people[:4]:
        cards.append(TodayCard(f"找人确认：{person.name}", "中", person.why_now, person.suggested_message, person.talk_about[:2]))
    meeting_count = len(meetings.get("meetings", []) or [])
    if meeting_count:
        cards.append(TodayCard("会议准备", "中", f"识别到 {meeting_count} 个会议 Brief。", "会前打开相关项目上下文包，确认要问的问题。", ["meeting_brief"]))
    score = evaluation.get("score")
    if score and score < 90:
        cards.append(TodayCard("数据质量检查", "低", f"系统评测 {score} 分，仍有补采空间。", "优先补日志、单聊、文档正文和 owner 归属。", evaluation.get("recommendations", [])[:2]))
    return _dedupe_cards(cards)[:12]


def _automation_backlog() -> List[AutomationIdea]:
    return [
        AutomationIdea("每日 08:45 早报", "工作日前 15 分钟", "今日卡片、要找的人、会议准备、风险提醒", "只生成本地报告，不主动发消息", "P0"),
        AutomationIdea("会议前 10 分钟上下文包", "日历会议即将开始", "项目背景、上次结论、风险、问题清单", "只读日历/听记/项目证据", "P0"),
        AutomationIdea("下班日报草稿", "每天 18:00 或用户手动触发", "完成事项、风险、明日计划、缺证据提示", "确认后才通过 report 写回", "P1"),
        AutomationIdea("风险 24 小时未闭环提醒", "高风险有证据但无动作", "建议找人、建议话术、关闭标准", "确认后才 DING 或建待办", "P1"),
        AutomationIdea("周五问题复盘", "每周五下午", "重复风险、根因、预防动作、下周检查点", "只汇总工作事实", "P1"),
        AutomationIdea("长期记忆维护", "每次 run 结束", "新增/更新/冲突/可删除记忆", "员工可编辑和删除", "P2"),
    ]


def _action_for(kind: str, project: str, owner: str) -> str:
    if "risk" in kind.lower() or kind == "风险":
        return concrete_next_step(project)
    if "question" in kind.lower() or kind == "问题":
        return f"找 {owner or '相关人'} 明确答案，并沉淀到文档或待办。"
    return f"推进 {project or '该事项'} 的下一步，并记录结果。"


def _dedupe_inbox(items: List[FocusInboxItem]) -> List[FocusInboxItem]:
    seen = set()
    out = []
    for item in sorted(items, key=lambda x: (0 if x.priority == "高" else 1, x.project, x.owner, x.message)):
        key = (item.kind, item.project, item.owner, item.message[:80])
        if item.message and key not in seen:
            seen.add(key)
            out.append(item)
    return out


def _dedupe_cards(cards: List[TodayCard]) -> List[TodayCard]:
    seen = set()
    out = []
    for card in cards:
        key = (card.title, card.reason[:80])
        if key not in seen:
            seen.add(key)
            out.append(card)
    return out


def _evidence_text(item: Any) -> str:
    if isinstance(item, dict):
        return clean_business_text(item.get("text") or item.get("summary") or item.get("title") or json.dumps(item, ensure_ascii=False), 140)
    return clean_business_text(item, 140)


def _clean_move(project: str, item: Any) -> str:
    text = _evidence_text(item)
    return concrete_next_step(project, text) if is_generic_recommendation(text) else text


def _need_card(x: EmployeeNeed) -> str:
    return f'''<article class="card"><h3>{escape(x.title)}</h3><p class="pain">{escape(x.pain)}</p><h4>平台功能</h4><p>{escape(x.platform_feature)}</p><h4>当前支持</h4><p>{escape(x.current_support)}</p><h4>下一步</h4><p>{escape(x.next_iteration)}</p></article>'''


def _moment_card(x: WorkMoment) -> str:
    return f'''<article class="moment"><b>{escape(x.name)}</b><h3>{escape(x.question)}</h3><p>{escape(x.assistant_response)}</p><span>{escape(' / '.join(x.data_sources))}</span></article>'''


def _today_card(x: TodayCard) -> str:
    cls = " high" if x.priority == "高" else ""
    return f'''<article class="card today{cls}"><span class="priority">{escape(x.priority)}</span><h3>{escape(x.title)}</h3><p>{escape(x.reason)}</p><h4>建议动作</h4><p>{escape(x.suggested_action)}</p><h4>证据</h4><ul>{_list(x.evidence)}</ul></article>'''


def _inbox_row(x: FocusInboxItem) -> str:
    cls = " class='high'" if x.priority == "高" else ""
    return f"<tr{cls}><td>{escape(x.kind)}</td><td>{escape(x.priority)}</td><td>{escape(x.project)}</td><td>{escape(x.owner)}</td><td>{escape(x.message)}</td><td>{escape(x.action)}</td><td>{escape(x.source)}</td></tr>"


def _people_card(x: PeopleBrief) -> str:
    return f'''<article class="card"><h3>{escape(x.name)}</h3><p>{escape(x.why_now)}</p><h4>聊什么</h4><ul>{_list(x.talk_about)}</ul><h4>建议消息</h4><p>{escape(x.suggested_message)}</p></article>'''


def _project_card(x: ProjectContextPack) -> str:
    return f'''<article class="card"><h3>{escape(x.name)}</h3><p class="state">{escape(x.state)} · {escape('、'.join(x.people[:4]) or '待识别')}</p><p>{escape(x.one_liner)}</p><h4>阻塞</h4><ul>{_list(x.blockers)}</ul><h4>下一步</h4><ul>{_list(x.next_actions)}</ul><h4>要问的问题</h4><ul>{_list(x.questions_to_ask)}</ul></article>'''


def _automation_card(x: AutomationIdea) -> str:
    return f'''<article class="card"><span class="priority">{escape(x.maturity)}</span><h3>{escape(x.title)}</h3><p><b>触发：</b>{escape(x.trigger)}</p><p><b>输出：</b>{escape(x.output)}</p><p><b>安全：</b>{escape(x.safety)}</p></article>'''


def _list(items: List[str]) -> str:
    cleaned = [clean_business_text(x, 160) for x in items if not is_weak_business_signal(x)]
    return "".join(f"<li>{escape(x)}</li>" for x in cleaned) or "<li>暂无</li>"


def _empty(text: str) -> str:
    return f"<p class='empty'>{escape(text)}</p>"


def _row_empty(cols: int) -> str:
    return f"<tr><td colspan='{cols}' class='empty'>暂无数据</td></tr>"


def _css() -> str:
    return """
:root{--ink:#10221d;--muted:#63756d;--paper:#f6ecd8;--card:#fffaf0;--green:#255d4e;--amber:#b86c16;--red:#96351f;--blue:#284f73;--shadow:0 24px 80px rgba(54,39,14,.14)}*{box-sizing:border-box}body{margin:0;font-family:'Avenir Next','PingFang SC',sans-serif;color:var(--ink);background:linear-gradient(140deg,#fbf3e2 0%,#e6d1ad 58%,#d8e5d8 100%)}body:before{content:"";position:fixed;inset:0;background:radial-gradient(circle at 7% 5%,rgba(184,108,22,.24),transparent 30rem),radial-gradient(circle at 92% 17%,rgba(37,93,78,.22),transparent 32rem),repeating-linear-gradient(90deg,rgba(16,34,29,.03) 0 1px,transparent 1px 88px);pointer-events:none}.wrap{position:relative;width:min(1380px,calc(100% - 34px));margin:auto;padding:60px 0 72px}.pill{display:inline-flex;border-radius:999px;border:1px solid rgba(184,108,22,.35);background:rgba(255,225,166,.5);padding:8px 12px;font-size:12px;font-weight:900;color:#70410d}h1,h2,h3,h4{margin:0}h1{font-family:'Songti SC',serif;font-size:clamp(52px,8vw,104px);line-height:.88;letter-spacing:-.075em;margin:14px 0 20px}header p{max-width:980px;color:var(--muted);font-size:20px;line-height:1.75}section{margin:26px 0}.metrics{display:grid;grid-template-columns:repeat(5,1fr);gap:12px}.metric,.panel,.card,.moment{background:rgba(255,250,240,.88);border:1px solid rgba(16,34,29,.1);border-radius:30px;box-shadow:var(--shadow);padding:21px}.metric b{display:block;font-family:'Songti SC',serif;font-size:44px;color:var(--green);line-height:.95}.metric span{font-size:13px;font-weight:900;color:var(--muted)}.two{display:grid;grid-template-columns:1fr 1fr;gap:16px}.grid{display:grid;grid-template-columns:repeat(2,1fr);gap:16px}.grid.compact{grid-template-columns:repeat(4,1fr)}.moments{display:grid;grid-template-columns:repeat(6,1fr);gap:12px}.moment{min-height:230px}.moment b,.priority{display:inline-flex;border-radius:999px;background:rgba(37,93,78,.1);color:var(--green);padding:6px 10px;font-size:12px;font-weight:900;margin-bottom:10px}.moment span{display:block;color:var(--amber);font-size:12px;font-weight:900;margin-top:12px}h2{font-family:'Songti SC',serif;font-size:clamp(30px,4vw,54px);letter-spacing:-.05em;margin-bottom:16px}h3{font-size:22px;margin-bottom:8px}h4{font-size:12px;color:var(--amber);letter-spacing:.1em;text-transform:uppercase;margin-top:14px}.pain{color:var(--red)}.state{color:var(--green);font-weight:900}p,li,td{color:var(--muted);line-height:1.65}ul{padding-left:20px}table{width:100%;border-collapse:collapse;background:rgba(255,250,240,.72);border-radius:22px;overflow:hidden}th,td{text-align:left;padding:12px;border-bottom:1px solid rgba(16,34,29,.08);vertical-align:top}th{background:rgba(37,93,78,.08);color:var(--green);font-size:12px;letter-spacing:.08em;text-transform:uppercase}.high td,.today.high p{color:var(--red);font-weight:800}.empty{font-style:italic}@media(max-width:1180px){.moments{grid-template-columns:repeat(3,1fr)}.grid.compact{grid-template-columns:repeat(2,1fr)}.metrics{grid-template-columns:repeat(3,1fr)}}@media(max-width:820px){.two,.grid,.grid.compact,.moments{grid-template-columns:1fr}.metrics{grid-template-columns:repeat(2,1fr)}}@media(max-width:560px){.metrics{grid-template-columns:1fr}th,td{font-size:12px;padding:9px}}
"""
