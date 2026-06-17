import json
from dataclasses import dataclass
from html import escape
from pathlib import Path
from typing import List

from .action_ledger import ActionLedgerReport, build_action_ledger_report
from .day_portrait import DayPortrait, build_day_portrait
from .inspector import inspect_run
from .multi_angle import MultiAngleReport, build_multi_angle_report
from .person_graph import PersonGraphReport, build_person_graph_report
from .project_entities import ProjectEntityReport, build_project_entity_report
from .identity_layer import IdentityReport, build_identity_report
from .meeting_brief import MeetingBriefReport, build_meeting_brief_report
from .execution_queue import ExecutionQueue, build_execution_queue
from .run_evaluation import RunEvaluation, evaluate_run
from .entity_network import EntityNetworkReport, build_entity_network_report
from .professional_analysis import ProfessionalAnalysis, build_professional_analysis
from .professional_audit import ProfessionalAudit, build_professional_audit
from .github_assistant_benchmark import AssistantBenchmarkReport, build_assistant_benchmark
from .report_io import to_dict



@dataclass
class ExecutiveDashboard:
    run_dir: str
    day: DayPortrait
    multi: MultiAngleReport
    projects: ProjectEntityReport
    people: PersonGraphReport
    ledger: ActionLedgerReport
    identity: IdentityReport
    meetings: MeetingBriefReport
    execution_queue: ExecutionQueue
    evaluation: RunEvaluation
    entity_network: EntityNetworkReport
    professional_analysis: ProfessionalAnalysis
    professional_audit: ProfessionalAudit
    assistant_benchmark: AssistantBenchmarkReport
    quality_score: int
    market_patterns: List[str]
    next_capabilities: List[str]


def build_executive_dashboard(run_dir: Path, query: str = "我的一天") -> ExecutiveDashboard:
    run_dir = Path(run_dir)
    day = build_day_portrait(run_dir)
    multi = build_multi_angle_report(run_dir, query=query)
    projects = build_project_entity_report(run_dir)
    people = build_person_graph_report(run_dir)
    ledger = build_action_ledger_report(run_dir)
    identity = build_identity_report(run_dir)
    meetings = build_meeting_brief_report(run_dir)
    execution_queue = build_execution_queue(run_dir)
    entity_network = build_entity_network_report(run_dir)
    professional_analysis = build_professional_analysis(run_dir)
    professional_audit = build_professional_audit(run_dir)
    assistant_benchmark = build_assistant_benchmark(run_dir)
    evaluation = evaluate_run(run_dir)
    inspection = inspect_run(run_dir)
    quality_score = int(max(0, min(100, inspection.coverage_ratio * 100 - len(inspection.issues) * 3)))
    return ExecutiveDashboard(
        run_dir=str(run_dir),
        day=day,
        multi=multi,
        projects=projects,
        people=people,
        ledger=ledger,
        identity=identity,
        meetings=meetings,
        execution_queue=execution_queue,
        evaluation=evaluation,
        entity_network=entity_network,
        professional_analysis=professional_analysis,
        professional_audit=professional_audit,
        assistant_benchmark=assistant_benchmark,
        quality_score=quality_score,
        market_patterns=_market_patterns(assistant_benchmark),
        next_capabilities=_next_capabilities(day, projects, people, ledger, quality_score),
    )


