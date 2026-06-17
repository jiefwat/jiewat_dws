import json
from dataclasses import dataclass, field
from html import escape
from pathlib import Path
from typing import Dict, List, Optional

from .report_io import to_dict, write_json_html


@dataclass
class ReferenceProject:
    name: str
    repo_url: str
    category: str
    core_patterns: List[str]
    dingmemo_takeaways: List[str]


@dataclass
class ProductCapability:
    key: str
    title: str
    inspired_by: List[str]
    dingmemo_mapping: str
    status: str
    maturity: int
    evidence: List[str] = field(default_factory=list)
    gaps: List[str] = field(default_factory=list)
    next_actions: List[str] = field(default_factory=list)


@dataclass
class ProductPrinciple:
    title: str
    description: str


@dataclass
class AssistantBenchmarkReport:
    run_dir: str
    reference_projects: List[ReferenceProject]
    product_principles: List[ProductPrinciple]
    capabilities: List[ProductCapability]
    executive_assessment: List[str]
    implementation_backlog: List[str]
    maturity_score: int


REFERENCE_PROJECTS = [
    ReferenceProject(
        name="Khoj",
        repo_url="https://github.com/khoj-ai/khoj",
        category="个人 AI / 私有知识助手",
        core_patterns=[
            "把个人文档、网页、GitHub、图片等知识源聚合成可搜索上下文",
            "用长期记忆和会话上下文支撑持续助理，而不是一次性问答",
            "强调自托管与本地优先，降低企业/个人数据外泄风险",
        ],
        dingmemo_takeaways=[
            "DingMemo 要把钉钉聊天、文档、听记、待办都归入同一个证据索引",
            "项目、人员、风险和决策应跨天沉淀为长期记忆",
        ],
    ),
    ReferenceProject(
        name="Open Interpreter",
        repo_url="https://github.com/OpenInterpreter/open-interpreter",
        category="可执行个人助理 / Computer use",
        core_patterns=[
            "让助手可以调用本地工具完成真实任务，而不是只输出建议",
            "执行前保持可解释、可中止、可审计的安全边界",
            "把自然语言意图转换成可运行命令和操作计划",
        ],
        dingmemo_takeaways=[
            "DingMemo 的写回钉钉能力必须先产出 preview_only 写回队列",
            "每次发消息、建待办、更新文档都要有目标、影响范围和审计记录",
        ],
    ),
    ReferenceProject(
        name="AnythingLLM",
        repo_url="https://github.com/Mintplex-Labs/anything-llm",
        category="Workspace RAG / 多工作区知识库",
        core_patterns=[
            "按 workspace 组织知识、会话和模型配置",
            "提供连接器、文档集合、检索问答和权限隔离",
            "让非技术用户用统一界面管理企业知识源",
        ],
        dingmemo_takeaways=[
            "一周运行应只是 workspace 的一个切片，项目/组织/个人需要独立空间视图",
            "不同项目要能拥有自己的证据集、检索结果、风险账本和追踪周期",
        ],
    ),
    ReferenceProject(
        name="Open WebUI",
        repo_url="https://github.com/open-webui/open-webui",
        category="助理 UX / 多模型与工具入口",
        core_patterns=[
            "用成熟界面承载聊天、知识、工具、模型和用户管理",
            "强调本地部署、多模型适配和插件化工具扩展",
            "把复杂 AI 能力包装成普通用户可理解的工作台",
        ],
        dingmemo_takeaways=[
            "DingMemo 不能只输出静态报告，还需要角色化入口：老板视图、PM 视图、个人日程视图",
            "界面必须明确证据、结论、下一步动作之间的关系",
        ],
    ),
    ReferenceProject(
        name="Dify",
        repo_url="https://github.com/langgenius/dify",
        category="Agent Workflow / LLMOps",
        core_patterns=[
            "用工作流、Agent、知识库、观测和评测管理 LLM 应用",
            "把 prompt、工具、模型、变量和输出结构产品化",
            "强调部署后的可观测、可评估、可迭代",
        ],
        dingmemo_takeaways=[
            "DingMemo 需要把采集、归一化、审计、检索、写回拆成可评测流水线",
            "每次运行都要留下质量评分、数据缺口和可复现输入输出",
        ],
    ),
    ReferenceProject(
        name="mem0",
        repo_url="https://github.com/mem0ai/mem0",
        category="Agent Memory / 长期记忆层",
        core_patterns=[
            "从对话与事件中抽取偏好、事实和关系并形成长期记忆",
            "支持跨会话召回，使 Agent 越用越懂用户",
            "记忆需要可更新、可删除、可追溯来源",
        ],
        dingmemo_takeaways=[
            "人的画像不能只看一天，要沉淀稳定偏好、项目角色、团队协作和风险模式",
            "长期记忆必须保留证据来源，避免把一次噪声固化成标签",
        ],
    ),
    ReferenceProject(
        name="AutoGPT",
        repo_url="https://github.com/Significant-Gravitas/AutoGPT",
        category="自主任务循环 / Agent 平台",
        core_patterns=[
            "把目标拆成计划、工具调用、观察、下一步的循环",
            "任务执行需要状态管理、失败恢复和人工接管",
            "复杂目标要有明确停止条件和结果验收",
        ],
        dingmemo_takeaways=[
            "DingMemo 应把‘分析完’变成‘生成可跟进工作包’，并跟踪是否闭环",
            "风险升级、会议准备、周报草稿可以成为可恢复的 Agent 任务",
        ],
    ),
    ReferenceProject(
        name="Microsoft AutoGen",
        repo_url="https://github.com/microsoft/autogen",
        category="多 Agent 协作 / Agent 编排",
        core_patterns=[
            "用不同角色 Agent 协作完成复杂任务",
            "通过消息、工具和状态组织多代理交互",
            "适合把研究、规划、执行、审计拆给不同专家角色",
        ],
        dingmemo_takeaways=[
            "DingMemo 可拆成审计员、项目经理、组织分析师、执行秘书、数据质检员",
            "同一份钉钉证据应被多角色交叉解读，减少单角度误判",
        ],
    ),
]


