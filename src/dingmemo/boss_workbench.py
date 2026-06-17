import json
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from html import escape
from pathlib import Path
from typing import Any, Dict, List

from .report_io import write_json_html
from .signals import clean_business_text, compact, is_generic_recommendation, is_weak_business_signal, load_json


@dataclass
class BossQuestion:
    question: str
    answer: str
    evidence: List[str] = field(default_factory=list)
    next_move: str = ""


@dataclass
class PortfolioProject:
    name: str
    state: str
    management_signal: str
    evidence_count: int
    risk_count: int
    action_count: int
    owners: List[str] = field(default_factory=list)
    blockers: List[str] = field(default_factory=list)
    next_moves: List[str] = field(default_factory=list)


@dataclass
class OrgPulse:
    dimension: str
    status: str
    score: int
    finding: str
    management_action: str


@dataclass
class LeaderAttention:
    name: str
    reason: str
    load_signal: str
    projects: List[str] = field(default_factory=list)
    suggested_ask: str = ""
    evidence: List[str] = field(default_factory=list)


@dataclass
class ExecutionControl:
    priority: str
    owner: str
    project: str
    issue: str
    closure_standard: str
    escalation_path: str


@dataclass
class MeetingGovernance:
    title: str
    value: str
    decision_quality: str
    follow_up_quality: str
    management_action: str


@dataclass
class BossAutomation:
    title: str
    cadence: str
    output: str
    decision_value: str
    safety: str


@dataclass
class BossWorkbenchReport:
    run_dir: str
    thesis: str
    boss_questions: List[BossQuestion]
    portfolio: List[PortfolioProject]
    org_pulse: List[OrgPulse]
    leader_attention: List[LeaderAttention]
    execution_controls: List[ExecutionControl]
    meeting_governance: List[MeetingGovernance]
    automations: List[BossAutomation]
    safety_rules: List[str]
    board_talk_track: List[str]


def build_boss_workbench(run_dir: Path) -> BossWorkbenchReport:
    run_dir = Path(run_dir)
    reports = run_dir / "reports"
    audit = load_json(reports / "professional_audit.json")
    comprehensive = load_json(reports / "comprehensive_assistant.json")
    employee = load_json(reports / "employee_workbench.json")
    network = load_json(reports / "entity_network.json")
    ledger = load_json(reports / "action_ledger.json")
    person = load_json(reports / "person_graph.json")
    meeting = load_json(reports / "meeting_brief.json")
    evaluation = load_json(reports / "run_evaluation.json")

    portfolio = _portfolio(audit, comprehensive)
    org_pulse = _org_pulse(audit, comprehensive, network, ledger, evaluation)
    leaders = _leader_attention(audit, comprehensive, person)
    controls = _execution_controls(comprehensive, ledger, audit)
    governance = _meeting_governance(meeting, controls)
    questions = _boss_questions(portfolio, org_pulse, leaders, controls, governance, employee)
    automations = _automations()
    safety = [
        "管理视角只使用工作协作证据：项目、风险、动作、会议、待办、组织协作，不做私人生活或人格评价。",
        "人员分析用于负载、责任和协作风险识别，不输出主观绩效裁决；任何人事判断必须回到正式制度和人工复核。",
        "风险升级、DING、待办创建、日报周报写回默认 preview_only，必须由负责人确认。",
        "所有结论应能追溯到项目、渠道、会议、待办或报告证据，禁止把推测当事实。",
        "管理驾驶舱默认展示趋势和结构性问题，避免用单条聊天截屏做过度解读。",
    ]
    talk_track = _talk_track(portfolio, org_pulse, leaders, controls, evaluation)
    return BossWorkbenchReport(
        run_dir=str(run_dir),
        thesis="按项目风险、执行控制项和关键协作人生成管理动作清单。",
        boss_questions=questions,
        portfolio=portfolio,
        org_pulse=org_pulse,
        leader_attention=leaders,
        execution_controls=controls,
        meeting_governance=governance,
        automations=automations,
        safety_rules=safety,
        board_talk_track=talk_track,
    )


