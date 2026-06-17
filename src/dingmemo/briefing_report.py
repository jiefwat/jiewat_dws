import json
from dataclasses import dataclass, field
from html import escape
from pathlib import Path
from typing import Any, Dict, List

from .report_io import write_json_html
from .signals import clean_business_text, concrete_next_step, is_generic_recommendation, is_weak_business_signal


@dataclass
class BriefingReport:
    run_dir: str
    title: str
    metrics: Dict[str, Any]
    source_reports: Dict[str, bool]
    executive_findings: List[str] = field(default_factory=list)
    talk_track: List[str] = field(default_factory=list)
    reports: Dict[str, Any] = field(default_factory=dict)
    links: List[Dict[str, str]] = field(default_factory=list)


def build_briefing_report(run_dir: Path) -> BriefingReport:
    run_dir = Path(run_dir)
    reports_dir = run_dir / "reports"
    reports = {
        "executive_dashboard": _load(reports_dir / "executive_dashboard.json"),
        "professional_audit": _load(reports_dir / "professional_audit.json"),
        "project_entities": _load(reports_dir / "project_entities.json"),
        "person_graph": _load(reports_dir / "person_graph.json"),
        "entity_network": _load(reports_dir / "entity_network.json"),
        "action_ledger": _load(reports_dir / "action_ledger.json"),
        "meeting_brief": _load(reports_dir / "meeting_brief.json"),
        "identity_layer": _load(reports_dir / "identity_layer.json"),
        "run_evaluation": _load(reports_dir / "run_evaluation.json"),
        "search_results": _load(reports_dir / "search_results.json"),
        "assistant_benchmark": _load(reports_dir / "github_assistant_benchmark.json"),
        "comprehensive_assistant": _load(reports_dir / "comprehensive_assistant.json"),
        "employee_workbench": _load(reports_dir / "employee_workbench.json"),
        "boss_workbench": _load(reports_dir / "boss_workbench.json"),
        "narrative_summary": _load(reports_dir / "narrative_summary.json"),
        "actionable_workpack": _load(reports_dir / "actionable_workpack.json"),
    }
    audit = reports["professional_audit"]
    network = reports["entity_network"]
    ledger = reports["action_ledger"]
    evaluation = reports["run_evaluation"]
    benchmark = reports["assistant_benchmark"]
    comprehensive = reports["comprehensive_assistant"]
    employee = reports["employee_workbench"]
    boss = reports["boss_workbench"]
    narrative = reports["narrative_summary"]
    workpack = reports["actionable_workpack"]
    metrics = {
        "审计证据": len(audit.get("evidence_table", [])),
        "审计项目": len(audit.get("projects", [])),
        "人员节点": len(reports["person_graph"].get("people", [])),
        "网络节点": len(network.get("nodes", [])),
        "网络关系": len(network.get("edges", [])),
        "开放事项": ledger.get("open_count", 0),
        "风险事项": ledger.get("risk_count", 0),
        "会议 Brief": len(reports["meeting_brief"].get("meetings", [])),
        "搜索文档": reports["search_results"].get("stats", {}).get("documents", 0),
        "报告评分": evaluation.get("score", 0),
        "数据质量": evaluation.get("data_quality_score", 0),
        "同事画像": len(comprehensive.get("colleague_profiles", [])),
        "项目进展卡": len(comprehensive.get("project_rooms", [])),
        "跟进事项": len(comprehensive.get("follow_ups", [])),
        "今日卡片": len(employee.get("today_cards", [])),
        "聚焦事项": len(employee.get("focus_inbox", [])),
        "管理问题": len(boss.get("boss_questions", [])),
        "执行控制项": len(boss.get("execution_controls", [])),
        "关键结论": len(narrative.get("top_conclusions", [])),
        "决策点": len(narrative.get("decision_points", [])),
        "工作包动作": len(workpack.get("top_actions", [])),
        "跟进消息草稿": len(workpack.get("message_drafts", [])),
    }
    findings = list(audit.get("executive_findings", []))
    talk_track = _talk_track(metrics, findings, audit, benchmark)
    links = _links(reports_dir)
    return BriefingReport(
        run_dir=str(run_dir),
        title="DingMemo 钉钉工作结果报告",
        metrics=metrics,
        source_reports={key: bool(value) for key, value in reports.items()},
        executive_findings=findings,
        talk_track=talk_track,
        reports=reports,
        links=links,
    )


def write_briefing_report_outputs(report: BriefingReport, out_dir: Path):
    return write_json_html(out_dir, "briefing_report", report, render_briefing_report_html(report))