CAPABILITY_LIBRARY = [
    {
        "key": "unified_context",
        "title": "统一工作上下文层",
        "inspired_by": ["Khoj", "AnythingLLM", "Open WebUI"],
        "mapping": "把聊天、文档、会议、待办、组织关系归一为 Evidence Record，并支持按项目/人/组织重组。",
        "evidence_files": ["professional_audit.json", "entity_network.json", "search_index_report.json"],
        "gaps": ["需要补齐更稳定的会话元数据、文档正文、附件和权限继承", "需要从一次 run 升级为 workspace 级数据目录"],
        "next": ["设计 Evidence Record schema v2", "把 raw/enriched/evidence 统一写入 SQLite/FTS 表"],
    },
    {
        "key": "evidence_first_analysis",
        "title": "证据优先的数据审计",
        "inspired_by": ["Dify", "AnythingLLM"],
        "mapping": "所有结论必须引用项目、人员、来源、文本和 raw_ref，避免空泛总结。",
        "evidence_files": ["professional_audit.json", "professional_analysis.json"],
        "gaps": ["证据强度还未区分一手事实、转述、截图、机器人消息", "缺少反证和冲突证据的并列展示"],
        "next": ["新增 evidence_strength 和 contradiction 检测", "在 HTML 中加入依据中心时间线"],
    },
    {
        "key": "long_term_memory",
        "title": "跨天长期记忆与画像",
        "inspired_by": ["mem0", "Khoj"],
        "mapping": "从多次运行中沉淀人、项目、偏好、风险、决策与里程碑，形成可召回记忆。",
        "evidence_files": ["long_memory.json"],
        "gaps": ["当前长期记忆还偏项目计数，缺少可编辑的人物事实卡和遗忘机制", "缺少跨周趋势对比"],
        "next": ["建立 people_memory.jsonl / project_memory.jsonl", "为每条记忆保留来源证据和更新时间"],
    },
    {
        "key": "agentic_execution",
        "title": "可控写回与执行秘书",
        "inspired_by": ["Open Interpreter", "AutoGPT"],
        "mapping": "把分析结果变成待确认动作：发 DING、建待办、写周报、准备会议 brief，但默认只预览。",
        "evidence_files": ["execution_queue.json", "action_ledger.json"],
        "gaps": ["还没有交互式批准/拒绝/修改动作的界面", "未形成失败恢复与执行回执"],
        "next": ["新增 action approval HTML", "为每个动作写 audit event 和 recovery plan"],
    },
    {
        "key": "workflow_observability",
        "title": "流水线观测与评测",
        "inspired_by": ["Dify", "AutoGPT"],
        "mapping": "每次 run 输出采集覆盖、质量评分、空数据原因、搜索索引规模和分析缺口。",
        "evidence_files": ["run_evaluation.json", "inspection.json", "search_index_report.json"],
        "gaps": ["评分仍偏规则化，缺少人工验收样本集", "未展示各数据源的 dws 错误/耗时/重试情况"],
        "next": ["增加 golden questions 回归集", "记录每个 dws 命令耗时和错误码"],
    },
    {
        "key": "multi_role_agents",
        "title": "多角色交叉分析",
        "inspired_by": ["Microsoft AutoGen", "AutoGPT"],
        "mapping": "用项目经理、组织分析师、风控审计员、执行秘书、数据质检员多视角分析同一批证据。",
        "evidence_files": ["multi_angle.json", "professional_analysis.json", "professional_audit.json"],
        "gaps": ["角色之间还没有显式争议/一致性检查", "缺少角色输出的评分与合并器"],
        "next": ["新增 role_opinions.json", "用投票/反驳机制合并项目结论"],
    },
    {
        "key": "workspace_ux",
        "title": "工作台式 UX 与导航",
        "inspired_by": ["Open WebUI", "AnythingLLM"],
        "mapping": "把项目、人员、关系图、审计证据、写回队列、搜索入口组织成统一工作台。",
        "evidence_files": ["executive_dashboard.html", "entity_network.html", "professional_audit.html"],
        "gaps": ["当前仍是多张静态 HTML，缺少统一导航、筛选、全文搜索和角色入口", "缺少可点击证据详情抽屉"],
        "next": ["生成 index.html 作为运行门户", "在报告间建立互链和 query 参数过滤"],
    },
    {
        "key": "proactive_briefing",
        "title": "主动 Brief 与下一步建议",
        "inspired_by": ["Khoj", "AutoGPT", "Open Interpreter"],
        "mapping": "在早会、项目会、周报前自动整理摘要、风险、需要找的人、待确认问题。",
        "evidence_files": ["meeting_brief.json", "action_ledger.json", "professional_audit.json"],
        "gaps": ["当前能生成 brief，但还没有按日历自动触发", "缺少对负责人可执行话术的生成和确认"],
        "next": ["接入日历触发器生成 meeting packet", "为每个风险生成一条可确认沟通草稿"],
    },
]