def write_boss_workbench_outputs(report: BossWorkbenchReport, out_dir: Path):
    return write_json_html(out_dir, "boss_workbench", report, render_boss_workbench_html(report))


def render_boss_workbench_html(report: BossWorkbenchReport) -> str:
    metrics = {
        "管理问题": len(report.boss_questions),
        "项目组合": len(report.portfolio),
        "组织脉搏": len(report.org_pulse),
        "关注人员": len(report.leader_attention),
        "执行控制项": len(report.execution_controls),
        "会议治理": len(report.meeting_governance),
    }
    metric_cards = "".join(f"<div class='metric'><b>{v}</b><span>{escape(k)}</span></div>" for k, v in metrics.items())
    decisions = "".join(_decision_card(x) for x in _decision_items(report)) or _empty("暂无必须拍板项")
    questions = "".join(_question_card(x) for x in report.boss_questions) or _empty("暂无管理问题")
    pulse = "".join(_pulse_card(x) for x in report.org_pulse) or _empty("暂无组织脉搏")
    portfolio = "".join(_portfolio_card(x) for x in report.portfolio) or _empty("暂无项目组合")
    leaders = "".join(_leader_card(x) for x in report.leader_attention) or _empty("暂无关注人员")
    controls = "".join(_control_row(x) for x in report.execution_controls[:40]) or _row_empty(6)
    meetings = "".join(_meeting_card(x) for x in report.meeting_governance) or _empty("暂无会议治理")
    return f'''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>DingMemo 管理看板</title><style>{_css()}</style></head><body><main class="wrap"><header><span class="pill">Management Dashboard · Evidence Driven</span><h1>管理看板</h1><p>{escape(report.thesis)}</p></header><section class="metrics">{metric_cards}</section><section><h2>今日需决策 / 追问</h2><div class="grid">{decisions}</div></section><section><h2>项目状态分布</h2><div class="grid">{portfolio}</div></section><section class="panel"><h2>执行控制台</h2><table><thead><tr><th>优先级</th><th>Owner</th><th>项目</th><th>问题</th><th>关闭标准</th><th>升级路径</th></tr></thead><tbody>{controls}</tbody></table></section><section><h2>组织协作状态</h2><div class="grid compact">{pulse}</div></section><section><h2>关键协作人 / 角色</h2><div class="grid compact">{leaders}</div></section><section><h2>管理追问清单</h2><div class="grid">{questions}</div></section><section><h2>会议治理</h2><div class="grid">{meetings}</div></section></main></body></html>'''


def _portfolio(audit: Dict[str, Any], comprehensive: Dict[str, Any]) -> List[PortfolioProject]:
    source = audit.get("projects") or comprehensive.get("project_rooms") or []
    out: List[PortfolioProject] = []
    for p in source:
        blockers = [x for x in (_text(x) for x in (p.get("blockers") or p.get("risks") or [])[:8]) if not _is_weak_issue(x)][:5]
        actions = [x for x in (_text(x) for x in (p.get("next_actions") or p.get("actions") or p.get("recommended_moves") or [])[:8]) if not _is_weak_issue(x) and not _is_generic_move(x)][:5]
        risk_count = len(blockers)
        action_count = len(actions)
        signal = _management_signal(risk_count, action_count, p.get("state") or p.get("status") or "")
        owners = (p.get("owners") or p.get("people") or [])[:6]
        specific_moves = _specific_next_moves(p.get("name", ""), owners, blockers, actions)
        out.append(PortfolioProject(
            name=p.get("name", ""),
            state=p.get("state") or p.get("status") or "观察中",
            management_signal=signal,
            evidence_count=int(p.get("evidence_count") or 0),
            risk_count=risk_count,
            action_count=action_count,
            owners=owners,
            blockers=blockers,
            next_moves=(specific_moves + [x for x in actions if x not in specific_moves])[:5],
        ))
    return sorted(out, key=lambda x: (-x.risk_count, x.action_count, -x.evidence_count, x.name))[:30]


