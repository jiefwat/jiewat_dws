import json
from dataclasses import dataclass, field
from html import escape
from pathlib import Path
from typing import Any, Dict, List

from .report_io import write_json_html
from .signals import clean_business_text, compact, concrete_next_step, is_generic_recommendation, is_weak_business_signal, load_json


@dataclass
class ExecutiveConclusion:
    title: str
    conclusion: str
    why: str
    implication: str
    next_action: str
    evidence: List[str] = field(default_factory=list)


@dataclass
class StorylineStep:
    title: str
    statement: str
    evidence: List[str] = field(default_factory=list)


@dataclass
class ProgressNarrative:
    project: str
    stage: str
    progress: str
    cause_effect: str
    blocker: str
    next_milestone: str
    owner_hint: str
    evidence_count: int


@dataclass
class DecisionPoint:
    priority: str
    decision: str
    rationale: str
    owner: str
    due_hint: str


@dataclass
class NarrativeSummaryReport:
    run_dir: str
    headline: str
    one_sentence: str
    board_conclusion: str
    top_conclusions: List[ExecutiveConclusion]
    storyline: List[StorylineStep]
    progress: List[ProgressNarrative]
    decision_points: List[DecisionPoint]
    open_questions: List[str]
    data_confidence: str


def build_narrative_summary(run_dir: Path) -> NarrativeSummaryReport:
    run_dir = Path(run_dir)
    reports = run_dir / "reports"
    audit = load_json(reports / "professional_audit.json")
    boss = load_json(reports / "boss_workbench.json")
    comprehensive = load_json(reports / "comprehensive_assistant.json")
    employee = load_json(reports / "employee_workbench.json")
    ledger = load_json(reports / "action_ledger.json")
    evaluation = load_json(reports / "run_evaluation.json")
    network = load_json(reports / "entity_network.json")

    projects = audit.get("projects", []) or comprehensive.get("project_rooms", []) or []
    risk_count = int(ledger.get("risk_count") or 0)
    open_count = int(ledger.get("open_count") or len(comprehensive.get("follow_ups", []) or []))
    high_controls = len([x for x in boss.get("execution_controls", []) or [] if x.get("priority") == "高"])
    top_project = _top_project(projects)
    no_action_projects = [p for p in projects if p.get("risks") and not p.get("actions") and not p.get("next_actions")]
    evidence_total = len(audit.get("evidence_table", [])) or sum(int(p.get("evidence_count") or 0) for p in projects)
    score = int(evaluation.get("score") or 0)

    headline = _headline(projects, risk_count, open_count, top_project)
    one_sentence = f"本周主线不是消息多少，而是 {len(projects)} 个项目里已有 {risk_count} 个风险事项、{open_count} 个开放事项；管理上要先把 {top_project.get('name', '核心项目') if top_project else '核心项目'} 的影响范围、责任人、关闭证据和复盘时间讲清。"
    board_conclusion = _board_conclusion(top_project, risk_count, high_controls, score)
    conclusions = _conclusions(audit, boss, comprehensive, ledger, network, evaluation, projects)
    storyline = _storyline(audit, boss, comprehensive, employee, risk_count, open_count)
    progress = _progress(projects, boss, ledger)
    decisions = _decision_points(boss, progress, high_controls)
    questions = _open_questions(progress, comprehensive, audit)
    confidence = _confidence(score, evidence_total, audit, comprehensive)
    return NarrativeSummaryReport(str(run_dir), headline, one_sentence, board_conclusion, conclusions, storyline, progress, decisions, questions, confidence)


def write_narrative_summary_outputs(report: NarrativeSummaryReport, out_dir: Path):
    return write_json_html(out_dir, "narrative_summary", report, render_narrative_summary_html(report))