PRODUCT_PRINCIPLES = [
    ProductPrinciple("证据大于摘要", "任何画像、项目进展和风险判断都必须能追溯到具体来源，不能只给漂亮结论。"),
    ProductPrinciple("先只读，后确认写回", "个人助手可以很强，但默认不能擅自替用户发消息、建待办或改文档。"),
    ProductPrinciple("以工作对象组织，而非以数据源组织", "用户关心人、项目、组织、任务和风险，不关心证据来自哪个 API。"),
    ProductPrinciple("长期记忆必须可编辑", "画像和项目记忆会影响判断，需要保留来源、更新时间、置信度和删除入口。"),
    ProductPrinciple("每次运行都要可复盘", "采集范围、数据缺口、质量评分、错误和生成物路径必须留痕。"),
]


def build_assistant_benchmark(run_dir: Optional[Path] = None) -> AssistantBenchmarkReport:
    run_path = Path(run_dir) if run_dir else Path("")
    reports_dir = run_path / "reports" if run_dir else None
    capabilities = [_build_capability(item, reports_dir) for item in CAPABILITY_LIBRARY]
    score = round(sum(item.maturity for item in capabilities) / len(capabilities)) if capabilities else 0
    assessment = _executive_assessment(capabilities, score, bool(run_dir))
    backlog = _backlog(capabilities)
    return AssistantBenchmarkReport(
        run_dir=str(run_path) if run_dir else "",
        reference_projects=REFERENCE_PROJECTS,
        product_principles=PRODUCT_PRINCIPLES,
        capabilities=capabilities,
        executive_assessment=assessment,
        implementation_backlog=backlog,
        maturity_score=score,
    )


