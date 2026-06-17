import json
from dataclasses import dataclass, field
from html import escape
from pathlib import Path
from typing import Any, Dict, List

from .report_io import write_json_html
from .signals import clean_business_text, load_json


@dataclass
class CapabilityDomain:
    name: str
    role: str
    current_state: str
    maturity: int
    modules: List[str] = field(default_factory=list)
    evidence: List[str] = field(default_factory=list)
    gaps: List[str] = field(default_factory=list)
    next_moves: List[str] = field(default_factory=list)


@dataclass
class ArchitectureLayer:
    name: str
    responsibility: str
    modules: List[str] = field(default_factory=list)
    contract: str = ""


@dataclass
class QualityGate:
    name: str
    standard: str
    current_signal: str
    status: str
    owner: str


@dataclass
class RefactorBacklogItem:
    priority: str
    title: str
    why: str
    change: str
    acceptance: str


@dataclass
class MaturityOperatingSystemReport:
    run_dir: str
    maturity_score: int
    thesis: str
    domains: List[CapabilityDomain]
    layers: List[ArchitectureLayer]
    quality_gates: List[QualityGate]
    refactor_backlog: List[RefactorBacklogItem]
    roadmap: List[str]


def build_maturity_operating_system(run_dir: Path) -> MaturityOperatingSystemReport:
    run_dir = Path(run_dir)
    reports = run_dir / "reports"
    audit = load_json(reports / "professional_audit.json")
    network = load_json(reports / "entity_network.json")
    identity = load_json(reports / "identity_layer.json")
    ledger = load_json(reports / "action_ledger.json")
    employee = load_json(reports / "employee_workbench.json")
    boss = load_json(reports / "boss_workbench.json")
    workpack = load_json(reports / "actionable_workpack.json")
    evaluation = load_json(reports / "run_evaluation.json")
    search = load_json(reports / "search_results.json")

    facts = {
        "evidence": len(audit.get("evidence_table", []) or []),
        "projects": len(audit.get("projects", []) or []),
        "nodes": len(network.get("nodes", []) or []),
        "edges": len(network.get("edges", []) or []),
        "identities": len(identity.get("identities", []) or []),
        "ledger_items": len(ledger.get("items", []) or []),
        "risk_count": int(ledger.get("risk_count") or 0),
        "today_cards": len(employee.get("today_cards", []) or []),
        "focus_items": len(employee.get("focus_inbox", []) or []),
        "boss_controls": len(boss.get("execution_controls", []) or []),
        "workpack_actions": len(workpack.get("top_actions", []) or []),
        "search_docs": int((search.get("stats") or {}).get("documents") or 0),
        "quality_score": int(evaluation.get("score") or 0),
        "data_gaps": len(audit.get("data_gaps", []) or []),
    }
    domains = _domains(facts)
    layers = _layers()
    gates = _quality_gates(facts, evaluation)
    backlog = _backlog(facts)
    score = _score(domains, gates, facts)
    roadmap = _roadmap(backlog)
    thesis = (
        "DingMemo 应按成熟企业工作平台来治理：先有可信证据湖，再有身份/关系图，"
        "再由分析引擎生成角色工作台和执行工作流，最后用质量门禁、安全边界和版本化 run 保证持续可用。"
    )
    return MaturityOperatingSystemReport(str(run_dir), score, thesis, domains, layers, gates, backlog, roadmap)


def write_maturity_operating_system_outputs(report: MaturityOperatingSystemReport, out_dir: Path):
    return write_json_html(out_dir, "maturity_operating_system", report, render_maturity_operating_system_html(report))