def _org_pulse(audit: Dict[str, Any], comprehensive: Dict[str, Any], network: Dict[str, Any], ledger: Dict[str, Any], evaluation: Dict[str, Any]) -> List[OrgPulse]:
    project_count = len(audit.get("projects", []) or comprehensive.get("project_rooms", []) or [])
    risks = int(ledger.get("risk_count") or 0)
    open_items = int(ledger.get("open_count") or len(comprehensive.get("follow_ups", []) or []))
    colleagues = len(comprehensive.get("colleague_profiles", []) or [])
    hotspots = len(network.get("risk_hotspots", []) or [])
    score = int(evaluation.get("score") or 0)
    return [
        OrgPulse("项目健康", _status(project_count, risks), max(0, 100 - risks * 2), f"{project_count} 个审计项目中累计 {risks} 个风险事项。", "优先看风险最多且动作最少的项目，要求 owner 给出关闭标准。"),
        OrgPulse("执行闭环", "需关注" if open_items > 30 else "可控", max(0, 100 - open_items), f"当前开放事项/跟进项约 {open_items} 条。", "把高优事项压缩成 3-5 个管理层重点关注的控制项。"),
        OrgPulse("组织负载", "需关注" if colleagues > 30 else "可控", min(100, 50 + colleagues), f"识别到 {colleagues} 个协作对象/同事画像。", "看关键人是否集中承载过多项目和风险。"),
        OrgPulse("风险热点", "需关注" if hotspots else "平稳", max(0, 100 - hotspots * 10), f"关系图中有 {hotspots} 个风险热点。", "对热点项目建立每日闭环节奏。"),
        OrgPulse("数据可信度", "良好" if score >= 85 else "需补采", score, f"本次系统评测 {score} 分。", "补齐日志、单聊、文档正文和稳定 owner 归属。"),
    ]


def _leader_attention(audit: Dict[str, Any], comprehensive: Dict[str, Any], person: Dict[str, Any]) -> List[LeaderAttention]:
    profiles = {p.get("name"): p for p in comprehensive.get("colleague_profiles", []) or [] if p.get("name")}
    loads = audit.get("people_load", []) or []
    out: List[LeaderAttention] = []
    for row in loads:
        name = row.get("name")
        if not name:
            continue
        risks = int(row.get("risks") or 0)
        actions = int(row.get("actions") or 0)
        evidence = int(row.get("evidence") or 0)
        if evidence < 3 and risks == 0 and actions == 0:
            continue
        profile = profiles.get(name, {})
        reason = _attention_reason(evidence, risks, actions)
        projects = row.get("projects") or profile.get("projects") or []
        out.append(LeaderAttention(
            name=name,
            reason=reason,
            load_signal=f"证据 {evidence} / 风险 {risks} / 动作 {actions}",
            projects=projects[:5],
            suggested_ask=_suggested_ask(name, projects, risks, actions),
            evidence=[compact(x, 120) for x in profile.get("evidence", [])[:3]],
        ))
    if not out:
        for p in (person.get("people") or [])[:12]:
            out.append(LeaderAttention(p.get("name", ""), "协作枢纽", f"分数 {p.get('score', 0)}", p.get("projects", [])[:5], _suggested_ask(p.get("name", ""), p.get("projects", []), 0, 0), [compact(x, 120) for x in p.get("evidence", [])[:3]]))
    return sorted(out, key=lambda x: (_risk_number(x.load_signal) * -1, x.name))[:30]


