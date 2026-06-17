import json
from dataclasses import dataclass, field
from html import escape
from pathlib import Path
from typing import Any, Dict, List

from .report_io import to_dict, write_json_html


@dataclass
class DwsProductCapability:
    name: str
    tool_count: int
    read_tools: int
    write_tools: int
    risk_level: str
    examples: List[str] = field(default_factory=list)


@dataclass
class DwsCapabilityDomain:
    name: str
    thesis: str
    products: List[DwsProductCapability] = field(default_factory=list)
    can_read: List[str] = field(default_factory=list)
    can_write: List[str] = field(default_factory=list)
    agent_value: str = ""


@dataclass
class DwsAgentScenario:
    name: str
    user_value: str
    data_sources: List[str]
    actions: List[str]
    human_controls: List[str]
    maturity: str


@dataclass
class DwsCapabilityRadar:
    summary: Dict[str, int]
    domains: List[DwsCapabilityDomain]
    scenarios: List[DwsAgentScenario]
    safety_rules: List[str]
    next_experiments: List[str]


DOMAIN_RULES = [
    ("沟通现场", ["群聊", "im", "机器人", "DING"], "还原消息上下文、@我、群内推进、机器人告警和跨人协作。"),
    ("组织与人员", ["contact", "通讯录", "aisearch"], "把人、部门、共同群、职责、上下级和团队协作变成工作实体。"),
    ("项目知识", ["文档", "doc", "wiki", "钉盘", "drive", "sheet", "AI 表格", "表格"], "把文档、知识库、表格、多维表变成项目证据和结构化资产。"),
    ("会议与时间", ["日历", "AI听记", "听记", "live"], "从日程、会议纪要、转写、待办和时间冲突里恢复决策链。"),
    ("流程与交付", ["待办", "OA审批", "审批", "日志", "考勤"], "把审批、待办、日志、考勤转成执行状态、合规信号和交付闭环。"),
    ("对外沟通", ["mail", "邮箱"], "把邮件线程、附件、草稿和模板纳入客户/外部事项跟踪。"),
    ("平台构建", ["aiapp", "开放平台", "devdoc"], "用 AI 应用、开放平台文档和错误码搜索支撑 Agent 自我搭建与调试。"),
]

WRITE_HINTS = ("create", "send", "update", "delete", "remove", "add", "approve", "reject", "recall", "move", "upload", "append", "modify", "insert", "reply")
READ_HINTS = ("list", "get", "search", "query", "download", "export")


def build_dws_capability_radar(schema: Dict[str, Any]) -> DwsCapabilityRadar:
    products_raw = [p for p in schema.get("products", []) if isinstance(p, dict)]
    products = [_product(p) for p in products_raw]
    domains = _domains(products)
    summary = {
        "products": len(products),
        "tools": sum(p.tool_count for p in products),
        "read_tools": sum(p.read_tools for p in products),
        "write_tools": sum(p.write_tools for p in products),
        "domains": len([d for d in domains if d.products]),
        "scenarios": 10,
    }
    scenarios = _scenarios(domains)
    summary["scenarios"] = len(scenarios)
    return DwsCapabilityRadar(
        summary=summary,
        domains=domains,
        scenarios=scenarios,
        safety_rules=[
            "所有写动作先预览、再人工确认、最后才调用 dws；默认不自动发送、不删除、不审批。",
            "人员画像只使用工作事实：项目、会议、消息、待办、文档、审批，不做私人生活或人格判断。",
            "任何结论必须能回到 EvidenceRecord：来源、时间、参与人、原始引用、清洗后的业务文本。",
            "跨群/单聊/文档的推断必须标注置信度；缺证据时显示为待确认，而不是管理结论。",
            "批量操作限流，单批不超过 30 条；高风险动作必须二次确认和本地审计。",
        ],
        next_experiments=[
            "项目进展分析：输入项目名，自动拉群聊、文档、会议、待办、审批，输出阶段进度、风险和行动闭环。",
            "管理早报：每天 09:00 汇总红灯项目、关键人负载、昨天关闭/未关闭事项，只生成草稿。",
            "会议后执行 Agent：从日程和 AI 听记抽取决策、owner、截止时间，自动生成待办草稿。",
            "人员协作 Agent：围绕一个人还原一周协作网络、参与项目、被依赖事项和需要支持的地方。",
            "知识沉淀 Agent：把群聊里的最终结论写成钉钉文档草稿，并关联证据和后续待办。",
            "客户/外部事项 Agent：把邮件、会议、文档、待办合并成客户跟进状态和风险清单。",
        ],
    )


def write_dws_capability_radar_outputs(radar: DwsCapabilityRadar, out_dir: Path):
    return write_json_html(out_dir, "dws_capability_radar", radar, render_dws_capability_radar_html(radar))