def write_assistant_benchmark_outputs(report: AssistantBenchmarkReport, out_dir: Path) -> List[Path]:
    return write_json_html(out_dir, "github_assistant_benchmark", report, render_assistant_benchmark_html(report))


def write_assistant_benchmark_outputs_for_run(report: AssistantBenchmarkReport, run_dir: Path) -> List[Path]:
    return write_assistant_benchmark_outputs(report, Path(run_dir) / "reports")


def render_assistant_benchmark_html(report: AssistantBenchmarkReport) -> str:
    refs = "".join(_reference_card(item) for item in report.reference_projects)
    principles = "".join(f"<li><b>{escape(p.title)}</b>：{escape(p.description)}</li>" for p in report.product_principles)
    caps = "".join(_capability_card(item) for item in report.capabilities)
    assessment = "".join(f"<li>{escape(item)}</li>" for item in report.executive_assessment)
    backlog = "".join(f"<li>{escape(item)}</li>" for item in report.implementation_backlog[:12])
    rows = "".join(_capability_row(item) for item in report.capabilities)
    return f'''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>DingMemo GitHub 个人助手对标</title><style>{_css()}</style></head><body><main class="wrap"><header><span class="pill">GitHub Assistant Benchmark · 8 repos</span><h1>个人助手能力对标与落地路线</h1><p>这不是“竞品罗列”，而是把 GitHub 上成熟个人助手 / Agent / RAG / Memory 项目的可复用模式，映射成 DingMemo 应该补齐的产品能力。</p><div class="score"><b>{report.maturity_score}</b><span>当前产品化成熟度</span></div></header><section class="hero"><div><h2>结论</h2><ul>{assessment}</ul></div><div><h2>产品原则</h2><ul>{principles}</ul></div></section><section><div class="section-head"><h2>能力雷达</h2><p>每一项都给出当前状态、证据、缺口和下一步动作。</p></div><table><thead><tr><th>能力</th><th>成熟度</th><th>状态</th><th>灵感来源</th><th>下一步</th></tr></thead><tbody>{rows}</tbody></table></section><section><div class="section-head"><h2>DingMemo 应吸收的 8 个精华模块</h2><p>这些模块会直接进入后续开发 backlog，而不是停留在报告里。</p></div><div class="grid caps">{caps}</div></section><section><div class="section-head"><h2>GitHub 项目样本</h2><p>覆盖个人知识助手、可执行助手、Workspace RAG、助理 UX、Workflow、Memory、自主 Agent 与多 Agent。</p></div><div class="grid refs">{refs}</div></section><section class="panel"><h2>实施 Backlog</h2><ol>{backlog}</ol></section></main></body></html>'''