def _execution_controls(comprehensive: Dict[str, Any], ledger: Dict[str, Any], audit: Dict[str, Any]) -> List[ExecutionControl]:
    controls: List[ExecutionControl] = []
    for item in comprehensive.get("follow_ups", []) or []:
        priority = item.get("priority") or "中"
        issue = _clean_text(item.get("task", ""), 160)
        if _is_weak_issue(issue):
            continue
        if priority != "高" and len(controls) > 20:
            continue
        controls.append(ExecutionControl(priority, item.get("owner") or "待识别", item.get("project") or "日常协作", issue, _closure_standard(item), _escalation(item)))
    for p in audit.get("projects", []) or []:
        if p.get("risks") and not p.get("actions"):
            issue = _text(p.get("risks", [{}])[0])
            if not _is_weak_issue(issue):
                controls.append(ExecutionControl("高", "、".join((p.get("people") or ["待识别"])[:3]), p.get("name", ""), issue, "明确 owner、关闭标准、截止时间、验证证据。", "项目 owner 24 小时无动作则升级到负责人/管理层。"))
    return _dedupe_controls(controls)[:80]


def _meeting_governance(meeting: Dict[str, Any], controls: List[ExecutionControl]) -> List[MeetingGovernance]:
    out: List[MeetingGovernance] = []
    for m in meeting.get("meetings", []) or []:
        actions = len(m.get("actions", []) or [])
        decisions = len(m.get("decisions", []) or [])
        risks = len(m.get("risks", []) or [])
        value = f"行动项 {actions} / 决策 {decisions} / 风险 {risks}"
        out.append(MeetingGovernance(
            title=m.get("title") or "未命名会议",
            value=value,
            decision_quality="较好" if decisions else "需补决策",
            follow_up_quality="较好" if actions else "需补行动项",
            management_action="要求会议输出 owner、截止时间和会后待办；无决策会议应减少频率。",
        ))
    if not out and controls:
        out.append(MeetingGovernance("管理例会建议", f"高优控制项 {sum(1 for c in controls if c.priority == '高')} 个", "待建立", "待建立", "围绕高优控制项开短会，只讨论阻塞、owner、关闭时间。"))
    return out[:20]


def _boss_questions(portfolio: List[PortfolioProject], pulse: List[OrgPulse], leaders: List[LeaderAttention], controls: List[ExecutionControl], meetings: List[MeetingGovernance], employee: Dict[str, Any]) -> List[BossQuestion]:
    top_project = portfolio[0] if portfolio else None
    top_leader = leaders[0] if leaders else None
    high_controls = [c for c in controls if c.priority == "高"]
    today_cards = len(employee.get("today_cards", []) or [])
    top_issue = high_controls[0] if high_controls else None
    return [
        BossQuestion(
            f"{top_project.name if top_project else '最高风险项目'} 今天卡在哪里？",
            top_project.blockers[0] if top_project and top_project.blockers else "暂无高风险项目",
            ([f"Owner：{'、'.join(top_project.owners) or '待识别'}", f"证据 {top_project.evidence_count} / 风险 {top_project.risk_count} / 动作 {top_project.action_count}"] if top_project else []),
            (top_project.next_moves[0] if top_project and top_project.next_moves else "补 owner、关闭标准和复盘时间。"),
        ),
        BossQuestion(
            "今天管理层只追哪一个事项？",
            f"{top_issue.project}：{top_issue.issue}" if top_issue else "暂无高优事项",
            ([f"Owner：{top_issue.owner}", f"关闭标准：{top_issue.closure_standard}"] if top_issue else []),
            top_issue.escalation_path if top_issue else "无需升级。",
        ),
        BossQuestion(
            f"{top_leader.name if top_leader else '关键协作人'} 需要什么支持？",
            f"{top_leader.reason}：{top_leader.load_signal}" if top_leader else "暂无明显关键人",
            (top_leader.projects if top_leader else []),
            top_leader.suggested_ask if top_leader else "继续观察。",
        ),
        BossQuestion("哪些会议没有产出 owner/动作？", f"{len([m for m in meetings if '需补' in m.decision_quality or '需补' in m.follow_up_quality])} 个会议需要补齐产出。", [m.title for m in meetings[:4]], "把无决策/无行动项会议改为异步同步或要求会后待办。"),
        BossQuestion("个人侧能否直接行动？", f"个人工作台生成 {today_cards} 张今日卡片。", ["employee_workbench"], "只保留能形成待办、回复、复盘的问题，弱信号不进入管理控制台。"),
        BossQuestion("本次结论可信度够不够？", pulse[-1].finding if pulse else "暂无评测", [pulse[-1].status] if pulse else [], "证据不足的结论不拍板，只作为补采任务。"),
    ]