def write_executive_dashboard_outputs(dashboard: ExecutiveDashboard, out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "executive_dashboard.json"
    html_path = out_dir / "executive_dashboard.html"
    json_path.write_text(json.dumps(to_dict(dashboard), ensure_ascii=False, indent=2), encoding="utf-8")
    html_path.write_text(render_executive_dashboard_html(dashboard), encoding="utf-8")
    return [json_path, html_path]


def render_executive_dashboard_html(d: ExecutiveDashboard) -> str:
    top_projects = "".join(_project_line(p) for p in d.projects.projects[:8]) or "<li>暂无项目</li>"
    top_people = "".join(_person_line(p) for p in d.people.people[:8]) or "<li>暂无人员</li>"
    ledger = "".join(_ledger_line(x) for x in d.ledger.items[:10]) or "<li>暂无账本条目</li>"
    recs = "".join(f"<li>{escape(x)}</li>" for x in d.next_capabilities)
    patterns = "".join(f"<li>{escape(x)}</li>" for x in d.market_patterns)
    dimensions = "".join(f'<div class="bar"><span>{escape(v.title)}</span><b style="width:{v.score}%"></b><em>{v.score}</em></div>' for v in d.multi.dimensions.values())
    system = "".join([
        f"<li>身份层：{len(d.identity.identities)} 个身份，{d.identity.quality.get('resolved_with_user_id', 0)} 个已解析 userId。</li>",
        f"<li>会议 Brief：{len(d.meetings.meetings)} 个会议，{sum(1 for m in d.meetings.meetings if m.matched_minutes)} 个匹配听记。</li>",
        f"<li>写回队列：{len(d.execution_queue.items)} 个 preview_only 动作，策略 {escape(d.execution_queue.policy)}。</li>",
        f"<li>异构关系图：{len(d.entity_network.nodes)} 个节点，{len(d.entity_network.edges)} 条关系，{len(d.entity_network.risk_hotspots)} 个风险热点。</li>",
        f"<li>专业分析：{len(d.professional_analysis.insights)} 条结构性洞察，{len(d.professional_analysis.quality_gaps)} 个质量缺口。</li>",
        f"<li>数据审计：{len(d.professional_audit.projects)} 个项目审计卡，{len(d.professional_audit.evidence_table)} 条证据流水。</li>",
        f"<li>GitHub 对标：{len(d.assistant_benchmark.reference_projects)} 个项目样本，成熟度 {d.assistant_benchmark.maturity_score} 分。</li>",
        f"<li>运行评测：{d.evaluation.score} 分，数据质量 {d.evaluation.data_quality_score} 分。</li>",
    ])
    professional = "".join(f"<li><b>{escape(x.dimension)}</b> · {escape(x.severity)}：{escape(x.finding)}</li>" for x in d.professional_analysis.insights[:5]) or "<li>暂无专业洞察</li>"
    audit_findings = "".join(f"<li>{escape(x)}</li>" for x in d.professional_audit.executive_findings[:5]) or "<li>暂无审计结论</li>"
    benchmark = "".join(f"<li><b>{escape(x.title)}</b> · {x.maturity}/100 · {escape(x.status)}：{escape(x.next_actions[0] if x.next_actions else x.dingmemo_mapping)}</li>" for x in d.assistant_benchmark.capabilities[:8])
    return f'''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>DingMemo 总控驾驶舱</title><style>
:root{{--ink:#101f1b;--muted:#61736a;--paper:#f6edd8;--card:#fffaf0;--green:#255d4e;--amber:#bd741b;--red:#96351f;--line:#decaa8;--shadow:0 24px 80px rgba(58,43,20,.16)}}*{{box-sizing:border-box}}body{{margin:0;font-family:"Avenir Next","PingFang SC",sans-serif;color:var(--ink);background:linear-gradient(135deg,#fbf4e3,#ecdfc4)}}body:before{{content:"";position:fixed;inset:0;background:radial-gradient(circle at 7% 3%,rgba(189,116,27,.22),transparent 28rem),radial-gradient(circle at 88% 18%,rgba(37,93,78,.21),transparent 30rem),repeating-linear-gradient(90deg,rgba(20,33,29,.025) 0 1px,transparent 1px 84px);pointer-events:none}}.wrap{{position:relative;width:min(1240px,calc(100% - 34px));margin:auto}}header{{padding:60px 0 28px;display:grid;grid-template-columns:1.16fr .84fr;gap:24px;align-items:end}}.pill,.tag{{display:inline-flex;border-radius:999px;padding:7px 10px;font-size:12px;font-weight:900}}.pill{{border:1px solid rgba(189,116,27,.35);background:rgba(255,224,163,.45);color:#70420e}}.tag{{background:rgba(37,93,78,.10);color:var(--green);margin:3px}}h1,h2,h3{{margin:0}}h1{{font-family:"Songti SC",serif;font-size:clamp(48px,8vw,96px);line-height:.9;letter-spacing:-.07em;margin-top:14px}}.lead{{color:var(--muted);font-size:19px;line-height:1.75}}.hero,.card{{background:rgba(255,250,240,.84);border:1px solid rgba(16,31,27,.10);border-radius:32px;box-shadow:var(--shadow);padding:22px}}.metrics{{display:grid;grid-template-columns:repeat(6,1fr);gap:12px;margin:18px 0 34px}}.metric{{background:var(--card);border:1px solid rgba(16,31,27,.10);border-radius:24px;padding:18px}}.metric b{{font-family:"Songti SC",serif;font-size:42px;line-height:.9;display:block}}.metric span{{color:var(--muted);font-size:13px}}section{{padding:26px 0}}.grid{{display:grid;grid-template-columns:1.1fr .9fr;gap:14px}}.tri{{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}}.k{{color:var(--amber);font-weight:900;letter-spacing:.14em;font-size:12px;text-transform:uppercase}}h2{{font-family:"Songti SC",serif;font-size:clamp(32px,4vw,54px);line-height:1;letter-spacing:-.05em;margin:8px 0 16px}}ul{{padding-left:20px;color:var(--muted);line-height:1.65}}li{{margin:7px 0}}.hot{{color:var(--red);font-weight:900}}.bar{{display:grid;grid-template-columns:96px 1fr 32px;gap:10px;align-items:center;margin:12px 0;color:var(--muted)}}.bar b{{height:12px;border-radius:999px;background:linear-gradient(90deg,var(--green),var(--amber));display:block;min-width:4px}}.bar em{{font-style:normal;color:var(--ink);font-weight:900}}footer{{padding:42px 0 70px;text-align:center;color:var(--muted);font-size:13px}}@media(max-width:980px){{header,.grid,.tri{{grid-template-columns:1fr}}.metrics{{grid-template-columns:repeat(2,1fr)}}}}@media(max-width:560px){{.metrics{{grid-template-columns:1fr}}}}
</style></head><body><main class="wrap"><header><div><span class="pill">DingMemo Executive Dashboard · Evidence Audit</span><h1>个人助手总控台</h1><p class="lead">把一周钉钉留痕还原为可追溯的项目审计：每个结论都要落到具体项目、具体人、具体群/会议/文档/待办证据。</p></div><div class="hero"><h3>本地只读安全边界</h3><p>Run: {escape(d.run_dir)}</p><p style="color:var(--muted)">当前报告不写回钉钉；任何发消息、建待办、改文档、审批处理都必须预览并确认。</p></div></header><div class="metrics"><div class="metric"><b>{len(d.professional_audit.evidence_table)}</b><span>审计证据</span></div><div class="metric"><b>{len(d.professional_audit.projects)}</b><span>审计项目</span></div><div class="metric"><b>{len(d.entity_network.nodes)}</b><span>网络节点</span></div><div class="metric"><b>{len(d.entity_network.edges)}</b><span>网络关系</span></div><div class="metric"><b>{len(d.professional_analysis.insights)}</b><span>结构洞察</span></div><div class="metric"><b>{d.evaluation.score}</b><span>系统评分</span></div></div><section class="grid"><div class="card"><div class="k">Evidence Audit</div><h2>一周审计结论</h2><ul>{audit_findings}</ul></div><div class="card"><div class="k">Projects</div><h2>项目进展</h2><ul>{top_projects}</ul></div></section><section class="grid"><div class="card"><div class="k">Professional</div><h2>专业结构判断</h2><ul>{professional}</ul></div><div class="card"><div class="k">Network</div><h2>异构关系图</h2><ul><li>节点覆盖人、项目、组织、角色、会话、风险、任务。</li><li>关系表达归属、参与、负责、风险、动作、讨论发生地。</li><li>用于判断枢纽、风险热点、依据中心断点。</li></ul></div></section><section class="grid"><div class="card"><div class="k">Ledger</div><h2>任务与风险账本</h2><ul>{ledger}</ul></div><div class="card"><div class="k">People</div><h2>人员画像</h2><ul>{top_people}</ul></div></section><section class="grid"><div class="card"><div class="k">System</div><h2>系统级能力</h2><ul>{system}</ul></div><div class="card"><div class="k">Roadmap</div><h2>下一步补强</h2><ul>{recs}</ul></div></section><section class="grid"><div class="card"><div class="k">GitHub Benchmark</div><h2>开源个人助手精华落地</h2><ul>{benchmark}</ul></div><div class="card"><div class="k">Market</div><h2>对标能力</h2><ul>{patterns}</ul></div></section><section class="tri"><div class="card"><div class="k">Safety</div><h2>执行安全</h2><ul><li>所有写回动作默认 preview_only。</li><li>必须展示目标、内容、影响范围和审计记录。</li><li>确认后才能调用 dws 写接口。</li></ul></div><div class="card"><div class="k">Value</div><h2>对个人/企业帮助</h2><ul><li>个人：早会前知道先看什么、找谁、做什么。</li><li>项目：把碎片聊天还原为状态、风险和动作。</li><li>管理：低成本识别协作阻塞、信息过载和数据缺口。</li><li>执行：未来可在确认后写回待办、日报、会议 brief。</li></ul></div></section></main><footer class="wrap">DingMemo · 市场能力对标 + 钉钉本地留痕 + 只读审计。</footer></body></html>'''


def _project_line(p) -> str:
    cls = ' class="hot"' if p.risks else ""
    people = "、".join(p.people[:4]) or "未识别"
    return f'<li{cls}><b>{escape(p.name)}</b> · {escape(p.status)} · 证据 {p.evidence_count} · 相关人 {escape(people)}</li>'


def _person_line(p) -> str:
    roles = "、".join(p.roles[:3]) or "观察中"
    return f'<li><b>{escape(p.name)}</b> · 分数 {p.score} · {escape(roles)}</li>'


def _ledger_line(item) -> str:
    cls = ' class="hot"' if item.priority == "高" else ""
    return f'<li{cls}><b>{escape(item.kind)}</b> · {escape(item.project)} · {escape(item.owner)} · {escape(item.text)}</li>'


def _market_patterns(benchmark: AssistantBenchmarkReport) -> List[str]:
    items = []
    for cap in benchmark.capabilities[:6]:
        sources = "、".join(cap.inspired_by[:2])
        items.append(f"{cap.title}：参考 {sources}，当前 {cap.maturity}/100，下一步 {cap.next_actions[0] if cap.next_actions else '持续打磨'}。")
    return items


def _next_capabilities(day, projects, people, ledger, quality_score: int) -> List[str]:
    items: List[str] = []
    if projects.projects:
        items.append("P0：把项目实体持久化，形成跨天项目记忆和里程碑趋势。")
    if people.people:
        items.append("P0：把人员图谱接入稳定 userId，解决同名、昵称和机器人混淆。")
    if ledger.items:
        items.append("P1：生成可确认的待办/日报/会议 follow-up 草稿，但默认不自动写回。")
    if day.direct_count == 0:
        items.append("P1：提升单聊补采命中率，支持指定人、指定会话和更宽上下文窗口。")
    if quality_score < 80:
        items.append("P1：补数据质量面板，明确每个数据源缺失、越窗和空返回原因。")
    items.append("P2：建设本地 SQLite FTS/向量索引，支持自然语言问答和可追溯引用。")
    return items