def render_narrative_summary_html(report: NarrativeSummaryReport) -> str:
    conclusions = "".join(_conclusion_card(x) for x in report.top_conclusions)
    storyline = "".join(_story_step(x, i + 1) for i, x in enumerate(report.storyline))
    progress = "".join(_progress_card(x) for x in report.progress)
    decisions = "".join(_decision_row(x) for x in report.decision_points) or _row_empty(5)
    questions = _list(report.open_questions)
    return f'''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>DingMemo 结论总览</title><style>{_css()}</style></head><body><main class="wrap"><header><span class="pill">Narrative Summary · Conclusion First</span><h1>先讲结论</h1><p>{escape(report.headline)}</p></header><section class="hero"><div><h2>一句话结论</h2><p>{escape(report.one_sentence)}</p><h2>给管理层/汇报对象的结论</h2><p>{escape(report.board_conclusion)}</p></div><aside><h3>可信度</h3><p>{escape(report.data_confidence)}</p><code>{escape(report.run_dir)}</code></aside></section><section><h2>5 个关键判断</h2><div class="grid">{conclusions}</div></section><section><h2>前因后果</h2><div class="storyline">{storyline}</div></section><section><h2>项目进度情况</h2><div class="grid">{progress}</div></section><section class="panel"><h2>需要决策/推进的事项</h2><table><thead><tr><th>优先级</th><th>决策</th><th>理由</th><th>Owner</th><th>时间建议</th></tr></thead><tbody>{decisions}</tbody></table></section><section class="panel"><h2>仍需追问</h2><ul>{questions}</ul></section></main></body></html>'''


def _headline(projects: List[Dict[str, Any]], risk_count: int, open_count: int, top_project: Dict[str, Any]) -> str:
    name = top_project.get("name", "核心项目") if top_project else "核心项目"
    return f"本周工作主线已经清楚：{len(projects)} 个项目进入审计视野，风险事项 {risk_count} 个、开放事项 {open_count} 个；最需要优先收敛的是 {name} 及其相关风险闭环。"


def _board_conclusion(top_project: Dict[str, Any], risk_count: int, high_controls: int, score: int) -> str:
    name = top_project.get("name", "核心项目") if top_project else "核心项目"
    return f"可以汇报为：当前要先盯住 {name}，把 {risk_count} 个风险事项和 {high_controls} 个高优控制项逐项落到 owner、截止时间、验证证据；本次数据可信度约 {score}/100，可支持日常管理追问，但关键决策仍需补充日志、单聊和文档正文佐证。"


def _conclusions(audit, boss, comprehensive, ledger, network, evaluation, projects) -> List[ExecutiveConclusion]:
    findings = audit.get("executive_findings", []) or []
    top_project = _top_project(projects)
    top_name = top_project.get("name", "核心项目") if top_project else "核心项目"
    top_risks = len(top_project.get("risks", []) or top_project.get("blockers", []) or []) if top_project else 0
    top_actions = len(top_project.get("actions", []) or top_project.get("next_actions", []) or []) if top_project else 0
    risk_count = int(ledger.get("risk_count") or 0)
    open_count = int(ledger.get("open_count") or len(comprehensive.get("follow_ups", []) or []))
    hotspots = len(network.get("risk_hotspots", []) or [])
    colleagues = len(comprehensive.get("colleague_profiles", []) or [])
    score = int(evaluation.get("score") or 0)
    controls = len(boss.get("execution_controls", []) or [])
    return [
        ExecutiveConclusion("结论 1：风险已经成片出现", findings[0] if findings else f"{len(projects)} 个项目出现风险信号。", f"任务账本中有 {risk_count} 个风险事项，关系图中有 {hotspots} 个风险热点。", "这说明风险不是单条消息噪声，而是项目组合层面的治理问题。", "按项目建立 owner、关闭标准、截止时间和复盘时间。", [f"risk_count={risk_count}", f"risk_hotspots={hotspots}"]),
        ExecutiveConclusion("结论 2：重点项目需要从同步转向闭环", f"{top_name} 是当前最需要讲清进度和闭环的项目。", f"该项目风险 {top_risks} 条、动作 {top_actions} 条，证据量 {top_project.get('evidence_count', 0) if top_project else 0}。", "有证据不等于有进展；有讨论不等于已闭环。", f"围绕 {top_name} 输出一页项目状态：进展、阻塞、owner、下一里程碑。", [top_name]),
        ExecutiveConclusion("结论 3：执行压力大于信息获取压力", f"当前开放事项约 {open_count} 条，管理看板识别 {controls} 个执行控制项。", "今日卡片和聚焦收件箱已经暴露出需要当天确认的高优事项。", "下一步重点不是继续浏览消息，而是把高优事项变成可验收动作。", "按高优动作逐个追问当前状态、阻塞点、预计关闭时间和验证证据。", [f"open_count={open_count}", f"controls={controls}"]),
        ExecutiveConclusion("结论 4：协作依赖关键人和群聊上下文", f"识别到 {colleagues} 个协作对象/同事画像。", findings[3] if len(findings) > 3 else "大量证据来自群聊上下文。", "如果只停留在群聊，项目记忆、责任归属和关键结论会继续丢失。", "把关键群聊结论沉淀为项目状态单、待办草稿和下次会议追问。", [f"colleagues={colleagues}"]),
        ExecutiveConclusion("结论 5：数据可支持追问，但不能替代验收", f"当前评测 {score}/100。", "审计证据、关系图、工作台和控制台能说明风险在哪里，但关闭与否必须看验证日志、发布记录或会议结论。", "管理动作要从‘看到风险’进入‘确认是否关闭’。", f"优先让 {top_name} 输出可验收证据：影响范围、处理记录、验证结果和剩余风险。", [f"score={score}"]),
    ]