def render_briefing_report_html(report: BriefingReport) -> str:
    r = report.reports
    audit = r.get("professional_audit", {})
    projects = audit.get("projects", []) or r.get("project_entities", {}).get("projects", [])
    people_load = audit.get("people_load", [])
    channels = audit.get("channel_load", [])
    person_graph = r.get("person_graph", {})
    network = r.get("entity_network", {})
    ledger = r.get("action_ledger", {})
    meetings = r.get("meeting_brief", {})
    identities = r.get("identity_layer", {})
    evaluation = r.get("run_evaluation", {})
    benchmark = r.get("assistant_benchmark", {})
    comprehensive = r.get("comprehensive_assistant", {})
    employee = r.get("employee_workbench", {})
    boss = r.get("boss_workbench", {})
    narrative = r.get("narrative_summary", {})
    workpack = r.get("actionable_workpack", {})
    search = r.get("search_results", {})

    metrics = "".join(_metric_card(k, v) for k, v in report.metrics.items())
    findings = _list(report.executive_findings, "暂无执行结论")
    management_points = _list(_management_points(report, boss, narrative, workpack), "暂无管理结论")
    links = "".join(f'<a class="link-card" href="{escape(item["href"])}"><b>{escape(item["title"])}</b><span>{escape(item["desc"])}</span></a>' for item in report.links)

    project_cards = "".join(_project_card(p) for p in projects[:10]) or _empty("暂无项目卡片")
    people_rows = "".join(_person_row(p) for p in people_load[:18]) or _row_empty(5)
    role_rows = "".join(f"<tr><td>{escape(k)}</td><td>{v}</td></tr>" for k, v in (person_graph.get("role_counts", {}) or {}).items()) or _row_empty(2)
    channel_rows = "".join(_channel_row(c) for c in channels[:12]) or _row_empty(5)
    network_svg = _network_svg(network)
    hub_cards = "".join(_node_chip(h, "hub") for h in network.get("hubs", [])[:12]) or _empty("暂无枢纽")
    risk_cards = "".join(_node_chip(h, "risk") for h in network.get("risk_hotspots", [])[:10]) or _empty("暂无热点")
    cluster_cards = "".join(_cluster_card(c) for c in network.get("clusters", [])[:8]) or _empty("暂无社区")
    ledger_rows = "".join(_ledger_row(x) for x in _filter_business_rows(ledger.get("items", []))[:30]) or _row_empty(6)
    meeting_cards = "".join(_meeting_card(m) for m in meetings.get("meetings", [])[:8]) or _empty("暂无会议 Brief")
    identity_rows = "".join(_identity_row(i) for i in identities.get("identities", [])[:18]) or _row_empty(5)
    search_rows = "".join(_search_row(x) for x in search.get("results", [])[:16]) or _row_empty(5)
    capability_cards = "".join(_capability_card(c) for c in benchmark.get("capabilities", [])[:8]) or _empty("暂无对标能力")
    backlog = _list(benchmark.get("implementation_backlog", [])[:14], "暂无 Backlog")
    module_rows = "".join(_module_row(k, v) for k, v in (evaluation.get("module_status", {}) or {}).items()) or _row_empty(4)
    eval_recs = _list(evaluation.get("recommendations", []), "暂无评测建议")
    data_gaps = _list(audit.get("data_gaps", []), "暂无关键数据缺口")
    comp_colleagues = "".join(_comp_colleague_card(x) for x in comprehensive.get("colleague_profiles", [])[:12]) or _empty("暂无同事画像")
    comp_projects = "".join(_comp_project_card(x) for x in comprehensive.get("project_rooms", [])[:8]) or _empty("暂无项目进展卡")
    comp_logs = "".join(_comp_log_row(x) for x in _filter_business_rows(comprehensive.get("work_logs", []))[:16]) or _row_empty(6)
    comp_follow = "".join(_comp_follow_row(x) for x in _filter_business_rows(comprehensive.get("follow_ups", []))[:18]) or _row_empty(5)
    comp_retros = "".join(_comp_retro_card(x) for x in _filter_business_rows(comprehensive.get("retrospectives", []))[:8]) or _empty("暂无问题复盘")
    emp_cards = "".join(_emp_today_card(x) for x in employee.get("today_cards", [])[:8]) or _empty("暂无今日卡片")
    emp_inbox = "".join(_emp_inbox_row(x) for x in _filter_business_rows(employee.get("focus_inbox", []))[:18]) or _row_empty(7)
    emp_people = "".join(_emp_people_card(x) for x in employee.get("people_briefs", [])[:8]) or _empty("暂无找人建议")
    emp_projects = "".join(_emp_project_card(x) for x in employee.get("project_context_packs", [])[:8]) or _empty("暂无项目上下文包")
    boss_questions = "".join(_boss_question_card(x) for x in boss.get("boss_questions", [])[:6]) or _empty("暂无管理问题")
    boss_pulse = "".join(_boss_pulse_card(x) for x in boss.get("org_pulse", [])[:6]) or _empty("暂无组织协作状态")
    boss_portfolio = "".join(_boss_portfolio_card(x) for x in boss.get("portfolio", [])[:8]) or _empty("暂无项目组合")
    boss_leaders = "".join(_boss_leader_card(x) for x in boss.get("leader_attention", [])[:8]) or _empty("暂无关注人员")
    boss_controls = "".join(_boss_control_row(x) for x in boss.get("execution_controls", [])[:18]) or _row_empty(6)
    boss_meetings = "".join(_boss_meeting_card(x) for x in boss.get("meeting_governance", [])[:6]) or _empty("暂无会议治理")
    nar_conclusions = "".join(_nar_conclusion_card(x) for x in narrative.get("top_conclusions", [])[:5]) or _empty("暂无关键结论")
    nar_story = "".join(_nar_story_card(x, i + 1) for i, x in enumerate(narrative.get("storyline", [])[:6])) or _empty("暂无前因后果")
    nar_progress = "".join(_nar_progress_card(x) for x in narrative.get("progress", [])[:8]) or _empty("暂无进度情况")
    nar_decisions = "".join(_nar_decision_row(x) for x in narrative.get("decision_points", [])[:10]) or _row_empty(5)
    nar_questions = _list(narrative.get("open_questions", [])[:10], "暂无追问")
    wp_actions = "".join(_wp_action_card(x) for x in workpack.get("top_actions", [])[:8]) or _empty("暂无动作")
    wp_todos = "".join(_wp_todo_row(x) for x in workpack.get("todo_drafts", [])[:16]) or _row_empty(7)
    wp_messages = "".join(_wp_message_card(x) for x in workpack.get("message_drafts", [])[:8]) or _empty("暂无跟进消息")
    wp_projects = "".join(_wp_project_card(x) for x in workpack.get("project_status", [])[:6]) or _empty("暂无项目状态")
    wp_files = "".join(f"<li><code>{escape(path)}</code></li>" for path in workpack.get("generated_files", [])[:12]) or "<li>暂无文件</li>"

    tabs = [
        ("narrative", "结论总览", f"""
            <section class="hero"><div><p class="eyebrow">Conclusion First · 先讲结论</p><h1>{escape(narrative.get('headline') or report.title)}</h1><p class="lead">{escape(narrative.get('one_sentence') or '暂无一句话结论')}</p><h2>给汇报对象的最终结论</h2><p class="lead small">{escape(narrative.get('board_conclusion') or '暂无最终结论')}</p></div><aside><h3>数据可信度</h3><p>{escape(narrative.get('data_confidence') or '暂无可信度说明')}</p><code>{escape(report.run_dir)}</code></aside></section>
            <section><h2>关键判断</h2><div class="cards">{nar_conclusions}</div></section>
            <section><h2>前因后果</h2><div class="cards compact">{nar_story}</div></section>
            <section><h2>进度情况</h2><div class="cards">{nar_progress}</div></section>
            <section class="panel"><h2>需要决策/推进</h2><table><thead><tr><th>优先级</th><th>决策</th><th>理由</th><th>Owner</th><th>时间建议</th></tr></thead><tbody>{nar_decisions}</tbody></table></section>
            <section class="panel"><h2>仍需追问</h2><ul>{nar_questions}</ul></section>
        """),
        ("workpack", "执行清单", f"""
            <section class="hero"><div><p class="eyebrow">Actionable · 可导入 / 可开会 / 可追问</p><h1>不是看板，是今天能用的工作包</h1><p class="lead">{escape(clean_business_text(workpack.get('operating_summary') or '暂无工作包摘要', 260))}</p></div><aside><h3>已生成文件</h3><ul>{wp_files}</ul></aside></section>
            <section><h2>今天先做这几件事</h2><div class="cards">{wp_actions}</div></section>
            <section class="panel"><h2>待办草稿</h2><table><thead><tr><th>优先级</th><th>项目</th><th>Owner</th><th>标题</th><th>下一步</th><th>时间</th><th>证据</th></tr></thead><tbody>{wp_todos}</tbody></table></section>
            <section><h2>跟进消息草稿</h2><div class="cards">{wp_messages}</div></section>
            <section><h2>项目状态单</h2><div class="cards">{wp_projects}</div></section>
        """),
        ("cover", "汇报总览", f"""
            <section class="hero"><div><p class="eyebrow">Board-ready Result · 本次运行结果</p><h1>{escape(report.title)}</h1><p class="lead">这页只回答“这一周钉钉留痕说明了什么、下一步该做什么”。系统能力、运行流程和产品路线已经移到独立的系统能力。</p><div class="actions">{links}</div></div><aside><h3>本次 Run</h3><code>{escape(report.run_dir)}</code><p>所有结论来自本地 dws 只读采集后的报告 JSON；写回钉钉能力仍保持 preview/确认优先。</p></aside></section>
            <section><h2>核心指标</h2><div class="metrics">{metrics}</div></section>
            <section class="two"><div class="panel"><h2>执行摘要</h2><ul>{findings}</ul></div><div class="panel"><h2>本次管理结论</h2><ol>{management_points}</ol></div></section>
        """),
        ("management", "管理看板", f"""
            <section class="two"><div class="panel"><h2>管理层关注问题</h2><div class="cards compact">{boss_questions}</div></div><div class="panel"><h2>组织协作状态</h2><div class="cards compact">{boss_pulse}</div></div></section>
            <section><h2>项目状态分布</h2><div class="cards">{boss_portfolio}</div></section>
            <section><h2>需要关注的人/角色</h2><div class="cards compact">{boss_leaders}</div></section>
            <section class="panel"><h2>执行控制台</h2><table><thead><tr><th>优先级</th><th>Owner</th><th>项目</th><th>问题</th><th>关闭标准</th><th>升级路径</th></tr></thead><tbody>{boss_controls}</tbody></table></section>
            <section><h2>会议治理</h2><div class="cards">{boss_meetings}</div></section>
        """),
        ("personal", "个人工作台", f"""
            <section><h2>今日必须处理</h2><div class="cards compact">{emp_cards}</div></section>
            <section class="panel"><h2>聚焦收件箱</h2><table><thead><tr><th>类型</th><th>优先级</th><th>项目</th><th>负责人</th><th>消息</th><th>建议动作</th><th>来源</th></tr></thead><tbody>{emp_inbox}</tbody></table></section>
            <section><h2>今天建议找谁</h2><div class="cards compact">{emp_people}</div></section>
            <section><h2>项目上下文包</h2><div class="cards">{emp_projects}</div></section>
        """),
        ("comprehensive", "综合分析", f"""
            <section><h2>项目进展卡</h2><div class="cards">{comp_projects}</div></section>
            <section class="panel"><h2>日志与事项进展</h2><table><thead><tr><th>来源</th><th>作者</th><th>标题</th><th>项目</th><th>信号</th><th>摘要</th></tr></thead><tbody>{comp_logs}</tbody></table></section>
            <section class="panel"><h2>跟进队列</h2><table><thead><tr><th>优先级</th><th>项目</th><th>负责人</th><th>事项</th><th>下一步</th></tr></thead><tbody>{comp_follow}</tbody></table></section>
            <section><h2>其他同事协作画像</h2><div class="cards compact">{comp_colleagues}</div></section>
            <section><h2>问题复盘</h2><div class="cards">{comp_retros}</div></section>
        """),
        ("projects", "项目进展", f"""
            <section><h2>项目审计卡片</h2><p class="muted">项目卡片优先采用 professional_audit 的强证据项目，展示状态、参与人、风险、动作、决策和建议。</p><div class="cards">{project_cards}</div></section>
            <section class="panel"><h2>渠道承载</h2><table><thead><tr><th>渠道</th><th>证据</th><th>风险</th><th>动作</th><th>项目</th></tr></thead><tbody>{channel_rows}</tbody></table></section>
        """),
        ("people", "人员画像", f"""
            <section class="two"><div class="panel"><h2>人员负载</h2><table><thead><tr><th>人</th><th>证据</th><th>风险</th><th>动作</th><th>项目</th></tr></thead><tbody>{people_rows}</tbody></table></div><div class="panel"><h2>角色分布</h2><table><thead><tr><th>角色</th><th>人数/次数</th></tr></thead><tbody>{role_rows}</tbody></table></div></section>
            <section class="panel"><h2>身份解析</h2><p class="muted">身份层用于把昵称、userId、组织来源和角色合并，支撑长期画像。</p><table><thead><tr><th>显示名</th><th>UserId</th><th>部门</th><th>角色</th><th>来源</th></tr></thead><tbody>{identity_rows}</tbody></table></section>
        """),
        ("network", "关系图", f"""
            <section class="two network-layout"><div class="panel"><h2>异构关系图</h2>{network_svg}</div><div class="panel"><h2>图谱指标</h2><div class="metrics small">{''.join(_metric_card(k, v) for k, v in (network.get('metrics', {}) or {}).items())}</div><h3>枢纽节点</h3><div class="chips">{hub_cards}</div><h3>风险热点</h3><div class="chips">{risk_cards}</div></div></section>
            <section><h2>关系社区</h2><div class="cards compact">{cluster_cards}</div></section>
        """),
        ("actions", "任务风险", f"""
            <section class="panel"><h2>任务与风险账本</h2><p class="muted">把聊天、会议、待办和文档中的动作信号转成可追踪账本；写回钉钉前仍保持 preview_only。</p><table><thead><tr><th>类型</th><th>优先级</th><th>状态</th><th>项目</th><th>负责人</th><th>证据</th></tr></thead><tbody>{ledger_rows}</tbody></table></section>
        """),
        ("evidence", "会议文档", f"""
            <section><h2>会议 Brief</h2><div class="cards">{meeting_cards}</div></section>
            <section class="panel"><h2>搜索与文档证据</h2><table><thead><tr><th>来源</th><th>标题</th><th>内容</th><th>引用</th><th>分数</th></tr></thead><tbody>{search_rows}</tbody></table></section>
        """),
        ("quality", "质量缺口", f"""
            <section class="two"><div class="panel"><h2>模块健康</h2><table><thead><tr><th>模块</th><th>状态</th><th>分数/数量</th><th>说明</th></tr></thead><tbody>{module_rows}</tbody></table></div><div class="panel"><h2>数据缺口</h2><ul>{data_gaps}</ul><h2>评测建议</h2><ul>{eval_recs}</ul></div></section>
        """),
    ]
    nav = "".join(f'<button class="tab-btn{ " active" if i == 0 else ""}" data-tab="{key}">{label}</button>' for i, (key, label, _) in enumerate(tabs))
    bodies = "".join(f'<article id="tab-{key}" class="tab{ " active" if i == 0 else ""}">{body}</article>' for i, (key, _, body) in enumerate(tabs))
    return f'''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>{escape(report.title)}</title><style>{_css()}</style></head><body><main class="shell"><div class="modebar"><a href="dingmemo_home.html">总入口</a><a href="system_console.html">系统能力</a><strong>当前：分析报告</strong></div><nav class="tabs">{nav}</nav>{bodies}</main><script>{_js()}</script></body></html>'''