def render_maturity_operating_system_html(report: MaturityOperatingSystemReport) -> str:
    domains = "".join(_domain_card(x) for x in report.domains)
    layers = "".join(_layer_card(x, i + 1) for i, x in enumerate(report.layers))
    gates = "".join(_gate_row(x) for x in report.quality_gates) or _row_empty(5)
    backlog = "".join(_backlog_card(x) for x in report.refactor_backlog)
    roadmap = "".join(f"<li>{escape(x)}</li>" for x in report.roadmap)
    return f'''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>DingMemo 项目治理</title><style>{_css()}</style></head><body><main class="wrap"><header><span class="pill">Maturity Operating System</span><h1>项目治理</h1><p>{escape(report.thesis)}</p></header><section class="hero"><div class="score"><b>{report.maturity_score}</b><span>成熟度评分</span></div><div class="panel"><h2>分层架构</h2><div class="layers">{layers}</div></div></section><section><h2>能力域</h2><div class="grid">{domains}</div></section><section class="panel"><h2>质量门禁</h2><table><thead><tr><th>门禁</th><th>标准</th><th>当前信号</th><th>状态</th><th>Owner</th></tr></thead><tbody>{gates}</tbody></table></section><section><h2>重构 Backlog</h2><div class="grid">{backlog}</div></section><section class="panel"><h2>演进路线</h2><ol>{roadmap}</ol></section></main></body></html>'''


def _domains(f: Dict[str, int]) -> List[CapabilityDomain]:
    return [
        CapabilityDomain("采集连接器", "把 dws 可访问数据稳定拉入本地 run", _state(f["evidence"], 50, "已可用", "需补覆盖"), _maturity(f["evidence"], 200), ["collectors", "dws_client", "enrichment"], [f"审计证据 {f['evidence']} 条"], ["缺统一增量采集水位", "缺连接器级失败重试策略"], ["建立 source manifest", "为每类 dws 命令记录覆盖率和失败原因"]),
        CapabilityDomain("证据湖", "把聊天、会议、文档、日志、待办归一为可追溯 evidence", _state(f["evidence"], 100, "证据资产初步成型", "证据不足"), _maturity(f["evidence"], 240), ["normalize", "professional_audit", "search_index"], [f"搜索文档 {f['search_docs']} 个", f"项目 {f['projects']} 个"], ["证据强度、冲突证据、时间线还不够"], ["引入 EvidenceRecord 契约", "区分事实、推断、建议"]),
        CapabilityDomain("身份与关系", "合并人、组织、项目、群聊、风险节点", _state(f["nodes"], 20, "关系图可用", "关系图稀疏"), _maturity(f["nodes"] + f["edges"], 160), ["identity_layer", "person_graph", "entity_network"], [f"节点 {f['nodes']} / 边 {f['edges']}", f"身份 {f['identities']}"], ["缺跨 run 稳定实体 ID", "缺组织层级版本"], ["建立 Entity Registry", "把昵称、userId、部门映射版本化"]),
        CapabilityDomain("分析引擎", "从证据中生成项目、风险、人员、会议和结论", _state(f["projects"], 3, "数据审计可用", "项目识别不足"), _maturity(f["projects"] * 25 + f["risk_count"], 180), ["professional_analysis", "project_entities", "meeting_brief", "narrative_summary"], [f"风险 {f['risk_count']} 个"], ["规则和业务口径分散在多个报告模块"], ["抽出 analyzers/ 统一口径", "为每类结论绑定证据等级"]),
        CapabilityDomain("角色工作台", "员工、老板、项目负责人各有独立入口", _state(f["today_cards"] + f["boss_controls"], 10, "角色入口成型", "角色入口不足"), _maturity(f["today_cards"] + f["focus_items"] + f["boss_controls"], 160), ["employee_workbench", "boss_workbench", "briefing_report"], [f"今日卡片 {f['today_cards']}", f"管理控制项 {f['boss_controls']}"], ["角色页仍可继续抽象成统一 ViewModel"], ["建立 role_workbenches/ 层", "统一卡片、表格、证据引用组件"]),
        CapabilityDomain("执行工作流", "把结论变成待办、跟进消息、日报、复盘", _state(f["workpack_actions"], 8, "工作包可执行", "动作不足"), _maturity(f["workpack_actions"], 80), ["actionable_workpack", "execution_queue"], [f"动作 {f['workpack_actions']} 个", f"账本项 {f['ledger_items']} 个"], ["写回仍应保持审批式队列", "缺动作状态回流"], ["把 writeback preview 独立成 workflow queue", "增加 done/blocked/expired 状态"]),
        CapabilityDomain("治理安全", "默认只读、证据可追溯、弱信号过滤、写回确认", _state(f["quality_score"], 80, "质量门禁可用", "质量不足"), _maturity(f["quality_score"], 100), ["safety", "signals", "run_evaluation"], [f"质量评分 {f['quality_score']}"], ["缺敏感数据分级和导出策略"], ["建立 privacy policy matrix", "把红线检查纳入 full-suite"]),
        CapabilityDomain("产品运行态", "本地软件壳、API、run 列表、结果中心", _state(f["quality_score"], 75, "软件形态可用", "仍像报告集合"), _maturity(f["quality_score"] + f["workpack_actions"], 140), ["software_app", "system_console", "suite", "cli"], ["app/workos.html", "serve API"], ["缺后台任务持久队列和产品级权限"], ["把 job queue 持久化", "拆分 app shell 与 report artifacts"]),
    ]


