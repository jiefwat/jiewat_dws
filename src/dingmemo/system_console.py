import json
from dataclasses import dataclass, field
from html import escape
from pathlib import Path
from typing import Any, Dict, List

from .report_io import to_dict
from .signals import load_json


@dataclass
class SystemCapability:
    name: str
    status: str
    user_value: str
    inputs: List[str] = field(default_factory=list)
    outputs: List[str] = field(default_factory=list)
    next_step: str = ""


@dataclass
class SystemWorkflow:
    step: str
    purpose: str
    artifacts: List[str] = field(default_factory=list)


@dataclass
class SystemConsole:
    run_dir: str
    product_name: str
    system_thesis: str
    result_thesis: str
    capabilities: List[SystemCapability]
    workflows: List[SystemWorkflow]
    role_surfaces: List[Dict[str, str]]
    safety_rules: List[str]
    commands: List[str]
    report_links: List[Dict[str, str]]
    metrics: Dict[str, Any]


def build_system_console(run_dir: Path) -> SystemConsole:
    run_dir = Path(run_dir)
    reports = run_dir / "reports"
    briefing = load_json(reports / "briefing_report.json")
    narrative = load_json(reports / "narrative_summary.json")
    workpack = load_json(reports / "actionable_workpack.json")
    maturity = load_json(reports / "maturity_operating_system.json")
    audit = load_json(reports / "professional_audit.json")
    boss = load_json(reports / "boss_workbench.json")
    employee = load_json(reports / "employee_workbench.json")
    comprehensive = load_json(reports / "comprehensive_assistant.json")
    evaluation = load_json(reports / "run_evaluation.json")
    metrics = {
        "结果报告": 1 if briefing else 0,
        "关键结论": len(narrative.get("top_conclusions", [])),
        "工作包动作": len(workpack.get("top_actions", [])),
        "待办草稿": len(workpack.get("todo_drafts", [])),
        "跟进消息草稿": len(workpack.get("message_drafts", [])),
        "成熟度评分": maturity.get("maturity_score", 0),
        "审计证据": len(audit.get("evidence_table", [])),
        "审计项目": len(audit.get("projects", [])),
        "管理控制项": len(boss.get("execution_controls", [])),
        "个人今日卡片": len(employee.get("today_cards", [])),
        "同事画像": len(comprehensive.get("colleague_profiles", [])),
        "系统评分": evaluation.get("score", 0),
    }
    return SystemConsole(
        run_dir=str(run_dir),
        product_name="DingMemo",
        system_thesis="系统能力回答：这个产品能做什么、怎么运行、有哪些角色入口、如何保证安全、能产出哪些可执行工作物。它不是某次分析结果。",
        result_thesis="结果报告回答：本次一周钉钉数据到底发生了什么、结论是什么、哪些项目要推进、今天可以直接拿走哪些工作包。",
        capabilities=_capabilities(metrics),
        workflows=_workflows(),
        role_surfaces=_role_surfaces(),
        safety_rules=_safety_rules(),
        commands=_commands(run_dir),
        report_links=_links(reports),
        metrics=metrics,
    )