def _automations() -> List[BossAutomation]:
    return [
        BossAutomation("每日管理早报", "工作日 09:00", "高风险项目、关键人负载、今日 3 个控制项", "帮助管理层决定今天重点关注什么", "只读生成，默认不发送"),
        BossAutomation("项目红黄绿灯", "每次 full-suite 后", "项目状态、风险、动作缺口、owner 缺口", "快速识别项目组合健康", "证据不足时标注不确定"),
        BossAutomation("24 小时风险未闭环升级", "高风险无动作超过 24h", "建议升级对象、话术、关闭标准", "避免风险在群聊里沉没", "确认后才 DING/建待办"),
        BossAutomation("会议产出审计", "会议结束后", "是否有决策、行动项、owner、截止时间", "提高会议 ROI", "只审计工作输出"),
        BossAutomation("周五组织复盘", "每周五 17:00", "重复风险、瓶颈人、流程缺口、下周管理动作", "形成管理节奏", "不做个人隐私画像"),
        BossAutomation("人才/负载观察", "每周", "关键人负载、跨项目协作、风险承载", "发现授权/增援需求", "仅做工作协作信号"),
    ]


def _talk_track(portfolio: List[PortfolioProject], pulse: List[OrgPulse], leaders: List[LeaderAttention], controls: List[ExecutionControl], evaluation: Dict[str, Any]) -> List[str]:
    return [
        f"管理视角不看更多聊天，而是把 {len(portfolio)} 个项目、{len(controls)} 个执行控制项和 {len(leaders)} 个关键协作对象压缩成可决策面板。",
        f"当前最需要管理关注的是：{portfolio[0].name + ' - ' + portfolio[0].management_signal if portfolio else '暂无高风险项目'}。",
        f"组织脉搏显示：{'; '.join(p.dimension + ':' + p.status for p in pulse[:4])}。",
        f"系统评测 {evaluation.get('score', 0)} 分；后续要补齐日志、单聊、文档正文和 owner 归属，让管理判断更稳。",
    ]


def _management_signal(risk_count: int, action_count: int, state: str) -> str:
    if risk_count >= 3 and action_count == 0:
        return "红灯：风险密集但动作不足"
    if risk_count and action_count:
        return "黄灯：有风险但正在推进"
    if "风险" in state and not action_count:
        return "红灯：风险闭环不足"
    if action_count:
        return "绿灯：有推进动作"
    return "灰灯：证据不足，需补上下文"


def _status(project_count: int, risks: int) -> str:
    if risks >= max(5, project_count * 2):
        return "需关注"
    if risks:
        return "可控但需跟进"
    return "平稳"


def _attention_reason(evidence: int, risks: int, actions: int) -> str:
    if risks >= 3:
        return "风险信号集中"
    if actions >= 3:
        return "推进动作集中"
    if evidence >= 20:
        return "协作负载高"
    return "近期协作相关"


def _suggested_ask(name: str, projects: List[str], risks: int, actions: int) -> str:
    target = "、".join(projects[:2]) or "相关项目"
    if risks:
        return f"请 {name} 明确 {target} 的风险影响、owner、关闭时间和需要的支持。"
    if actions:
        return f"请 {name} 汇报 {target} 下一步动作是否需要资源/授权。"
    return f"请 {name} 补充 {target} 当前状态和阻塞点。"