def _build_capability(item: Dict[str, object], reports_dir: Optional[Path]) -> ProductCapability:
    expected = list(item["evidence_files"])
    existing = []
    if reports_dir:
        for name in expected:
            if (reports_dir / name).exists():
                existing.append(name)
    if not reports_dir:
        status = "对标设计"
        maturity = 45
        evidence = ["未绑定具体 run；按 DingMemo 目标能力评估"]
    elif len(existing) == len(expected):
        status = "已落地但需打磨"
        maturity = 78
        evidence = [f"已生成 {name}" for name in existing]
    elif existing:
        status = "部分落地"
        maturity = 58
        evidence = [f"已生成 {name}" for name in existing]
    else:
        status = "待建设"
        maturity = 25
        evidence = ["当前 run 未发现对应报告"]
    return ProductCapability(
        key=str(item["key"]),
        title=str(item["title"]),
        inspired_by=list(item["inspired_by"]),
        dingmemo_mapping=str(item["mapping"]),
        status=status,
        maturity=maturity,
        evidence=evidence,
        gaps=list(item["gaps"]),
        next_actions=list(item["next"]),
    )


def _executive_assessment(capabilities: List[ProductCapability], score: int, has_run: bool) -> List[str]:
    strong = [c.title for c in capabilities if c.maturity >= 70]
    weak = [c.title for c in capabilities if c.maturity < 60]
    lines = [
        f"本次对标 8 个 GitHub 项目，抽象出 {len(capabilities)} 个 DingMemo 应落地的个人助手核心能力，当前成熟度 {score}/100。",
        "DingMemo 的差异化不是通用聊天机器人，而是基于钉钉真实工作留痕的证据审计、项目还原、人员画像和可控执行。",
    ]
    if has_run and strong:
        lines.append(f"已经具备雏形的能力：{'、'.join(strong[:4])}；下一阶段重点是把静态报告变成可检索、可确认、可写回的工作台。")
    if weak:
        lines.append(f"短板集中在：{'、'.join(weak[:4])}，这些决定它能否从分析工具升级为真正的个人工作 Agent。")
    lines.append("最终产品形态应是：早会前给 brief，项目会上给依据中心，风险出现时给升级建议，用户确认后再写回钉钉。")
    return lines


def _backlog(capabilities: List[ProductCapability]) -> List[str]:
    items: List[str] = []
    priority = 1
    for cap in sorted(capabilities, key=lambda x: x.maturity):
        for action in cap.next_actions[:2]:
            items.append(f"P{0 if cap.maturity < 60 else 1}.{priority} {cap.title}：{action}")
            priority += 1
    return items


def _reference_card(item: ReferenceProject) -> str:
    patterns = "".join(f"<li>{escape(x)}</li>" for x in item.core_patterns)
    takeaways = "".join(f"<li>{escape(x)}</li>" for x in item.dingmemo_takeaways)
    return f'''<article class="card ref"><h3>{escape(item.name)}</h3><a href="{escape(item.repo_url)}">{escape(item.repo_url)}</a><p class="cat">{escape(item.category)}</p><h4>精华</h4><ul>{patterns}</ul><h4>落到 DingMemo</h4><ul>{takeaways}</ul></article>'''


def _capability_card(item: ProductCapability) -> str:
    evidence = "".join(f"<li>{escape(x)}</li>" for x in item.evidence)
    gaps = "".join(f"<li>{escape(x)}</li>" for x in item.gaps)
    actions = "".join(f"<li>{escape(x)}</li>" for x in item.next_actions)
    sources = "、".join(item.inspired_by)
    return f'''<article class="card cap"><div class="meter"><b style="width:{item.maturity}%"></b></div><h3>{escape(item.title)}</h3><p class="cat">{escape(item.status)} · {item.maturity}/100 · {escape(sources)}</p><p>{escape(item.dingmemo_mapping)}</p><h4>当前证据</h4><ul>{evidence}</ul><h4>缺口</h4><ul>{gaps}</ul><h4>下一步</h4><ul>{actions}</ul></article>'''


def _capability_row(item: ProductCapability) -> str:
    sources = "、".join(item.inspired_by)
    next_action = item.next_actions[0] if item.next_actions else "继续打磨"
    return f"<tr><td>{escape(item.title)}</td><td><b>{item.maturity}</b></td><td>{escape(item.status)}</td><td>{escape(sources)}</td><td>{escape(next_action)}</td></tr>"