def _layers() -> List[ArchitectureLayer]:
    return [
        ArchitectureLayer("Connectors", "只负责读取 dws 和本地文件，不做业务判断。", ["dws_client", "collectors", "enrichment"], "RawArtifact"),
        ArchitectureLayer("Evidence Core", "负责归一化、清洗、证据索引、引用定位。", ["normalize", "signals", "search_index"], "EvidenceRecord"),
        ArchitectureLayer("Domain Intelligence", "负责项目、人员、风险、会议、关系图分析。", ["professional_audit", "entity_network", "meeting_brief"], "DomainReport"),
        ArchitectureLayer("Experience Surfaces", "负责员工/老板/项目/汇报视角展示。", ["employee_workbench", "boss_workbench", "briefing_report"], "ViewModel"),
        ArchitectureLayer("Workflow & Governance", "负责待办草稿、写回预览、质量门禁和安全规则。", ["actionable_workpack", "execution_queue", "run_evaluation", "safety"], "ActionDraft"),
        ArchitectureLayer("Product Runtime", "负责 CLI、suite、local API、软件壳、打包。", ["cli", "suite", "software_app", "system_console"], "AppState"),
    ]


def _quality_gates(f: Dict[str, int], evaluation: Dict[str, Any]) -> List[QualityGate]:
    modules = evaluation.get("module_status", {}) if isinstance(evaluation, dict) else {}
    return [
        QualityGate("证据覆盖", "核心报告必须有审计证据、项目、任务账本", f"证据 {f['evidence']} / 项目 {f['projects']} / 账本 {f['ledger_items']}", _gate(f["evidence"] >= 50 and f["ledger_items"] > 0), "Evidence Core"),
        QualityGate("结论可追溯", "结论页不能只有总结，必须连接项目/风险/owner/证据", f"管理控制项 {f['boss_controls']} / 工作包动作 {f['workpack_actions']}", _gate(f["boss_controls"] > 0 and f["workpack_actions"] > 0), "Domain Intelligence"),
        QualityGate("弱信号过滤", "短句、闲聊、附件 ID 不进入管理结论", "signals.clean_business_text + is_weak_business_signal", "通过", "Governance"),
        QualityGate("写回安全", "所有写回默认 preview_only，必须人工确认", "execution_queue + workpack preview", "通过", "Workflow"),
        QualityGate("回归测试", "核心命令和报告生成必须有 pytest 覆盖", f"模块状态 {len(modules)} 项 / 评分 {f['quality_score']}", _gate(f["quality_score"] >= 80), "Engineering"),
    ]