def _specific_next_moves(project: str, owners: List[str], blockers: List[str], actions: List[str]) -> List[str]:
    owner = "、".join([x for x in owners if "Robot" not in x][:3]) or "项目 owner"
    text = " ".join(blockers[:3] + actions[:2])
    moves: List[str] = []
    if "WMS" in project or "推荐错误告警" in text or "22048" in text:
        moves.append(f"请 {owner} 确认 22048 推荐错误告警是否影响线上推荐结果，给出修复时间和验证日志。")
    if "海外仓" in project or "双跑" in text or "一致率" in text:
        moves.append(f"请 {owner} 明确双跑报告差异项、当前一致率、下周一发版/切新条件和回滚方案。")
    if "HMS" in project or "回归" in text or "发生产" in text:
        moves.append(f"请 {owner} 明确回归责任人、发生产前置条件和失败回滚标准。")
    if "Agent" in project or "Skill" in project or "MCP" in text or "生产报错" in text:
        moves.append(f"请 {owner} 给出生产报错复现路径、影响范围、修复 owner 和上线验证证据。")
    if not moves and blockers:
        moves.append(f"请 {owner} 针对首个阻塞项给出 owner、截止时间和验证证据：{blockers[0]}")
    return moves[:3]


def _closure_standard(item: Dict[str, Any]) -> str:
    project = item.get("project") or "该事项"
    return f"{project} 有明确 owner、截止时间、处理结果和可验证证据。"


def _escalation(item: Dict[str, Any]) -> str:
    owner = item.get("owner") or "负责人"
    return f"{owner} 当天未响应则升级到项目负责人；高风险需进入次日早报。"


def _dedupe_controls(items: List[ExecutionControl]) -> List[ExecutionControl]:
    seen = set()
    out = []
    for item in items:
        key = (item.priority, item.owner, item.project, item.issue[:80])
        if item.issue and key not in seen:
            seen.add(key)
            out.append(item)
    return sorted(out, key=lambda x: (0 if x.priority == "高" else 1, x.project, x.owner))


def _risk_number(load_signal: str) -> int:
    import re
    nums = [int(x) for x in re.findall(r"\d+", load_signal or "")]
    return sum(nums)


def _text(item: Any) -> str:
    if isinstance(item, dict):
        return _clean_text(item.get("text") or item.get("summary") or item.get("title") or json.dumps(item, ensure_ascii=False), 180)
    return _clean_text(item, 180)


def _clean_text(value: Any, limit: int = 180) -> str:
    import re
    text = compact(value, limit * 2)
    text = re.sub(r"\[图片消息\]\(mediaId=[^)]+\)", "图片证据", text)
    text = re.sub(r"mediaId=[^\s)]+", "图片证据", text)
    text = re.sub(r"fileId\s*:\s*\S+", "文件证据", text)
    text = re.sub(r"<[^>]+>", "", text)
    text = text.replace("###", " ").replace("####", " ").replace("**", "")
    text = text.replace("注意：如需下载使用dws drive download命令下载", "")
    text = re.sub(r"\s+", " ", text).strip()
    return compact(text, limit)


def _is_weak_issue(text: str) -> bool:
    value = (text or "").strip()
    if not value:
        return True
    weak = {"有问题吗", "你们有这个问题吗", "我猜gpt都有问题", "可以", "好的", "收到", "ok"}
    if value in weak:
        return True
    strong_words = ("报错", "告警", "风险", "阻塞", "延期", "上线", "发版", "测试", "不一致", "失败", "异常", "迁移", "权限", "生产")
    if len(value) < 12 and not any(w in value for w in strong_words):
        return True
    if value.endswith("吗") and not any(w in value for w in strong_words):
        return True
    return False


def _is_generic_move(text: str) -> bool:
    value = (text or "").strip()
    generic_patterns = (
        "把风险逐条补 owner",
        "把动作项从聊天里抽到待办账本",
        "把已形成的结论沉淀到项目文档",
        "回看 ",
        "补齐遗漏证据",
        "优先找 ",
    )
    return any(pattern in value for pattern in generic_patterns)


def _question_card(x: BossQuestion) -> str:
    return f'''<article class="card"><h3>{escape(x.question)}</h3><p>{escape(x.answer)}</p><h4>证据</h4><ul>{_list(x.evidence)}</ul><h4>管理动作</h4><p>{escape(x.next_move)}</p></article>'''