def _storyline(audit, boss, comprehensive, employee, risk_count: int, open_count: int) -> List[StorylineStep]:
    project_count = len(audit.get("projects", []) or comprehensive.get("project_rooms", []) or [])
    cards = len(employee.get("today_cards", []) or [])
    focus = len(employee.get("focus_inbox", []) or [])
    controls = len(boss.get("execution_controls", []) or [])
    logs = len(comprehensive.get("work_logs", []) or [])
    return [
        StorylineStep("前因：工作痕迹分散", "聊天、会议、文档、待办、日志/同步信号分散在不同渠道里，项目进展难以自然形成一条主线。", [f"同步信号 {logs} 条"]),
        StorylineStep("识别：先把证据归到项目/人/事项", f"系统把证据归入 {project_count} 个强审计项目，并生成同事画像、项目进展卡和事项账本。", [f"项目 {project_count} 个"]),
        StorylineStep("发现：风险和开放事项过多", f"风险事项 {risk_count} 个、开放事项 {open_count} 个，说明问题不只是信息整理，而是执行闭环。", [f"风险 {risk_count}", f"开放 {open_count}"]),
        StorylineStep("转化：形成今日行动", f"员工侧生成 {cards} 张今日卡片、{focus} 条聚焦事项，把碎片消息变成可处理队列。", ["employee_workbench"]),
        StorylineStep("管理：压成执行控制项", f"管理看板生成 {controls} 个执行控制项，把项目风险压缩为 owner、关闭标准和升级路径。", ["boss_workbench"]),
        StorylineStep("结论：按证据推进闭环", "每个高优事项都要补齐当前状态、影响范围、预计关闭时间和可验收证据；没有证据的结论只作为追问线索。", ["evidence_first"]),
    ]


def _progress(projects: List[Dict[str, Any]], boss: Dict[str, Any], ledger: Dict[str, Any]) -> List[ProgressNarrative]:
    portfolio = {p.get("name"): p for p in boss.get("portfolio", []) or []}
    out: List[ProgressNarrative] = []
    for p in projects[:8]:
        name = p.get("name", "未命名项目")
        risks = p.get("risks") or p.get("blockers") or []
        actions = p.get("actions") or p.get("next_actions") or []
        decisions = p.get("decisions") or []
        stage = _stage(risks, actions, decisions, p.get("status") or p.get("state") or "")
        owner = "、".join((p.get("people") or p.get("owners") or portfolio.get(name, {}).get("owners") or ["待识别"])[:4])
        blocker = _text(risks[0]) if risks else "暂无明确阻塞，需继续观察证据。"
        if is_weak_business_signal(blocker):
            continue
        next_milestone = _text((p.get("recommended_moves") or actions or portfolio.get(name, {}).get("next_moves") or [concrete_next_step(name)])[0])
        if is_generic_recommendation(next_milestone):
            next_milestone = concrete_next_step(name, next_milestone)
        progress = f"{name} 当前处于“{stage}”：证据 {p.get('evidence_count', 0)} 条，风险 {len(risks)} 条，动作 {len(actions)} 条，决策 {len(decisions)} 条。"
        cause = _cause_effect(name, risks, actions, p.get("channels") or p.get("sources") or [])
        out.append(ProgressNarrative(name, stage, progress, cause, blocker, next_milestone, owner, int(p.get("evidence_count") or 0)))
    return sorted(out, key=lambda x: (-x.evidence_count, x.project))


def _decision_points(boss: Dict[str, Any], progress: List[ProgressNarrative], high_controls: int) -> List[DecisionPoint]:
    out: List[DecisionPoint] = []
    for c in (boss.get("execution_controls", []) or [])[:8]:
        out.append(DecisionPoint(c.get("priority", "中"), f"推进 {c.get('project', '相关项目')} 的闭环", compact(c.get("issue", ""), 120), c.get("owner", "待识别"), "24 小时内给出状态/关闭时间" if c.get("priority") == "高" else "本周内确认"))
    for p in progress[:4]:
        if p.stage in {"风险暴露但闭环不足", "风险密集，需要管理介入"}:
            out.append(DecisionPoint("高", f"为 {p.project} 指定闭环 owner", p.blocker, p.owner_hint, "今天"))
    return _dedupe_decisions(out)[:12]