def render_dws_capability_radar_html(radar: DwsCapabilityRadar) -> str:
    cards = "".join(
        f"<article class='card'><h3>{escape(d.name)}</h3><p>{escape(d.thesis)}</p><b>{len(d.products)} 个产品</b><div class='chips'>{''.join(f'<span>{escape(p.name)} · {p.tool_count}</span>' for p in d.products[:8])}</div><h4>可读</h4><p>{escape('；'.join(d.can_read[:4]) or '待发现')}</p><h4>可写</h4><p>{escape('；'.join(d.can_write[:4]) or '默认禁用')}</p><em>{escape(d.agent_value)}</em></article>"
        for d in radar.domains if d.products
    )
    scenarios = "".join(
        f"<article class='scenario'><header><h3>{escape(s.name)}</h3><span>{escape(s.maturity)}</span></header><p>{escape(s.user_value)}</p><dl><dt>数据源</dt><dd>{escape('、'.join(s.data_sources))}</dd><dt>可执行</dt><dd>{escape('、'.join(s.actions))}</dd><dt>人工控制</dt><dd>{escape('、'.join(s.human_controls))}</dd></dl></article>"
        for s in radar.scenarios
    )
    rules = "".join(f"<li>{escape(x)}</li>" for x in radar.safety_rules)
    experiments = "".join(f"<li>{escape(x)}</li>" for x in radar.next_experiments)
    metrics = "".join(f"<div><b>{escape(str(v))}</b><span>{escape(k)}</span></div>" for k, v in radar.summary.items())
    return f"""<!doctype html><html lang='zh-CN'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width, initial-scale=1'><title>企业系统能力</title><style>{_css()}</style></head><body><main><section class='hero'><p class='eyebrow'>DingMemo Work OS</p><h1>企业系统能力</h1><p class='lead'>从钉钉连接能力出发：哪些能读、哪些能写、哪些能组成真正可用的工作流。</p><div class='metrics'>{metrics}</div></section><section><h2>能力域</h2><div class='grid'>{cards}</div></section><section><h2>应用场景</h2><div class='scenario-grid'>{scenarios}</div></section><section class='two'><div><h2>安全边界</h2><ul>{rules}</ul></div><div><h2>下一批验证</h2><ul>{experiments}</ul></div></section></main></body></html>"""


def _product(item: Dict[str, Any]) -> DwsProductCapability:
    name = str(item.get("name") or item.get("product") or item.get("id") or "unknown")
    tools = [t for t in (item.get("tools") or []) if isinstance(t, dict)]
    read = 0
    write = 0
    examples = []
    for tool in tools:
        tname = str(tool.get("name") or tool.get("canonical_name") or tool.get("id") or "")
        desc = str(tool.get("description") or tool.get("desc") or "")
        lower = tname.lower()
        if any(lower.startswith(h) or f"_{h}_" in lower for h in WRITE_HINTS):
            write += 1
        if any(lower.startswith(h) or f"_{h}_" in lower for h in READ_HINTS):
            read += 1
        if len(examples) < 4:
            examples.append(f"{tname}: {desc[:50]}")
    risk = "高" if write >= read and write > 0 else "中" if write else "低"
    return DwsProductCapability(name=name, tool_count=len(tools), read_tools=read, write_tools=write, risk_level=risk, examples=examples)


def _domains(products: List[DwsProductCapability]) -> List[DwsCapabilityDomain]:
    domains: List[DwsCapabilityDomain] = []
    used = set()
    for name, keywords, thesis in DOMAIN_RULES:
        matched = [p for p in products if any(k.lower() in p.name.lower() for k in keywords)]
        for p in matched:
            used.add(p.name)
        domains.append(DwsCapabilityDomain(
            name=name,
            thesis=thesis,
            products=matched,
            can_read=[f"{p.name}：{p.read_tools} 个读能力" for p in matched if p.read_tools],
            can_write=[f"{p.name}：{p.write_tools} 个写能力" for p in matched if p.write_tools],
            agent_value=_domain_value(name),
        ))
    other = [p for p in products if p.name not in used]
    if other:
        domains.append(DwsCapabilityDomain(name="其他可探索能力", thesis="未归类但可作为插件能力继续实验。", products=other, can_read=[f"{p.name}：{p.read_tools} 个读能力" for p in other if p.read_tools], can_write=[f"{p.name}：{p.write_tools} 个写能力" for p in other if p.write_tools], agent_value="作为后续插件或专项 Agent 接入。"))
    return domains