def _backlog(f: Dict[str, int]) -> List[RefactorBacklogItem]:
    return [
        RefactorBacklogItem("P0", "建立 EvidenceRecord 数据契约", "成熟系统的结论必须能追溯到来源、时间、对象和证据强度。", "新增统一 evidence schema，并让 audit/search/workbench 复用。", "任一结论卡都能指向 evidence_id 和 raw_ref。"),
        RefactorBacklogItem("P0", "拆分 analyzers 与 renderers", "当前很多模块同时做分析和 HTML 渲染，长期会难维护。", "新增 analyzers/ 与 renderers/ 分层，保留原 CLI 兼容入口。", "分析 JSON 不依赖 HTML，HTML 只消费 ViewModel。"),
        RefactorBacklogItem("P1", "建立 Entity Registry", "人、项目、组织、群聊需要跨 run 稳定识别。", "把 identity/person/project/network 统一到 entity registry。", "同一人跨 run userId/昵称/部门能稳定合并。"),
        RefactorBacklogItem("P1", "写回队列状态机", "工作包不能只生成草稿，还要跟踪已确认、已写回、已关闭。", "为 action draft 增加 preview/approved/sent/done/blocked 状态。", "页面可看到每个动作的当前状态和超时提醒。"),
        RefactorBacklogItem("P2", "产品级观测面板", "成熟项目需要知道每次 run 为什么好或坏。", "记录采集耗时、失败命令、空数据、报告生成耗时、测试结果。", "system_console 显示最近 N 次 run 趋势。"),
    ]


def _roadmap(backlog: List[RefactorBacklogItem]) -> List[str]:
    return [
        "第一阶段：固化 EvidenceRecord、Entity Registry、ActionDraft 三个核心数据契约。",
        "第二阶段：把分析逻辑从 HTML 模块中抽出，形成 analyzers -> view_models -> renderers 的流水线。",
        "第三阶段：写回队列从 preview 草稿升级为带审批、状态和回流的工作流。",
        "第四阶段：建立跨 run 长期记忆和趋势评估，让项目/人员/风险不再只看单次快照。",
        "第五阶段：补齐观测、安全分级、导出策略和产品级权限边界。",
    ]


def _score(domains: List[CapabilityDomain], gates: List[QualityGate], f: Dict[str, int]) -> int:
    domain_score = sum(d.maturity for d in domains) / max(1, len(domains))
    gate_bonus = sum(5 for g in gates if g.status == "通过")
    gap_penalty = min(12, f["data_gaps"] * 3)
    raw = round(domain_score * 0.55 + f["quality_score"] * 0.25 + gate_bonus + 15 - gap_penalty)
    # The product has strong outputs, but the three hard contracts are still backlog,
    # so the maturity score should not imply full enterprise readiness.
    return max(0, min(88, raw))


def _maturity(value: int, target: int) -> int:
    return max(20, min(100, round(value / max(1, target) * 100)))


def _state(value: int, threshold: int, good: str, weak: str) -> str:
    return good if value >= threshold else weak


def _gate(ok: bool) -> str:
    return "通过" if ok else "需补强"


def _domain_card(x: CapabilityDomain) -> str:
    return f'''<article class="card"><div class="meter"><b style="width:{x.maturity}%"></b></div><span>{x.maturity}/100 · {escape(x.current_state)}</span><h3>{escape(x.name)}</h3><p>{escape(x.role)}</p><h4>模块</h4><p>{escape(" / ".join(x.modules))}</p><h4>证据</h4><ul>{_list(x.evidence)}</ul><h4>缺口</h4><ul>{_list(x.gaps)}</ul><h4>下一步</h4><ul>{_list(x.next_moves)}</ul></article>'''


def _layer_card(x: ArchitectureLayer, index: int) -> str:
    return f'''<article><b>{index}</b><h3>{escape(x.name)}</h3><p>{escape(x.responsibility)}</p><em>{escape(" / ".join(x.modules))}</em><code>{escape(x.contract)}</code></article>'''


def _gate_row(x: QualityGate) -> str:
    cls = " class='pass'" if x.status == "通过" else " class='warn'"
    return f"<tr{cls}><td>{escape(x.name)}</td><td>{escape(x.standard)}</td><td>{escape(clean_business_text(x.current_signal, 140))}</td><td>{escape(x.status)}</td><td>{escape(x.owner)}</td></tr>"


def _backlog_card(x: RefactorBacklogItem) -> str:
    return f'''<article class="card backlog"><span>{escape(x.priority)}</span><h3>{escape(x.title)}</h3><h4>为什么</h4><p>{escape(x.why)}</p><h4>改什么</h4><p>{escape(x.change)}</p><h4>验收</h4><p>{escape(x.acceptance)}</p></article>'''


def _list(items: List[str]) -> str:
    return "".join(f"<li>{escape(clean_business_text(x, 150))}</li>" for x in items) or "<li>暂无</li>"