def write_system_console_outputs(console: SystemConsole, out_dir: Path) -> List[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "system_console.json"
    html_path = out_dir / "system_console.html"
    home_path = out_dir / "dingmemo_home.html"
    json_path.write_text(json.dumps(to_dict(console), ensure_ascii=False, indent=2), encoding="utf-8")
    html_path.write_text(render_system_console_html(console), encoding="utf-8")
    home_path.write_text(render_home_html(console), encoding="utf-8")
    return [json_path, html_path, home_path]


def render_home_html(c: SystemConsole) -> str:
    metric_cards = "".join(f"<div class='mini'><b>{escape(str(v))}</b><span>{escape(k)}</span></div>" for k, v in list(c.metrics.items())[:8])
    links = "".join(f"<a href='{escape(x['href'])}'><b>{escape(x['title'])}</b><span>{escape(x['desc'])}</span></a>" for x in c.report_links[:8])
    return f'''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>DingMemo 总入口</title><style>{_home_css()}</style></head><body><main class="wrap"><header><span>DingMemo Workspace</span><h1>先分清：系统功能 vs 本次结果</h1><p>左边是产品系统，右边是这次一周数据的分析结果和执行清单。两个入口分开，演示和落地才不会混乱。</p></header><section class="split"><a class="door system" href="system_console.html"><small>System</small><h2>系统能力</h2><p>{escape(c.system_thesis)}</p><em>看能力、流程、安全边界、角色入口、命令</em></a><a class="door result" href="briefing_report.html"><small>Result</small><h2>分析报告</h2><p>{escape(c.result_thesis)}</p><em>看结论、前因后果、工作包、证据</em></a></section><section><h2>本次 run 快照</h2><div class="metrics">{metric_cards}</div></section><section><h2>常用结果入口</h2><div class="links">{links}</div></section></main></body></html>'''


def render_system_console_html(c: SystemConsole) -> str:
    metrics = "".join(f"<div class='metric'><b>{escape(str(v))}</b><span>{escape(k)}</span></div>" for k, v in c.metrics.items())
    caps = "".join(_capability_card(x) for x in c.capabilities)
    flows = "".join(_flow_card(x, i + 1) for i, x in enumerate(c.workflows))
    roles = "".join(f"<article class='card role'><h3>{escape(x['role'])}</h3><p>{escape(x['need'])}</p><b>{escape(x['surface'])}</b></article>" for x in c.role_surfaces)
    safety = "".join(f"<li>{escape(x)}</li>" for x in c.safety_rules)
    commands = "".join(f"<pre>{escape(x)}</pre>" for x in c.commands)
    links = "".join(f"<a class='link' href='{escape(x['href'])}'><b>{escape(x['title'])}</b><span>{escape(x['desc'])}</span></a>" for x in c.report_links)
    return f'''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>DingMemo 系统能力</title><style>{_system_css()}</style></head><body><main class="layout"><aside><a href="dingmemo_home.html">← 总入口</a><h1>DingMemo 系统能力</h1><p>这是系统能力说明，不是本次分析结果。</p><nav><a href="#cap">能力地图</a><a href="#flow">运行流程</a><a href="#roles">角色入口</a><a href="#safe">安全边界</a><a href="#cmd">运行命令</a><a href="#result">结果入口</a></nav></aside><section class="content"><header><span>System Console</span><h2>系统和结果分开，才能真正落地</h2><p>{escape(c.system_thesis)}</p><div class="metrics">{metrics}</div></header><section id="cap"><h2>系统能力地图</h2><div class="grid">{caps}</div></section><section id="flow"><h2>运行流程</h2><div class="flow">{flows}</div></section><section id="roles"><h2>角色入口</h2><div class="grid roles">{roles}</div></section><section id="safe"><h2>安全边界</h2><div class="panel"><ul>{safety}</ul></div></section><section id="cmd"><h2>运行命令</h2><div class="commands">{commands}</div></section><section id="result"><h2>本次结果入口</h2><div class="links">{links}</div></section></section></main></body></html>'''


def _capabilities(metrics: Dict[str, Any]) -> List[SystemCapability]:
    return [
        SystemCapability("DWS 只读采集", "可用", "把钉钉群聊、单聊、日程、听记、文档、待办、日志、通讯录转成原始证据。", ["dws"], ["raw/*.json"], "继续补日志/单聊/文档正文覆盖。"),
        SystemCapability("证据归一化", "可用", "统一把不同来源变成可追溯 evidence，不让结论脱离来源。", ["raw", "enriched"], ["evidence_table"], "增加证据强度、冲突证据和时间线。"),
        SystemCapability("数据审计", "可用", "输出项目、风险、动作、人员、渠道、数据缺口。", ["evidence"], [f"{metrics.get('审计证据', 0)} 条证据"], "把审计卡片和项目里程碑长期化。"),
        SystemCapability("个人工作台", "可用", "把信息转成今日卡片、聚焦收件箱、找人建议、项目上下文包。", ["audit", "ledger"], [f"{metrics.get('个人今日卡片', 0)} 张今日卡片"], "加确认后写回待办/日报。"),
        SystemCapability("管理看板", "可用", "把组织状态转成项目状态、组织协作状态、执行控制项。", ["audit", "network"], [f"{metrics.get('管理控制项', 0)} 个控制项"], "补跨周趋势和红黄绿灯历史。"),
        SystemCapability("执行清单", "可用", "生成今日简报、待办 CSV、跟进消息草稿、项目状态单、复盘清单。", ["narrative", "workbench"], [f"{metrics.get('工作包动作', 0)} 个动作"], "下一步做审批式写回队列。"),
        SystemCapability("成熟项目体系", "可用" if metrics.get("成熟度评分", 0) else "规划中", "用能力域、分层架构、质量门禁和演进路线治理整个项目，而不是只维护报告页面。", ["all reports"], [f"成熟度 {metrics.get('成熟度评分', 0)}"], "按 EvidenceRecord / Entity Registry / ActionDraft 三个核心契约继续重构。"),
        SystemCapability("系统评测", "可用", "每次 run 输出覆盖率、质量分和缺口。", ["reports"], [f"评分 {metrics.get('系统评分', 0)}"], "加入人工验收集和回归问题集。"),
        SystemCapability("长期记忆", "规划中", "跨周沉淀人、项目、决策、风险模式。", ["runs/*"], ["long_memory"], "建立可编辑/可删除/可追溯记忆层。"),
    ]


def _workflows() -> List[SystemWorkflow]:
    return [
        SystemWorkflow("采集", "通过 dws 读取钉钉数据，默认只读。", ["collect", "enrich-day"]),
        SystemWorkflow("归一", "把聊天、文档、会议、待办、日志转成 evidence。", ["professional_audit.json"]),
        SystemWorkflow("分析", "形成项目、人员、关系图、风险账本、会议 Brief。", ["project_entities", "person_graph", "entity_network"]),
        SystemWorkflow("叙事", "把明细压成结论、前因后果、进度、决策点。", ["narrative_summary.html"]),
        SystemWorkflow("落地", "生成可复制、可导入、可开会的工作包。", ["workpack_*.md", "workpack_todo_drafts.csv"]),
        SystemWorkflow("展示", "把系统功能和本次结果拆成两个入口。", ["system_console.html", "briefing_report.html"]),
    ]


def _role_surfaces() -> List[Dict[str, str]]:
    return [
        {"role": "个人", "need": "今天做什么、找谁、怎么回复、日报怎么写。", "surface": "个人工作台 + 执行清单"},
        {"role": "管理层", "need": "项目哪里卡、谁负载高、风险闭环了吗。", "surface": "管理看板 + 执行控制台"},
        {"role": "项目负责人", "need": "项目状态、阻塞、owner、下一里程碑。", "surface": "项目状态单 + 项目进展卡"},
        {"role": "汇报者", "need": "先讲结论，再讲依据，再讲下一步。", "surface": "结论总览 + 报告中心稿"},
    ]


def _safety_rules() -> List[str]:
    return [
        "默认只读：采集和分析不写回钉钉。",
        "写回动作必须 preview_only：发消息、建待办、写日志、DING 都要人工确认。",
        "同事画像只描述工作协作事实，不做隐私、人格或人事裁决。",
        "每个结论都要能追溯到证据或报告来源。",
        "系统功能和本次结果分开展示，避免把 demo 页面误当产品能力本身。",
    ]


def _commands(run_dir: Path) -> List[str]:
    r = str(run_dir)
    return [
        f'PYTHONPATH=src python3 -m dingmemo full-suite --run-dir "{r}" --query "一周专业工作审计" --search-query "BI Agent" --search-limit 12',
        f'PYTHONPATH=src python3 -m dingmemo actionable-workpack --run-dir "{r}"',
        f'PYTHONPATH=src python3 -m dingmemo briefing-report --run-dir "{r}"',
        f'PYTHONPATH=src python3 -m dingmemo system-console --run-dir "{r}"',
    ]


def _links(reports: Path) -> List[Dict[str, str]]:
    candidates = [
        ("dingmemo_home.html", "总入口", "区分系统功能和本次结果"),
        ("system_console.html", "系统能力", "产品能力、流程、安全、命令"),
        ("briefing_report.html", "分析报告", "结论、工作包、证据明细"),
        ("maturity_operating_system.html", "成熟项目体系", "能力域、分层架构、质量门禁"),
        ("actionable_workpack.html", "执行清单", "今日简报、待办 CSV、跟进消息草稿"),
        ("narrative_summary.html", "结论总览", "前因后果、进度、决策点"),
        ("boss_workbench.html", "管理看板", "组织协作、项目状态、执行控制"),
        ("employee_workbench.html", "个人工作台", "今日卡片、聚焦收件箱"),
        ("professional_audit.html", "数据审计", "证据流水、人员负载、渠道承载"),
        ("entity_network.html", "关系图", "人/项目/组织/风险关系"),
    ]
    return [{"href": name, "title": title, "desc": desc} for name, title, desc in candidates if (reports / name).exists() or name in {"dingmemo_home.html", "system_console.html"}]


def _capability_card(x: SystemCapability) -> str:
    return f'''<article class="card"><span>{escape(x.status)}</span><h3>{escape(x.name)}</h3><p>{escape(x.user_value)}</p><h4>输入</h4><p>{escape(' / '.join(x.inputs))}</p><h4>输出</h4><p>{escape(' / '.join(x.outputs))}</p><h4>下一步</h4><p>{escape(x.next_step)}</p></article>'''


def _flow_card(x: SystemWorkflow, idx: int) -> str:
    return f'''<article><b>{idx}</b><h3>{escape(x.step)}</h3><p>{escape(x.purpose)}</p><em>{escape(' / '.join(x.artifacts))}</em></article>'''


def _home_css() -> str:
    return """
:root{--ink:#10221d;--muted:#60736a;--paper:#f5ead5;--card:#fffaf0;--green:#255d4e;--amber:#b76f16;--red:#96351f;--shadow:0 28px 90px rgba(54,39,14,.16)}*{box-sizing:border-box}body{margin:0;font-family:'Avenir Next','PingFang SC',sans-serif;color:var(--ink);background:linear-gradient(135deg,#fbf3e2,#e3cba5 58%,#d8e7d8)}body:before{content:"";position:fixed;inset:0;background:radial-gradient(circle at 9% 8%,rgba(183,111,22,.24),transparent 32rem),radial-gradient(circle at 90% 16%,rgba(37,93,78,.22),transparent 32rem);pointer-events:none}.wrap{position:relative;width:min(1240px,calc(100% - 34px));margin:auto;padding:70px 0}header span{color:var(--amber);font-weight:900;letter-spacing:.14em;text-transform:uppercase}h1{font-family:'Songti SC',serif;font-size:clamp(56px,8vw,108px);line-height:.88;letter-spacing:-.075em;margin:14px 0 20px}header p{font-size:21px;line-height:1.75;color:var(--muted);max-width:880px}.split{display:grid;grid-template-columns:1fr 1fr;gap:18px;margin:36px 0}.door{display:block;text-decoration:none;color:var(--ink);min-height:360px;border-radius:36px;padding:28px;background:rgba(255,250,240,.88);border:1px solid rgba(16,34,29,.1);box-shadow:var(--shadow);transition:.2s}.door:hover{transform:translateY(-4px)}.door small{font-weight:900;color:var(--amber);letter-spacing:.14em;text-transform:uppercase}.door h2{font-family:'Songti SC',serif;font-size:54px;letter-spacing:-.05em;margin:24px 0 16px}.door p{color:var(--muted);line-height:1.7;font-size:18px}.door em{display:inline-flex;margin-top:26px;border-radius:999px;padding:9px 12px;background:rgba(37,93,78,.1);color:var(--green);font-style:normal;font-weight:900}.metrics,.links{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}.mini,.links a{background:rgba(255,250,240,.86);border:1px solid rgba(16,34,29,.09);border-radius:22px;padding:16px;text-decoration:none;color:var(--ink)}.mini b{display:block;font-family:'Songti SC',serif;font-size:38px;color:var(--green)}.mini span,.links span{color:var(--muted);font-size:13px}.links b{display:block;margin-bottom:4px}h2{font-family:'Songti SC',serif;font-size:42px;letter-spacing:-.05em}@media(max-width:860px){.split,.metrics,.links{grid-template-columns:1fr}}
"""


def _system_css() -> str:
    return """
:root{--ink:#10221d;--muted:#60736a;--paper:#f6ecd8;--card:#fffaf0;--green:#255d4e;--amber:#b76f16;--red:#96351f;--shadow:0 24px 80px rgba(54,39,14,.14)}*{box-sizing:border-box}body{margin:0;font-family:'Avenir Next','PingFang SC',sans-serif;color:var(--ink);background:#f4ead6}.layout{display:grid;grid-template-columns:320px 1fr;min-height:100vh}aside{position:sticky;top:0;height:100vh;background:#17352d;color:#fff;padding:28px;overflow:auto}aside a{color:#dfeee6;text-decoration:none;display:block;margin:10px 0}aside h1{font-family:'Songti SC',serif;font-size:40px;line-height:1;letter-spacing:-.05em}aside p{color:#bfd0c7;line-height:1.6}nav{margin-top:28px}nav a{padding:10px 12px;border-radius:14px;background:rgba(255,255,255,.08)}.content{padding:34px;width:min(1120px,100%)}header{background:linear-gradient(135deg,#fffaf0,#ead2aa);border-radius:34px;padding:28px;box-shadow:var(--shadow)}header span{color:var(--amber);font-weight:900;letter-spacing:.14em;text-transform:uppercase}h2{font-family:'Songti SC',serif;font-size:clamp(34px,5vw,66px);line-height:.95;letter-spacing:-.06em;margin:12px 0 18px}h3,h4{margin:0}p,li{color:var(--muted);line-height:1.65}.metrics{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin-top:20px}.metric,.card,.panel,.flow article,.role,.link{background:rgba(255,250,240,.9);border:1px solid rgba(16,34,29,.1);border-radius:24px;padding:18px}.metric b{display:block;font-family:'Songti SC',serif;font-size:34px;color:var(--green)}.metric span{font-size:12px;color:var(--muted);font-weight:900}section{margin:32px 0}.grid{display:grid;grid-template-columns:repeat(2,1fr);gap:14px}.card span{display:inline-flex;border-radius:999px;background:rgba(37,93,78,.1);color:var(--green);padding:6px 9px;font-size:12px;font-weight:900;margin-bottom:10px}.card h3{font-size:22px;margin-bottom:8px}.card h4{font-size:12px;color:var(--amber);letter-spacing:.1em;text-transform:uppercase;margin-top:14px}.flow{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}.flow b{display:grid;place-items:center;width:38px;height:38px;border-radius:999px;background:var(--green);color:#fff}.flow em{color:var(--amber);font-style:normal;font-weight:900}.commands pre{white-space:pre-wrap;background:#10221d;color:#e8f4ed;border-radius:18px;padding:16px}.links{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}.link{text-decoration:none;color:var(--ink)}.link b{display:block}.link span{color:var(--muted);font-size:13px}@media(max-width:980px){.layout{grid-template-columns:1fr}aside{position:relative;height:auto}.metrics,.grid,.flow,.links{grid-template-columns:1fr}}
"""