def _scenarios(domains: List[DwsCapabilityDomain]) -> List[DwsAgentScenario]:
    return [
        DwsAgentScenario("项目进展分析", "自动还原一个项目的前因后果、当前阶段、风险、owner、下一步和关闭证据。", ["群聊", "文档", "日历", "AI听记", "待办", "审批"], ["生成项目状态单", "生成待办草稿", "生成管理追问清单"], ["人工确认 owner", "人工确认写回"], "可做 MVP"),
        DwsAgentScenario("管理早报", "每天只回答今天要关注什么、谁卡住了、哪些风险必须升级。", ["群聊", "日志", "待办", "审批", "考勤", "会议"], ["生成早报", "标记红黄绿", "生成 DING/消息草稿"], ["只读默认", "发送前确认"], "可做 MVP"),
        DwsAgentScenario("会议闭环 Agent", "会议结束后自动抽取决策、行动项、责任人、截止时间和复盘点。", ["日历", "AI听记", "通讯录", "待办"], ["创建待办草稿", "生成会议纪要文档", "提醒未关闭事项"], ["确认待办执行人", "确认截止时间"], "可做 MVP"),
        DwsAgentScenario("人员协作画像 Agent", "从工作事实还原一个人的项目参与、协作网络、风险暴露和需要支持的地方。", ["通讯录", "共同群", "会议", "消息", "文档"], ["生成支持建议", "生成团队协作图"], ["禁止人格评价", "隐藏敏感信息"], "可做 MVP"),
        DwsAgentScenario("知识沉淀 Agent", "把群聊里的最终结论、问题复盘和方案沉淀为文档/知识库草稿。", ["群聊", "文档", "知识库", "云盘", "AI表格"], ["创建文档草稿", "追加证据", "同步知识库"], ["写文档前预览", "权限确认"], "需要治理"),
        DwsAgentScenario("流程风控 Agent", "把审批、日志、考勤、待办和消息风险合并成流程异常雷达。", ["OA审批", "日志", "考勤", "待办", "消息"], ["生成风险清单", "催办草稿", "复盘模板"], ["不自动审批", "不做人事裁决"], "需要治理"),
        DwsAgentScenario("客户事项 Agent", "用邮件、会议、文档、待办追踪外部客户/供应商事项。", ["邮箱", "日历", "文档", "待办"], ["生成客户跟进", "生成邮件草稿", "跟踪附件"], ["邮件发送确认", "附件脱敏"], "可实验"),
        DwsAgentScenario("企业知识问答 Agent", "把企业搜索、文档、知识库、开发文档和错误码组合成内部问答。", ["企业搜索", "文档", "知识库", "开放平台文档"], ["回答问题", "引用证据", "生成修复建议"], ["展示引用", "低置信不回答"], "可实验"),
    ]


def _domain_value(name: str) -> str:
    values = {
        "沟通现场": "把碎片消息变成项目事实和行动项。",
        "组织与人员": "让系统知道谁是谁、谁和谁协作、谁能负责关闭。",
        "项目知识": "让结论有文档和结构化数据证据。",
        "会议与时间": "把口头决策变成可追踪交付。",
        "流程与交付": "把公司流程信号变成执行风险雷达。",
        "对外沟通": "把外部邮件线程纳入工作闭环。",
        "平台构建": "让 Agent 能查文档、建应用、解释错误。",
    }
    return values.get(name, "形成新的工作自动化入口。")


def _css() -> str:
    return """
body{margin:0;background:#eef1ec;color:#17231f;font-family:'Avenir Next','PingFang SC',sans-serif}main{max-width:1320px;margin:0 auto;padding:34px}.hero{background:#102820;color:white;border-radius:28px;padding:34px;box-shadow:0 20px 60px rgba(16,40,32,.16)}.eyebrow{color:#d9b36c;font-weight:900;letter-spacing:.12em;text-transform:uppercase}.hero h1{font-size:48px;margin:8px 0}.lead{font-size:18px;color:#d7e3de;max-width:820px}.metrics{display:grid;grid-template-columns:repeat(6,1fr);gap:12px;margin-top:24px}.metrics div,.card,.scenario,.two>div{background:#fbfbf6;border:1px solid #dfe5de;border-radius:20px;padding:18px;box-shadow:0 18px 50px rgba(27,43,36,.08)}.metrics div{background:#17372d;color:white}.metrics b{display:block;font-size:30px}.metrics span{color:#b9cbc3;font-size:12px}h2{font-size:26px;margin:30px 0 14px}.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}.card h3,.scenario h3{margin:0 0 8px}.card p,.scenario p,li,dd{color:#52625b;line-height:1.55}.chips{display:flex;flex-wrap:wrap;gap:6px;margin:12px 0}.chips span,.scenario span{background:#e7f1ed;color:#12483a;border-radius:999px;padding:5px 8px;font-size:12px;font-weight:800}.card h4{margin:12px 0 4px}.card em{display:block;color:#1e6b57;font-weight:900;margin-top:10px}.scenario-grid{display:grid;grid-template-columns:repeat(2,1fr);gap:14px}.scenario header{display:flex;justify-content:space-between;gap:12px}.scenario dl{display:grid;grid-template-columns:74px 1fr;gap:8px}.scenario dt{font-weight:900}.two{display:grid;grid-template-columns:1fr 1fr;gap:14px}@media(max-width:900px){.metrics,.grid,.scenario-grid,.two{grid-template-columns:1fr}.hero h1{font-size:36px}}
"""