def _open_questions(progress: List[ProgressNarrative], comprehensive: Dict[str, Any], audit: Dict[str, Any]) -> List[str]:
    questions = []
    for p in progress[:6]:
        questions.append(f"{p.project} 的 owner 是否明确？关闭标准和下一次复盘时间是什么？")
        if "风险" in p.stage:
            questions.append(f"{p.project} 的风险影响范围是否已经量化？")
    questions.extend(comprehensive.get("coverage_gaps", []) or audit.get("data_gaps", []))
    return _unique(questions)[:12]


def _confidence(score: int, evidence_total: int, audit: Dict[str, Any], comprehensive: Dict[str, Any]) -> str:
    gaps = len((audit.get("data_gaps", []) or []) + (comprehensive.get("coverage_gaps", []) or []))
    if score >= 85 and evidence_total >= 100:
        return f"较高：评测 {score}/100，纳入证据约 {evidence_total} 条；仍有 {gaps} 个数据缺口，适合支持日常管理追问，但关键结论要回到原始证据确认。"
    return f"中等：评测 {score}/100，证据约 {evidence_total} 条；需要补采日志、单聊、文档正文后再做强管理判断。"


def _top_project(projects: List[Dict[str, Any]]) -> Dict[str, Any]:
    if not projects:
        return {}
    return sorted(projects, key=lambda p: (-len(p.get("risks", []) or p.get("blockers", []) or []), -int(p.get("evidence_count") or 0), p.get("name", "")))[0]


def _stage(risks: List[Any], actions: List[Any], decisions: List[Any], status: str) -> str:
    if len(risks) >= 5 and not actions:
        return "风险密集，需要管理介入"
    if risks and not actions:
        return "风险暴露但闭环不足"
    if risks and actions:
        return "有风险且有人推进"
    if decisions and actions:
        return "已有决策并推进"
    if actions:
        return "推进中"
    return status or "观察中"


def _cause_effect(name: str, risks: List[Any], actions: List[Any], channels: List[str]) -> str:
    if risks and not actions:
        return f"前因是 {name} 出现风险信号；后果是目前缺少动作证据，容易在群聊里持续滚动，必须补责任闭环。"
    if risks and actions:
        return f"前因是风险已经暴露；当前已有推进动作，后续要验证动作是否真正关闭风险，而不只是同步。"
    if channels:
        return f"进展主要沉淀在 {'、'.join(channels[:3])}，后果是上下文依赖渠道，需要同步到项目进展卡。"
    return "当前证据较少，暂不能形成强因果判断，需要继续补采。"


def _dedupe_decisions(items: List[DecisionPoint]) -> List[DecisionPoint]:
    seen = set()
    out = []
    for item in items:
        key = (item.priority, item.decision, item.owner)
        if key not in seen:
            seen.add(key)
            out.append(item)
    return out


def _unique(items: List[str]) -> List[str]:
    out = []
    for item in items:
        value = compact(item, 180)
        if value and value not in out:
            out.append(value)
    return out


def _text(item: Any) -> str:
    if isinstance(item, dict):
        return clean_business_text(item.get("text") or item.get("summary") or item.get("title") or json.dumps(item, ensure_ascii=False), 150)
    return clean_business_text(item, 150)


def _conclusion_card(x: ExecutiveConclusion) -> str:
    return f'''<article class="card"><h3>{escape(x.title)}</h3><p class="conclusion">{escape(x.conclusion)}</p><h4>为什么</h4><p>{escape(x.why)}</p><h4>意味着什么</h4><p>{escape(x.implication)}</p><h4>下一步</h4><p>{escape(x.next_action)}</p><div class="chips">{''.join(f'<span>{escape(e)}</span>' for e in x.evidence[:4])}</div></article>'''


def _story_step(x: StorylineStep, index: int) -> str:
    return f'''<article class="step"><b>{index}</b><div><h3>{escape(x.title)}</h3><p>{escape(x.statement)}</p><div class="chips">{''.join(f'<span>{escape(e)}</span>' for e in x.evidence[:3])}</div></div></article>'''