def _css() -> str:
    return """
:root{--ink:#13201b;--muted:#63746d;--paper:#f5ead5;--card:#fffaf0;--green:#255d4e;--blue:#284f73;--amber:#b76f16;--red:#98351f;--line:#dfcaab;--shadow:0 24px 70px rgba(64,44,16,.13)}*{box-sizing:border-box}body{margin:0;font-family:'Avenir Next','PingFang SC',sans-serif;color:var(--ink);background:linear-gradient(145deg,#f9f1df 0%,#ead7b8 55%,#d4e1d3 100%)}body:before{content:"";position:fixed;inset:0;background:radial-gradient(circle at 9% 8%,rgba(183,111,22,.22),transparent 30rem),radial-gradient(circle at 90% 13%,rgba(37,93,78,.22),transparent 28rem),repeating-linear-gradient(90deg,rgba(19,32,27,.035) 0 1px,transparent 1px 86px);pointer-events:none}.wrap{position:relative;width:min(1280px,calc(100% - 34px));margin:auto}header{padding:64px 0 28px;display:grid;grid-template-columns:1fr 220px;gap:24px;align-items:end}.pill{display:inline-flex;border:1px solid rgba(183,111,22,.35);background:rgba(255,226,166,.5);border-radius:999px;padding:8px 12px;font-size:12px;font-weight:900;color:#70410d}h1,h2,h3,h4{margin:0}h1{font-family:'Songti SC',serif;font-size:clamp(46px,7vw,90px);letter-spacing:-.07em;line-height:.92;margin:14px 0 16px}header p{font-size:19px;line-height:1.75;color:var(--muted);max-width:880px}.score{background:var(--card);border:1px solid rgba(19,32,27,.1);border-radius:34px;box-shadow:var(--shadow);padding:24px;text-align:center}.score b{display:block;font-family:'Songti SC',serif;font-size:72px;color:var(--green);line-height:.9}.score span{font-weight:900;color:var(--muted)}section{padding:24px 0}.hero{display:grid;grid-template-columns:1fr 1fr;gap:16px}.hero>div,.panel,.card{background:rgba(255,250,240,.88);border:1px solid rgba(19,32,27,.1);border-radius:28px;box-shadow:var(--shadow);padding:22px}.section-head{display:flex;justify-content:space-between;gap:20px;align-items:end;margin:10px 0 14px}.section-head p{color:var(--muted);max-width:620px;line-height:1.6}.grid{display:grid;grid-template-columns:repeat(2,1fr);gap:16px}.refs{grid-template-columns:repeat(4,1fr)}h2{font-family:'Songti SC',serif;font-size:clamp(30px,4vw,50px);letter-spacing:-.05em}h3{font-size:22px}h4{font-size:13px;color:var(--amber);letter-spacing:.08em;text-transform:uppercase;margin-top:16px}.cat{color:var(--muted);font-weight:800}a{color:var(--blue);word-break:break-all}ul,ol{padding-left:20px;line-height:1.65;color:var(--muted)}li{margin:7px 0}table{width:100%;border-collapse:collapse;background:rgba(255,250,240,.82);border-radius:24px;overflow:hidden;box-shadow:var(--shadow)}th,td{text-align:left;border-bottom:1px solid rgba(19,32,27,.08);padding:13px 14px;vertical-align:top}th{font-size:12px;text-transform:uppercase;letter-spacing:.08em;color:var(--green);background:rgba(37,93,78,.08)}td{color:var(--muted)}td b{color:var(--ink)}.meter{height:12px;background:rgba(19,32,27,.08);border-radius:999px;overflow:hidden;margin-bottom:14px}.meter b{display:block;height:100%;border-radius:999px;background:linear-gradient(90deg,var(--green),var(--amber))}.cap p{color:var(--ink);line-height:1.65}@media(max-width:1100px){.refs{grid-template-columns:repeat(2,1fr)}}@media(max-width:820px){header,.hero,.grid,.refs{grid-template-columns:1fr}.section-head{display:block}}
"""


def report_to_dict(report: AssistantBenchmarkReport) -> Dict[str, object]:
    return to_dict(report)