def _pulse_card(x: OrgPulse) -> str:
    return f'''<article class="card pulse"><div class="score"><b>{x.score}</b><span>{escape(x.status)}</span></div><h3>{escape(x.dimension)}</h3><p>{escape(x.finding)}</p><h4>动作</h4><p>{escape(x.management_action)}</p></article>'''


def _portfolio_card(x: PortfolioProject) -> str:
    return f'''<article class="card project"><span class="signal">{escape(x.management_signal)}</span><h3>{escape(x.name)}</h3><p>{escape(x.state)} · 证据 {x.evidence_count} · 风险 {x.risk_count} · 动作 {x.action_count}</p><h4>Owner</h4><p>{escape('、'.join(x.owners) or '待识别')}</p><h4>阻塞</h4><ul>{_list(x.blockers)}</ul><h4>下一步</h4><ul>{_list(x.next_moves)}</ul></article>'''


def _leader_card(x: LeaderAttention) -> str:
    projects = "、".join(clean_business_text(p, 50) for p in x.projects[:4] if not is_weak_business_signal(p)) or "暂无项目"
    return f'''<article class="card"><h3>{escape(x.name)}</h3><p>{escape(clean_business_text(x.reason, 80))} · {escape(clean_business_text(x.load_signal, 80))}</p><p class="muted">{escape(projects)}</p><h4>建议追问</h4><p>{escape(clean_business_text(x.suggested_ask, 140))}</p></article>'''


def _control_row(x: ExecutionControl) -> str:
    cls = " class='high'" if x.priority == "高" else ""
    return f"<tr{cls}><td>{escape(x.priority)}</td><td>{escape(x.owner)}</td><td>{escape(x.project)}</td><td>{escape(_clean_text(x.issue, 140))}</td><td>{escape(clean_business_text(x.closure_standard, 140))}</td><td>{escape(clean_business_text(x.escalation_path, 140))}</td></tr>"


def _meeting_card(x: MeetingGovernance) -> str:
    return f'''<article class="card"><h3>{escape(x.title)}</h3><p>{escape(x.value)}</p><p>决策：{escape(x.decision_quality)} / 跟进：{escape(x.follow_up_quality)}</p><h4>管理动作</h4><p>{escape(x.management_action)}</p></article>'''


def _automation_card(x: BossAutomation) -> str:
    return f'''<article class="card"><h3>{escape(x.title)}</h3><p><b>节奏：</b>{escape(x.cadence)}</p><p><b>输出：</b>{escape(x.output)}</p><p><b>价值：</b>{escape(x.decision_value)}</p><p class="muted">{escape(x.safety)}</p></article>'''


def _decision_items(report: BossWorkbenchReport) -> List[Dict[str, str]]:
    items: List[Dict[str, str]] = []
    for project in report.portfolio[:4]:
        blocker = project.blockers[0] if project.blockers else "证据不足，需补项目状态"
        owner = "、".join(project.owners[:3]) or "待识别"
        move = project.next_moves[0] if project.next_moves else "补 owner、关闭时间和验证证据"
        items.append({
            "title": project.name,
            "status": project.management_signal,
            "problem": blocker,
            "owner": owner,
            "action": move,
            "evidence": f"证据 {project.evidence_count} / 风险 {project.risk_count} / 动作 {project.action_count}",
        })
    for control in report.execution_controls[:4]:
        if any(x["problem"] == control.issue for x in items):
            continue
        items.append({
            "title": control.project,
            "status": control.priority,
            "problem": control.issue,
            "owner": control.owner,
            "action": control.closure_standard,
            "evidence": control.escalation_path,
        })
    return items[:6]


def _decision_card(x: Dict[str, str]) -> str:
    return f'''<article class="card decision"><span class="signal">{escape(x.get("status", ""))}</span><h3>{escape(x.get("title", ""))}</h3><p>{escape(x.get("problem", ""))}</p><h4>Owner</h4><p>{escape(x.get("owner", ""))}</p><h4>今天动作</h4><p>{escape(x.get("action", ""))}</p><h4>依据</h4><p class="muted">{escape(x.get("evidence", ""))}</p></article>'''