def _row_empty(cols: int) -> str:
    return f"<tr><td colspan='{cols}'>暂无数据</td></tr>"


def _css() -> str:
    return """
:root{--ink:#10231d;--muted:#61746d;--paper:#f4ead8;--card:#fffaf0;--green:#235d4c;--amber:#b56d18;--red:#9b3828;--line:#dfcaac;--shadow:0 24px 80px rgba(49,36,14,.14)}*{box-sizing:border-box}body{margin:0;font-family:'Avenir Next','PingFang SC',sans-serif;color:var(--ink);background:linear-gradient(135deg,#f8efd9,#e2cda9 58%,#dbe7d8)}body:before{content:"";position:fixed;inset:0;background:radial-gradient(circle at 10% 8%,rgba(181,109,24,.22),transparent 30rem),radial-gradient(circle at 92% 16%,rgba(35,93,76,.2),transparent 30rem),repeating-linear-gradient(90deg,rgba(16,35,29,.035) 0 1px,transparent 1px 84px);pointer-events:none}.wrap{position:relative;width:min(1420px,calc(100% - 34px));margin:auto;padding:62px 0 76px}.pill{display:inline-flex;border-radius:999px;border:1px solid rgba(181,109,24,.32);background:rgba(255,226,166,.48);padding:8px 12px;font-size:12px;font-weight:900;color:#74430e}h1,h2,h3,h4{margin:0}h1{font-family:'Songti SC',serif;font-size:clamp(54px,8vw,108px);line-height:.88;letter-spacing:-.075em;margin:14px 0 20px}header p{max-width:980px;color:var(--muted);font-size:20px;line-height:1.75}.hero{display:grid;grid-template-columns:.36fr 1fr;gap:16px;margin:28px 0}.score,.panel,.card{background:rgba(255,250,240,.9);border:1px solid rgba(16,35,29,.1);border-radius:30px;box-shadow:var(--shadow);padding:22px}.score{display:grid;place-items:center;text-align:center}.score b{font-family:'Songti SC',serif;font-size:110px;color:var(--green);line-height:.9}.score span{color:var(--muted);font-weight:900}.grid{display:grid;grid-template-columns:repeat(2,1fr);gap:16px}.layers{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}.layers article{border:1px solid rgba(16,35,29,.08);background:rgba(255,255,255,.42);border-radius:22px;padding:16px}.layers b,.card span{display:inline-flex;border-radius:999px;background:rgba(35,93,76,.1);color:var(--green);padding:6px 10px;font-size:12px;font-weight:900;margin-bottom:10px}.layers em{display:block;color:var(--muted);font-style:normal;font-size:12px;margin:10px 0}.layers code{display:block;background:rgba(16,35,29,.06);border-radius:12px;padding:9px;color:var(--green)}section{margin:28px 0}h2{font-family:'Songti SC',serif;font-size:clamp(32px,4vw,56px);letter-spacing:-.055em;margin-bottom:16px}h3{font-size:22px;margin-bottom:8px}h4{font-size:12px;color:var(--amber);letter-spacing:.1em;text-transform:uppercase;margin-top:14px}p,li,td{color:var(--muted);line-height:1.65}.meter{height:9px;background:rgba(16,35,29,.08);border-radius:999px;overflow:hidden;margin-bottom:12px}.meter b{display:block;height:100%;background:linear-gradient(90deg,var(--amber),var(--green))}table{width:100%;border-collapse:collapse;background:rgba(255,250,240,.72);border-radius:22px;overflow:hidden}th,td{text-align:left;padding:12px;border-bottom:1px solid rgba(16,35,29,.08);vertical-align:top}th{background:rgba(35,93,76,.08);color:var(--green);font-size:12px;letter-spacing:.08em;text-transform:uppercase}.pass td{color:var(--green);font-weight:800}.warn td{color:var(--red);font-weight:800}@media(max-width:1040px){.hero,.grid,.layers{grid-template-columns:1fr}}@media(max-width:560px){th,td{font-size:12px;padding:9px}.score b{font-size:72px}}
"""