def _load(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def _links(reports_dir: Path) -> List[Dict[str, str]]:
    candidates = [
        ("dingmemo_home.html", "总入口", "先选择系统功能或本次结果"),
        ("system_console.html", "系统能力", "产品能力、流程、安全边界"),
        ("executive_dashboard.html", "总控驾驶舱", "原始总控视图"),
        ("professional_audit.html", "数据审计", "项目/人员/证据流水"),
        ("entity_network.html", "关系网络", "人/项目/组织/任务图谱"),
        ("person_graph.html", "人员画像", "协作角色与负载"),
        ("action_ledger.html", "任务风险账本", "待办、风险、决策"),
        ("meeting_brief.html", "会议 Brief", "会议摘要与行动项"),
        ("narrative_summary.html", "结论总览", "结论/前因后果/进度/决策"),
        ("maturity_operating_system.html", "成熟项目体系", "能力域/分层架构/质量门禁"),
        ("actionable_workpack.html", "执行清单", "今日简报/待办CSV/跟进消息/状态单"),
        ("boss_workbench.html", "管理看板", "组织协作/项目状态/执行控制"),
        ("employee_workbench.html", "个人工作台", "今日卡片/聚焦收件箱/找人/项目包"),
        ("comprehensive_assistant.html", "全面助手", "同事/项目/日志/跟进/复盘"),
        ("github_assistant_benchmark.html", "产品路线", "开源个人助手对标"),
        ("run_evaluation.html", "质量检查", "模块健康与缺口"),
    ]
    return [{"href": name, "title": title, "desc": desc} for name, title, desc in candidates if (reports_dir / name).exists()]


def _talk_track(metrics: Dict[str, Any], findings: List[str], audit: Dict[str, Any], benchmark: Dict[str, Any]) -> List[str]:
    top_project = (audit.get("projects") or [{}])[0]
    top_name = top_project.get("name", "核心项目")
    return [
        f"这不是堆明细的页面，而是一份可汇报、可追问、可执行的工作结果报告；本次已经沉淀 {metrics.get('审计证据', 0)} 条证据、{metrics.get('审计项目', 0)} 个强审计项目。",
        f"从项目视角看，最应该关注的是 {top_name}：它集中体现了风险、动作、参与人和渠道承载，是系统能落地还原项目进展的样板。",
        f"从组织视角看，本次数据形成 {metrics.get('网络节点', 0)} 个节点、{metrics.get('网络关系', 0)} 条关系，可以识别协作枢纽、风险热点和信息集中渠道。",
        f"从产品视角看，对标 GitHub 个人助手项目后，当前成熟度 {benchmark.get('maturity_score', metrics.get('产品成熟度', 0))}/100；下一步重点是长期记忆、统一工作台和确认后写回。",
    ] + findings[:2]


def _management_points(report: BriefingReport, boss: Dict[str, Any], narrative: Dict[str, Any], workpack: Dict[str, Any]) -> List[str]:
    points: List[str] = []
    board = clean_business_text(narrative.get("board_conclusion") or narrative.get("one_sentence") or "", 220)
    if board:
        points.append(board)
    for control in boss.get("execution_controls", [])[:4]:
        issue = clean_business_text(control.get("issue", ""), 120)
        if issue and not is_weak_business_signal(issue):
            project = control.get("project") or "相关项目"
            owner = control.get("owner") or "待识别"
            closure = clean_business_text(control.get("closure_standard") or concrete_next_step(project), 140)
            points.append(f"{project}：请 {owner} 确认“{issue}”，关闭标准是 {closure}")
    summary = clean_business_text(workpack.get("operating_summary") or "", 220)
    if summary:
        points.append(summary)
    return points[:6]


def _filter_business_rows(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for row in rows or []:
        text = row.get("text") or row.get("message") or row.get("task") or row.get("issue") or row.get("summary") or row.get("title") or ""
        if is_weak_business_signal(text):
            continue
        out.append(row)
    return out


def _metric_card(k: str, v: Any) -> str:
    return f'<div class="metric"><b>{escape(str(v))}</b><span>{escape(str(k))}</span></div>'


def _project_card(p: Dict[str, Any]) -> str:
    people = "、".join(p.get("people", [])[:5]) or "未识别"
    channels = "、".join(p.get("channels", [])[:4]) or "暂无渠道"
    risks = _mini_items(p.get("risks", [])[:3])
    actions = _mini_items(p.get("actions", [])[:3])
    moves = _project_moves(p.get("name", ""), p.get("recommended_moves", [])[:3])
    return f'''<article class="card project"><div class="status">{escape(p.get('status', '观察中'))}</div><h3>{escape(p.get('name', '未命名项目'))}</h3><p>{escape(clean_business_text(p.get('assessment', '暂无评估'), 180))}</p><div class="meta"><span>证据 {p.get('evidence_count', 0)}</span><span>人员 {escape(people)}</span><span>渠道 {escape(channels)}</span></div><h4>风险</h4><ul>{risks}</ul><h4>动作</h4><ul>{actions}</ul><h4>下一步</h4><ul>{moves}</ul></article>'''


def _mini_items(items: List[Dict[str, Any]]) -> str:
    if not items:
        return "<li>暂无</li>"
    cleaned = [clean_business_text(_item_text(x), 90) for x in items if not is_weak_business_signal(_item_text(x))]
    return "".join(f"<li>{escape(x)}</li>" for x in cleaned) or "<li>暂无</li>"


def _item_text(item: Any) -> str:
    if isinstance(item, dict):
        return str(item.get("text") or item.get("summary") or item.get("title") or item)
    return str(item)


def _mini_texts(items: List[str]) -> str:
    if not items:
        return "<li>暂无</li>"
    cleaned = [clean_business_text(x, 90) for x in items if not is_weak_business_signal(x)]
    return "".join(f"<li>{escape(x)}</li>" for x in cleaned) or "<li>暂无</li>"


def _project_moves(project: str, items: List[str]) -> str:
    cleaned: List[str] = []
    for item in items:
        text = clean_business_text(item, 120)
        if is_weak_business_signal(text):
            continue
        if is_generic_recommendation(text):
            text = concrete_next_step(project, text)
        cleaned.append(text)
    if not cleaned and project:
        cleaned.append(concrete_next_step(project))
    return "".join(f"<li>{escape(x)}</li>" for x in cleaned) or "<li>暂无</li>"


def _person_row(p: Dict[str, Any]) -> str:
    projects = "、".join(clean_business_text(x, 40) for x in p.get("projects", [])[:4] if not is_weak_business_signal(x))
    return f"<tr><td>{escape(p.get('name', ''))}</td><td>{p.get('evidence', 0)}</td><td>{p.get('risks', 0)}</td><td>{p.get('actions', 0)}</td><td>{escape(projects)}</td></tr>"


def _channel_row(c: Dict[str, Any]) -> str:
    projects = "、".join(c.get("projects", [])[:4])
    return f"<tr><td>{escape(c.get('name', ''))}</td><td>{c.get('evidence', 0)}</td><td>{c.get('risks', 0)}</td><td>{c.get('actions', 0)}</td><td>{escape(projects)}</td></tr>"


def _identity_row(i: Dict[str, Any]) -> str:
    return f"<tr><td>{escape(i.get('display_name', ''))}</td><td>{escape('、'.join(i.get('user_ids', [])[:2]))}</td><td>{escape('、'.join(i.get('departments', [])[:2]))}</td><td>{escape('、'.join(i.get('roles', [])[:3]))}</td><td>{escape('、'.join(i.get('sources', [])[:3]))}</td></tr>"


def _ledger_row(x: Dict[str, Any]) -> str:
    cls = " high" if x.get("priority") == "高" or x.get("kind") == "风险" else ""
    return f"<tr class='{cls}'><td>{escape(x.get('kind', ''))}</td><td>{escape(x.get('priority', ''))}</td><td>{escape(x.get('status', ''))}</td><td>{escape(x.get('project', ''))}</td><td>{escape(x.get('owner', ''))}</td><td>{escape(clean_business_text(x.get('text', ''), 120))}</td></tr>"


def _meeting_card(m: Dict[str, Any]) -> str:
    attendees = "、".join(m.get("attendees", [])[:8]) or "暂无参会人"
    actions = _mini_texts(m.get("actions", [])[:4])
    risks = _mini_texts(m.get("risks", [])[:3])
    return f'''<article class="card"><h3>{escape(m.get('title', '未命名会议'))}</h3><p>{escape(compact(m.get('summary', ''), 180) or '暂无摘要')}</p><div class="meta"><span>{escape(attendees)}</span><span>听记 {'有' if m.get('matched_minutes') else '无'}</span></div><h4>行动项</h4><ul>{actions}</ul><h4>风险</h4><ul>{risks}</ul></article>'''


def _search_row(x: Dict[str, Any]) -> str:
    return f"<tr><td>{escape(x.get('source', ''))}</td><td>{escape(clean_business_text(x.get('title', ''), 60))}</td><td>{escape(clean_business_text(x.get('text', ''), 130))}</td><td>{escape(clean_business_text(x.get('raw_ref', ''), 80))}</td><td>{x.get('score', '')}</td></tr>"


def _capability_card(c: Dict[str, Any]) -> str:
    sources = "、".join(c.get("inspired_by", [])[:3])
    gaps = _mini_texts(c.get("gaps", [])[:2])
    actions = _mini_texts(c.get("next_actions", [])[:2])
    maturity = int(c.get("maturity", 0) or 0)
    return f'''<article class="card capability"><div class="meter"><b style="width:{maturity}%"></b></div><h3>{escape(c.get('title', ''))}</h3><p class="muted">{maturity}/100 · {escape(c.get('status', ''))} · {escape(sources)}</p><p>{escape(c.get('dingmemo_mapping', ''))}</p><h4>缺口</h4><ul>{gaps}</ul><h4>下一步</h4><ul>{actions}</ul></article>'''


def _module_row(k: str, v: Any) -> str:
    if isinstance(v, dict):
        status = v.get("status", "")
        score = v.get("score", v.get("count", ""))
        note = v.get("message", v.get("note", ""))
    else:
        status, score, note = str(v), "", ""
    return f"<tr><td>{escape(k)}</td><td>{escape(str(status))}</td><td>{escape(str(score))}</td><td>{escape(compact(str(note), 100))}</td></tr>"


def _network_svg(network: Dict[str, Any]) -> str:
    nodes = (network.get("nodes") or [])[:26]
    edges = network.get("edges") or []
    if not nodes:
        return _empty("暂无关系图")
    positions = _positions(len(nodes), 420, 300)
    index = {n.get("id"): i for i, n in enumerate(nodes)}
    lines = []
    for e in edges[:70]:
        if e.get("source") in index and e.get("target") in index:
            x1, y1 = positions[index[e.get("source")]]
            x2, y2 = positions[index[e.get("target")]]
            lines.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" />')
    circles = []
    for i, n in enumerate(nodes):
        x, y = positions[i]
        typ = n.get("type", "other")
        r = min(18, 6 + int(n.get("weight", 1) or 1))
        label = escape(compact(n.get("name", n.get("id", "")), 10))
        circles.append(f'<g class="node {escape(typ)}"><circle cx="{x}" cy="{y}" r="{r}"/><text x="{x}" y="{y + r + 12}">{label}</text></g>')
    return f'<svg class="network" viewBox="0 0 420 300" role="img" aria-label="关系网络">{"".join(lines)}{"".join(circles)}</svg>'


def _positions(count: int, width: int, height: int):
    import math
    cx, cy = width / 2, height / 2
    outer = min(width, height) * 0.42
    inner = min(width, height) * 0.22
    out = []
    for i in range(count):
        radius = outer if i % 3 else inner
        angle = (2 * math.pi * i / max(1, count)) - math.pi / 2
        out.append((round(cx + math.cos(angle) * radius, 1), round(cy + math.sin(angle) * radius, 1)))
    return out


def _node_chip(n: Dict[str, Any], cls: str) -> str:
    return f'<span class="chip {cls}">{escape(n.get("name", n.get("id", "")))} · {n.get("weight", 0)}</span>'


def _cluster_card(c: Dict[str, Any]) -> str:
    return f'<article class="card small-card"><h3>{escape(c.get("name", "社区"))}</h3><p>{escape(compact(c.get("summary", ""), 150))}</p><span>{len(c.get("node_ids", []))} 个节点</span></article>'


def _list(items: List[Any], empty: str) -> str:
    if not items:
        return f"<li>{escape(empty)}</li>"
    cleaned: List[str] = []
    for item in items:
        text = clean_business_text(str(item), 180)
        if is_weak_business_signal(text) or is_generic_recommendation(text):
            continue
        cleaned.append(text)
    return "".join(f"<li>{escape(x)}</li>" for x in cleaned) or f"<li>{escape(empty)}</li>"


def _empty(text: str) -> str:
    return f'<p class="empty">{escape(text)}</p>'


def _row_empty(cols: int) -> str:
    return f'<tr><td colspan="{cols}" class="empty">暂无数据</td></tr>'


def compact(text: str, limit: int) -> str:
    text = " ".join(str(text or "").split())
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _css() -> str:
    return """
:root{--ink:#12231d;--muted:#64756e;--paper:#f5ead5;--card:#fffaf0;--green:#255d4e;--amber:#b56b15;--red:#96351f;--blue:#284f73;--line:#dfcaab;--shadow:0 24px 80px rgba(56,40,13,.14)}*{box-sizing:border-box}body{margin:0;font-family:'Avenir Next','PingFang SC',sans-serif;color:var(--ink);background:linear-gradient(135deg,#f8efd9,#e6d2ad 58%,#d5e0d0)}body:before{content:"";position:fixed;inset:0;background:radial-gradient(circle at 8% 7%,rgba(181,107,21,.24),transparent 30rem),radial-gradient(circle at 92% 16%,rgba(37,93,78,.22),transparent 32rem),repeating-linear-gradient(90deg,rgba(18,35,29,.035) 0 1px,transparent 1px 88px);pointer-events:none}.shell{position:relative;width:min(1440px,calc(100% - 32px));margin:auto;padding:20px 0 64px}.modebar{display:flex;gap:10px;align-items:center;justify-content:flex-start;flex-wrap:wrap;margin:6px 0 8px}.modebar a,.modebar strong{border:1px solid rgba(18,35,29,.12);background:rgba(255,250,240,.76);border-radius:999px;padding:9px 13px;text-decoration:none;color:var(--green);font-weight:900}.modebar strong{background:var(--green);color:#fff}.tabs{position:sticky;top:0;z-index:5;display:flex;gap:8px;overflow:auto;padding:12px 0;background:linear-gradient(180deg,rgba(245,234,213,.96),rgba(245,234,213,.72));backdrop-filter:blur(14px)}.tab-btn{border:1px solid rgba(18,35,29,.12);background:rgba(255,250,240,.78);border-radius:999px;padding:10px 14px;font-weight:900;color:var(--muted);white-space:nowrap;cursor:pointer}.tab-btn.active{background:var(--green);color:#fff}.tab{display:none;animation:rise .34s ease}.tab.active{display:block}@keyframes rise{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:none}}.hero{display:grid;grid-template-columns:1.35fr .65fr;gap:18px;align-items:stretch;margin-top:24px}.hero>div,.hero aside,.panel,.card{background:rgba(255,250,240,.88);border:1px solid rgba(18,35,29,.1);box-shadow:var(--shadow);border-radius:32px;padding:24px}.eyebrow{color:var(--amber);font-size:12px;font-weight:900;letter-spacing:.15em;text-transform:uppercase}h1,h2,h3,h4{margin:0}h1{font-family:'Songti SC',serif;font-size:clamp(48px,8vw,106px);line-height:.88;letter-spacing:-.075em;margin:12px 0 20px}h2{font-family:'Songti SC',serif;font-size:clamp(30px,4vw,54px);letter-spacing:-.055em;line-height:1;margin:0 0 16px}h3{font-size:22px;margin-bottom:8px}h4{color:var(--amber);font-size:12px;letter-spacing:.1em;text-transform:uppercase;margin-top:16px}.lead{font-size:20px;line-height:1.78;color:var(--muted);max-width:920px}.lead.small{font-size:18px}code{display:block;background:rgba(18,35,29,.06);border-radius:16px;padding:12px;color:var(--green);word-break:break-all}.actions,.link-grid{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin-top:20px}.link-card{display:block;text-decoration:none;color:var(--ink);border:1px solid rgba(18,35,29,.1);background:rgba(255,255,255,.45);border-radius:20px;padding:14px}.link-card b{display:block}.link-card span{display:block;color:var(--muted);font-size:12px;margin-top:4px}.metrics{display:grid;grid-template-columns:repeat(6,1fr);gap:12px}.metrics.small{grid-template-columns:repeat(2,1fr)}.metric{background:rgba(255,250,240,.9);border:1px solid rgba(18,35,29,.09);border-radius:24px;padding:18px}.metric b{display:block;font-family:'Songti SC',serif;font-size:42px;line-height:.92;color:var(--green)}.metric span{color:var(--muted);font-size:13px;font-weight:800}section{margin:26px 0}.two{display:grid;grid-template-columns:1fr 1fr;gap:16px}.cards{display:grid;grid-template-columns:repeat(2,1fr);gap:16px}.cards.compact{grid-template-columns:repeat(4,1fr)}.status{display:inline-flex;border-radius:999px;background:rgba(37,93,78,.1);color:var(--green);padding:6px 10px;font-size:12px;font-weight:900;margin-bottom:10px}.meta{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0}.meta span,.chip{display:inline-flex;border-radius:999px;background:rgba(18,35,29,.06);padding:6px 9px;color:var(--muted);font-size:12px}.chip.risk{background:rgba(150,53,31,.1);color:var(--red)}.chip.hub{background:rgba(37,93,78,.1);color:var(--green)}p,li,td{line-height:1.65;color:var(--muted)}ul,ol{padding-left:20px}li{margin:6px 0}table{width:100%;border-collapse:collapse;background:rgba(255,250,240,.72);border-radius:22px;overflow:hidden}th,td{text-align:left;padding:12px 13px;border-bottom:1px solid rgba(18,35,29,.08);vertical-align:top}th{font-size:12px;color:var(--green);background:rgba(37,93,78,.08);letter-spacing:.08em;text-transform:uppercase}.high td{color:var(--red);font-weight:700}.pipeline{display:grid;grid-template-columns:repeat(3,1fr);gap:10px}.pipeline span{padding:18px;border:1px dashed rgba(37,93,78,.35);border-radius:20px;background:rgba(37,93,78,.06);font-weight:900;color:var(--green);text-align:center}.network{width:100%;height:auto;min-height:300px}.network line{stroke:rgba(18,35,29,.18);stroke-width:1.2}.network circle{fill:#e5b468;stroke:#fff;stroke-width:2}.network .person circle{fill:#255d4e}.network .project circle{fill:#b56b15}.network .risk circle{fill:#96351f}.network text{font-size:9px;text-anchor:middle;fill:var(--muted);font-weight:800}.chips{display:flex;flex-wrap:wrap;gap:8px}.meter{height:12px;background:rgba(18,35,29,.08);border-radius:999px;overflow:hidden;margin-bottom:12px}.meter b{display:block;height:100%;border-radius:999px;background:linear-gradient(90deg,var(--green),var(--amber))}.empty{color:var(--muted);font-style:italic}.muted{color:var(--muted)}@media(max-width:1100px){.actions,.link-grid{grid-template-columns:repeat(2,1fr)}.metrics{grid-template-columns:repeat(3,1fr)}.cards.compact{grid-template-columns:repeat(2,1fr)}}@media(max-width:860px){.hero,.two,.cards,.cards.compact{grid-template-columns:1fr}.metrics{grid-template-columns:repeat(2,1fr)}.pipeline{grid-template-columns:1fr}}@media(max-width:560px){.metrics,.actions,.link-grid{grid-template-columns:1fr}th,td{font-size:12px;padding:9px}}
"""


def _js() -> str:
    return """
document.querySelectorAll('.tab-btn').forEach((btn)=>{btn.addEventListener('click',()=>{document.querySelectorAll('.tab-btn').forEach((b)=>b.classList.remove('active'));document.querySelectorAll('.tab').forEach((t)=>t.classList.remove('active'));btn.classList.add('active');document.getElementById('tab-'+btn.dataset.tab).classList.add('active');window.scrollTo({top:0,behavior:'smooth'});});});
"""

# Extra renderers for the comprehensive assistant tab. They accept dicts from the JSON report
# so the briefing page stays decoupled from the comprehensive module dataclasses.
def _comp_colleague_card(x: Dict[str, Any]) -> str:
    projects = "、".join(clean_business_text(p, 50) for p in x.get("projects", [])[:4] if not is_weak_business_signal(p)) or "暂无"
    suggestions = _list(x.get("engagement_suggestions", [])[:3], "暂无建议")
    return f'''<article class="card small-card"><h3>{escape(x.get('name', ''))}</h3><p class="muted">{escape(clean_business_text(x.get('role_summary', '协作对象'), 80))} · {escape(clean_business_text(x.get('collaboration_mode', '观察中'), 80))}</p><div class="meta"><span>证据 {x.get('evidence_count', 0)}</span><span>风险 {x.get('risks', 0)}</span><span>动作 {x.get('actions', 0)}</span></div><p>{escape(projects)}</p><ul>{suggestions}</ul></article>'''


def _comp_project_card(x: Dict[str, Any]) -> str:
    blockers = _list(x.get("blockers", [])[:3], "暂无阻塞")
    actions = _list(x.get("next_actions", [])[:3], "暂无动作")
    questions = _list(x.get("review_questions", [])[:3], "暂无复盘问题")
    owners = "、".join(x.get("owners", [])[:5]) or "待识别"
    return f'''<article class="card"><h3>{escape(x.get('name', ''))}</h3><p class="muted">{escape(x.get('state', '观察中'))} · 证据 {x.get('evidence_count', 0)} · Owner {escape(owners)}</p><p>{escape(clean_business_text(x.get('progress_summary', ''), 180))}</p><h4>阻塞</h4><ul>{blockers}</ul><h4>下一步</h4><ul>{actions}</ul><h4>复盘问题</h4><ul>{questions}</ul></article>'''


def _comp_log_row(x: Dict[str, Any]) -> str:
    return f"<tr><td>{escape(x.get('source', ''))}</td><td>{escape(x.get('author', ''))}</td><td>{escape(clean_business_text(x.get('title', ''), 80))}</td><td>{escape(x.get('project', ''))}</td><td>{escape(x.get('signal', ''))}</td><td>{escape(clean_business_text(x.get('summary', ''), 140))}</td></tr>"


def _comp_follow_row(x: Dict[str, Any]) -> str:
    cls = " class='high'" if x.get("priority") == "高" else ""
    action = clean_business_text(x.get("suggested_next_step", ""), 120)
    if is_generic_recommendation(action):
        action = concrete_next_step(x.get("project", ""), action)
    return f"<tr{cls}><td>{escape(x.get('priority', ''))}</td><td>{escape(x.get('project', ''))}</td><td>{escape(x.get('owner', ''))}</td><td>{escape(clean_business_text(x.get('task', ''), 120))}</td><td>{escape(action)}</td></tr>"


def _comp_retro_card(x: Dict[str, Any]) -> str:
    evidence = _list(x.get("evidence", [])[:3], "暂无证据")
    prevention = _list(x.get("prevention", [])[:3], "暂无预防动作")
    questions = _list(x.get("review_questions", [])[:3], "暂无复盘问题")
    return f'''<article class="card"><h3>{escape(x.get('project', ''))}</h3><p class="muted">{escape(x.get('severity', '中'))} · {escape(clean_business_text(x.get('issue', ''), 120))}</p><h4>可能根因</h4><p>{escape(clean_business_text(x.get('likely_cause', ''), 120))}</p><h4>证据</h4><ul>{evidence}</ul><h4>预防</h4><ul>{prevention}</ul><h4>问题</h4><ul>{questions}</ul></article>'''

# Extra renderers for the employee workbench tab.
def _emp_need_card(x: Dict[str, Any]) -> str:
    return f'''<article class="card small-card"><h3>{escape(x.get('title', ''))}</h3><p class="muted">{escape(x.get('pain', ''))}</p><h4>功能</h4><p>{escape(x.get('platform_feature', ''))}</p><h4>下一步</h4><p>{escape(x.get('next_iteration', ''))}</p></article>'''


def _emp_moment_card(x: Dict[str, Any]) -> str:
    return f'''<article class="card small-card"><h3>{escape(x.get('name', ''))}</h3><p><b>{escape(x.get('question', ''))}</b></p><p>{escape(x.get('assistant_response', ''))}</p><p class="muted">{escape(' / '.join(x.get('data_sources', [])[:4]))}</p></article>'''


def _emp_today_card(x: Dict[str, Any]) -> str:
    cls = " high" if x.get("priority") == "高" else ""
    return f'''<article class="card small-card{cls}"><h3>{escape(x.get('title', ''))}</h3><p class="muted">{escape(x.get('priority', ''))} · {escape(clean_business_text(x.get('reason', ''), 120))}</p><p>{escape(clean_business_text(x.get('suggested_action', ''), 130))}</p></article>'''


def _emp_inbox_row(x: Dict[str, Any]) -> str:
    cls = " class='high'" if x.get("priority") == "高" else ""
    action = clean_business_text(x.get("action", ""), 120)
    if is_generic_recommendation(action):
        action = concrete_next_step(x.get("project", ""), action)
    return f"<tr{cls}><td>{escape(x.get('kind', ''))}</td><td>{escape(x.get('priority', ''))}</td><td>{escape(x.get('project', ''))}</td><td>{escape(x.get('owner', ''))}</td><td>{escape(clean_business_text(x.get('message', ''), 120))}</td><td>{escape(action)}</td><td>{escape(x.get('source', ''))}</td></tr>"


def _emp_people_card(x: Dict[str, Any]) -> str:
    return f'''<article class="card small-card"><h3>{escape(x.get('name', ''))}</h3><p>{escape(clean_business_text(x.get('why_now', ''), 120))}</p><h4>聊什么</h4><ul>{_list(x.get('talk_about', [])[:3], '暂无')}</ul><h4>建议消息</h4><p>{escape(clean_business_text(x.get('suggested_message', ''), 120))}</p></article>'''


def _emp_project_card(x: Dict[str, Any]) -> str:
    return f'''<article class="card"><h3>{escape(x.get('name', ''))}</h3><p class="muted">{escape(x.get('state', ''))} · {escape('、'.join(x.get('people', [])[:4]) or '待识别')}</p><p>{escape(clean_business_text(x.get('one_liner', ''), 160))}</p><h4>阻塞</h4><ul>{_list(x.get('blockers', [])[:3], '暂无')}</ul><h4>下一步</h4><ul>{_list(x.get('next_actions', [])[:3], '暂无')}</ul><h4>要问的问题</h4><ul>{_list(x.get('questions_to_ask', [])[:3], '暂无')}</ul></article>'''


def _emp_automation_card(x: Dict[str, Any]) -> str:
    return f'''<article class="card small-card"><h3>{escape(x.get('title', ''))}</h3><p><b>触发：</b>{escape(x.get('trigger', ''))}</p><p><b>输出：</b>{escape(x.get('output', ''))}</p><p class="muted">{escape(x.get('safety', ''))} · {escape(x.get('maturity', ''))}</p></article>'''

# Extra renderers for the boss workbench tab.
def _boss_question_card(x: Dict[str, Any]) -> str:
    return f'''<article class="card small-card"><h3>{escape(x.get('question', ''))}</h3><p>{escape(compact(x.get('answer', ''), 140))}</p><h4>下一步</h4><p>{escape(compact(x.get('next_move', ''), 130))}</p></article>'''


def _boss_pulse_card(x: Dict[str, Any]) -> str:
    return f'''<article class="card small-card"><h3>{escape(x.get('dimension', ''))}</h3><p class="muted">{escape(str(x.get('score', '')))} / {escape(x.get('status', ''))}</p><p>{escape(compact(x.get('finding', ''), 130))}</p><h4>管理动作</h4><p>{escape(compact(x.get('management_action', ''), 130))}</p></article>'''


def _boss_portfolio_card(x: Dict[str, Any]) -> str:
    return f'''<article class="card"><h3>{escape(x.get('name', ''))}</h3><p class="muted">{escape(x.get('management_signal', ''))} · 证据 {x.get('evidence_count', 0)} · 风险 {x.get('risk_count', 0)} · 动作 {x.get('action_count', 0)}</p><p>{escape(x.get('state', ''))}</p><h4>Owner</h4><p>{escape('、'.join(x.get('owners', [])[:5]) or '待识别')}</p><h4>阻塞</h4><ul>{_list(x.get('blockers', [])[:3], '暂无')}</ul><h4>下一步</h4><ul>{_list(x.get('next_moves', [])[:3], '暂无')}</ul></article>'''


def _boss_leader_card(x: Dict[str, Any]) -> str:
    projects = "、".join(clean_business_text(p, 50) for p in x.get("projects", [])[:4] if not is_weak_business_signal(p)) or "暂无项目"
    return f'''<article class="card small-card"><h3>{escape(x.get('name', ''))}</h3><p>{escape(clean_business_text(x.get('reason', ''), 80))} · {escape(clean_business_text(x.get('load_signal', ''), 80))}</p><p class="muted">{escape(projects)}</p><h4>老板应该问</h4><p>{escape(clean_business_text(x.get('suggested_ask', ''), 130))}</p></article>'''


def _boss_control_row(x: Dict[str, Any]) -> str:
    cls = " class='high'" if x.get("priority") == "高" else ""
    return f"<tr{cls}><td>{escape(x.get('priority', ''))}</td><td>{escape(x.get('owner', ''))}</td><td>{escape(x.get('project', ''))}</td><td>{escape(compact(x.get('issue', ''), 120))}</td><td>{escape(compact(x.get('closure_standard', ''), 120))}</td><td>{escape(compact(x.get('escalation_path', ''), 120))}</td></tr>"


def _boss_meeting_card(x: Dict[str, Any]) -> str:
    return f'''<article class="card"><h3>{escape(x.get('title', ''))}</h3><p>{escape(x.get('value', ''))}</p><p class="muted">决策：{escape(x.get('decision_quality', ''))} / 跟进：{escape(x.get('follow_up_quality', ''))}</p><h4>管理动作</h4><p>{escape(compact(x.get('management_action', ''), 140))}</p></article>'''


def _boss_automation_card(x: Dict[str, Any]) -> str:
    return f'''<article class="card small-card"><h3>{escape(x.get('title', ''))}</h3><p><b>节奏：</b>{escape(x.get('cadence', ''))}</p><p><b>输出：</b>{escape(x.get('output', ''))}</p><p class="muted">{escape(x.get('decision_value', ''))}</p></article>'''

# Extra renderers for the narrative summary tab.
def _nar_conclusion_card(x: Dict[str, Any]) -> str:
    evidence = "".join(f"<span>{escape(str(e))}</span>" for e in (x.get("evidence", [])[:3]))
    return f'''<article class="card"><h3>{escape(x.get('title', ''))}</h3><p><b>{escape(x.get('conclusion', ''))}</b></p><h4>为什么</h4><p>{escape(compact(x.get('why', ''), 150))}</p><h4>意味着什么</h4><p>{escape(compact(x.get('implication', ''), 150))}</p><h4>下一步</h4><p>{escape(compact(x.get('next_action', ''), 150))}</p><div class="meta">{evidence}</div></article>'''


def _nar_story_card(x: Dict[str, Any], index: int) -> str:
    return f'''<article class="card small-card"><div class="status">{index}</div><h3>{escape(x.get('title', ''))}</h3><p>{escape(compact(x.get('statement', ''), 180))}</p><p class="muted">{escape('、'.join(str(e) for e in x.get('evidence', [])[:3]))}</p></article>'''


def _nar_progress_card(x: Dict[str, Any]) -> str:
    return f'''<article class="card"><div class="status">{escape(x.get('stage', ''))}</div><h3>{escape(x.get('project', ''))}</h3><p>{escape(compact(x.get('progress', ''), 180))}</p><h4>前因后果</h4><p>{escape(compact(x.get('cause_effect', ''), 180))}</p><h4>当前阻塞</h4><p>{escape(compact(x.get('blocker', ''), 150))}</p><h4>下一里程碑</h4><p>{escape(compact(x.get('next_milestone', ''), 150))}</p><h4>Owner 线索</h4><p>{escape(x.get('owner_hint', ''))}</p></article>'''


def _nar_decision_row(x: Dict[str, Any]) -> str:
    cls = " class='high'" if x.get("priority") == "高" else ""
    return f"<tr{cls}><td>{escape(x.get('priority', ''))}</td><td>{escape(compact(x.get('decision', ''), 120))}</td><td>{escape(compact(x.get('rationale', ''), 120))}</td><td>{escape(x.get('owner', ''))}</td><td>{escape(x.get('due_hint', ''))}</td></tr>"

# Extra renderers for the actionable workpack tab.
def _wp_action_card(x: Dict[str, Any]) -> str:
    cls = " high" if x.get("priority") == "高" else ""
    return f'''<article class="card small-card{cls}"><div class="status">{escape(x.get('priority', ''))}</div><h3>{escape(x.get('project', ''))}</h3><p><b>{escape(compact(x.get('title', ''), 100))}</b></p><p>{escape(compact(x.get('next_action', ''), 140))}</p><p class="muted">Owner {escape(x.get('owner', ''))} · {escape(x.get('due_hint', ''))}</p></article>'''


def _wp_todo_row(x: Dict[str, Any]) -> str:
    cls = " class='high'" if x.get("priority") == "高" else ""
    return f"<tr{cls}><td>{escape(x.get('priority', ''))}</td><td>{escape(x.get('project', ''))}</td><td>{escape(x.get('owner', ''))}</td><td>{escape(compact(x.get('title', ''), 90))}</td><td>{escape(compact(x.get('next_action', ''), 120))}</td><td>{escape(x.get('due_hint', ''))}</td><td>{escape(compact(x.get('evidence', ''), 80))}</td></tr>"


def _wp_message_card(x: Dict[str, Any]) -> str:
    return f'''<article class="card"><h3>{escape(x.get('recipient', ''))}</h3><p class="muted">{escape(x.get('project', ''))} · {escape(x.get('purpose', ''))}</p><pre>{escape(x.get('message', ''))}</pre></article>'''


def _wp_project_card(x: Dict[str, Any]) -> str:
    return f'''<article class="card"><h3>{escape(x.get('project', ''))}</h3><p class="muted">{escape(x.get('status', ''))} · Owner {escape(x.get('owner', ''))}</p><p>{escape(compact(x.get('progress', ''), 150))}</p><h4>阻塞</h4><p>{escape(compact(x.get('blocker', ''), 120))}</p><h4>下一步</h4><p>{escape(compact(x.get('next_action', ''), 120))}</p></article>'''