def _list(items: List[str]) -> str:
    cleaned = []
    for x in items:
        text = _clean_text(x, 160)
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
:root{--ink:#10221d;--muted:#62756d;--paper:#f5ead5;--card:#fffaf0;--green:#255d4e;--amber:#b76f16;--red:#96351f;--blue:#284f73;--shadow:0 24px 80px rgba(54,39,14,.14)}*{box-sizing:border-box}body{margin:0;font-family:'Avenir Next','PingFang SC',sans-serif;color:var(--ink);background:linear-gradient(140deg,#f9f0dc,#e2ccaa 58%,#d8e3d4)}body:before{content:"";position:fixed;inset:0;background:radial-gradient(circle at 8% 6%,rgba(183,111,22,.24),transparent 30rem),radial-gradient(circle at 92% 18%,rgba(37,93,78,.22),transparent 32rem),repeating-linear-gradient(90deg,rgba(16,34,29,.03) 0 1px,transparent 1px 88px);pointer-events:none}.wrap{position:relative;width:min(1380px,calc(100% - 34px));margin:auto;padding:60px 0 72px}.pill{display:inline-flex;border-radius:999px;border:1px solid rgba(183,111,22,.35);background:rgba(255,226,166,.5);padding:8px 12px;font-size:12px;font-weight:900;color:#70410d}h1,h2,h3,h4{margin:0}h1{font-family:'Songti SC',serif;font-size:clamp(54px,8vw,108px);line-height:.88;letter-spacing:-.075em;margin:14px 0 20px}header p{max-width:980px;color:var(--muted);font-size:20px;line-height:1.75}section{margin:26px 0}.metrics{display:grid;grid-template-columns:repeat(6,1fr);gap:12px}.metric,.panel,.card{background:rgba(255,250,240,.88);border:1px solid rgba(16,34,29,.1);border-radius:30px;box-shadow:var(--shadow);padding:21px}.metric b{display:block;font-family:'Songti SC',serif;font-size:44px;color:var(--green);line-height:.95}.metric span{font-size:13px;font-weight:900;color:var(--muted)}.two{display:grid;grid-template-columns:1fr 1fr;gap:16px}.grid{display:grid;grid-template-columns:repeat(2,1fr);gap:16px}.grid.compact{grid-template-columns:repeat(3,1fr)}h2{font-family:'Songti SC',serif;font-size:clamp(30px,4vw,54px);letter-spacing:-.05em;margin-bottom:16px}h3{font-size:22px;margin-bottom:8px}h4{font-size:12px;color:var(--amber);letter-spacing:.1em;text-transform:uppercase;margin-top:14px}.signal{display:inline-flex;border-radius:999px;background:rgba(150,53,31,.09);color:var(--red);padding:6px 10px;font-size:12px;font-weight:900;margin-bottom:10px}.score{display:flex;align-items:end;gap:8px;margin-bottom:12px}.score b{font-family:'Songti SC',serif;font-size:46px;color:var(--green);line-height:.9}.score span{color:var(--muted);font-weight:900}p,li,td{color:var(--muted);line-height:1.65}ul,ol{padding-left:20px}table{width:100%;border-collapse:collapse;background:rgba(255,250,240,.72);border-radius:22px;overflow:hidden}th,td{text-align:left;padding:12px;border-bottom:1px solid rgba(16,34,29,.08);vertical-align:top}th{background:rgba(37,93,78,.08);color:var(--green);font-size:12px;letter-spacing:.08em;text-transform:uppercase}.high td{color:var(--red);font-weight:800}.muted,.empty{color:var(--muted)}@media(max-width:1120px){.metrics{grid-template-columns:repeat(3,1fr)}.grid.compact{grid-template-columns:repeat(2,1fr)}}@media(max-width:820px){.two,.grid,.grid.compact{grid-template-columns:1fr}.metrics{grid-template-columns:repeat(2,1fr)}}@media(max-width:560px){.metrics{grid-template-columns:1fr}th,td{font-size:12px;padding:9px}}
"""