def _progress_card(x: ProgressNarrative) -> str:
    return f'''<article class="card project"><span class="stage">{escape(x.stage)}</span><h3>{escape(x.project)}</h3><p>{escape(x.progress)}</p><h4>前因后果</h4><p>{escape(x.cause_effect)}</p><h4>当前阻塞</h4><p>{escape(x.blocker)}</p><h4>下一里程碑</h4><p>{escape(x.next_milestone)}</p><h4>Owner 线索</h4><p>{escape(x.owner_hint)}</p></article>'''


def _decision_row(x: DecisionPoint) -> str:
    cls = " class='high'" if x.priority == "高" else ""
    return f"<tr{cls}><td>{escape(x.priority)}</td><td>{escape(x.decision)}</td><td>{escape(x.rationale)}</td><td>{escape(x.owner)}</td><td>{escape(x.due_hint)}</td></tr>"


def _list(items: List[str]) -> str:
    return "".join(f"<li>{escape(compact(x, 180))}</li>" for x in items) or "<li>暂无</li>"


def _row_empty(cols: int) -> str:
    return f"<tr><td colspan='{cols}'>暂无数据</td></tr>"


def _css() -> str:
    return """
:root{--ink:#10221d;--muted:#60736a;--paper:#f7ecd8;--card:#fffaf0;--green:#255d4e;--amber:#b76f16;--red:#96351f;--shadow:0 24px 80px rgba(54,39,14,.14)}*{box-sizing:border-box}body{margin:0;font-family:'Avenir Next','PingFang SC',sans-serif;color:var(--ink);background:linear-gradient(140deg,#fbf3e2,#e5cfaa 58%,#dbe8da)}body:before{content:"";position:fixed;inset:0;background:radial-gradient(circle at 8% 6%,rgba(183,111,22,.22),transparent 30rem),radial-gradient(circle at 92% 16%,rgba(37,93,78,.22),transparent 32rem),repeating-linear-gradient(90deg,rgba(16,34,29,.03) 0 1px,transparent 1px 88px);pointer-events:none}.wrap{position:relative;width:min(1360px,calc(100% - 34px));margin:auto;padding:62px 0 72px}.pill{display:inline-flex;border-radius:999px;border:1px solid rgba(183,111,22,.35);background:rgba(255,226,166,.5);padding:8px 12px;font-size:12px;font-weight:900;color:#70410d}h1,h2,h3,h4{margin:0}h1{font-family:'Songti SC',serif;font-size:clamp(54px,8vw,108px);line-height:.88;letter-spacing:-.075em;margin:14px 0 20px}header p{max-width:980px;color:var(--muted);font-size:21px;line-height:1.75}section{margin:28px 0}.hero{display:grid;grid-template-columns:1.4fr .6fr;gap:16px}.hero>div,.hero aside,.panel,.card,.step{background:rgba(255,250,240,.9);border:1px solid rgba(16,34,29,.1);border-radius:30px;box-shadow:var(--shadow);padding:22px}.grid{display:grid;grid-template-columns:repeat(2,1fr);gap:16px}.storyline{display:grid;gap:12px}.step{display:grid;grid-template-columns:54px 1fr;gap:14px;align-items:start}.step b{display:grid;place-items:center;width:42px;height:42px;border-radius:999px;background:var(--green);color:white}.chips{display:flex;flex-wrap:wrap;gap:8px;margin-top:12px}.chips span,.stage{display:inline-flex;border-radius:999px;background:rgba(37,93,78,.1);color:var(--green);padding:6px 9px;font-size:12px;font-weight:900}.stage{margin-bottom:10px}.conclusion{font-size:18px;color:var(--ink);font-weight:900}h2{font-family:'Songti SC',serif;font-size:clamp(31px,4vw,54px);letter-spacing:-.05em;margin-bottom:16px}h3{font-size:22px;margin-bottom:8px}h4{font-size:12px;color:var(--amber);letter-spacing:.1em;text-transform:uppercase;margin-top:14px}p,li,td{color:var(--muted);line-height:1.65}table{width:100%;border-collapse:collapse;background:rgba(255,250,240,.72);border-radius:22px;overflow:hidden}th,td{text-align:left;padding:12px;border-bottom:1px solid rgba(16,34,29,.08);vertical-align:top}th{background:rgba(37,93,78,.08);color:var(--green);font-size:12px;letter-spacing:.08em;text-transform:uppercase}.high td{color:var(--red);font-weight:800}code{display:block;background:rgba(16,34,29,.06);padding:12px;border-radius:16px;color:var(--green);word-break:break-all}@media(max-width:880px){.hero,.grid{grid-template-columns:1fr}.step{grid-template-columns:1fr}}
"""
