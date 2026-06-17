from dataclasses import dataclass, field
from html import escape
from pathlib import Path
import json
from typing import List
from .report_io import to_dict



@dataclass
class CapabilityPillar:
    key: str
    title: str
    market_patterns: List[str]
    dingmemo_now: List[str]
    next_modules: List[str]


@dataclass
class RoadmapItem:
    priority: str
    title: str
    why: str
    modules: List[str]


@dataclass
class AssistantBlueprint:
    pillars: List[CapabilityPillar]
    roadmap: List[RoadmapItem]

    @property
    def total_market_patterns(self) -> int:
        return sum(len(p.market_patterns) for p in self.pillars)


def build_assistant_blueprint() -> AssistantBlueprint:
    pillars = [
        CapabilityPillar(
            key="context",
            title="全域上下文与记忆",
            market_patterns=["跨邮件/聊天/文档/日程理解上下文", "按权限返回企业知识", "长期记忆与偏好沉淀"],
            dingmemo_now=["dws schema 能力矩阵", "self/person/project 采集", "raw artifacts 与审计"],
            next_modules=["统一 Person/Project/Task 实体", "本地 SQLite/FTS 索引", "跨源证据引用"],
        ),
        CapabilityPillar(
            key="recap",
            title="自动复盘与摘要",
            market_patterns=["频道/线程 recap", "每日 briefing", "周报/日报素材"],
            dingmemo_now=["day-portrait", "multi-angle", "report/html/json"],
            next_modules=["日报草稿生成", "跨群摘要", "未读优先级排序"],
        ),
        CapabilityPillar(
            key="meeting",
            title="会议助手",
            market_patterns=["会议记录", "纪要摘要", "行动项提取", "会前上下文准备"],
            dingmemo_now=["calendar", "minutes list", "参会人画像"],
            next_modules=["minutes detail 拉取", "会议前 Brief", "会后 Action Ledger"],
        ),
        CapabilityPillar(
            key="time",
            title="时间与注意力管理",
            market_patterns=["自动排程", "任务 time blocking", "习惯/专注时间保护"],
            dingmemo_now=["日程占用", "置顶未读", "注意力分布"],
            next_modules=["时间热力图", "会议负载评分", "深度工作保护建议"],
        ),
        CapabilityPillar(
            key="search",
            title="企业搜索与问答",
            market_patterns=["自然语言企业搜索", "答案带来源", "按权限检索知识库"],
            dingmemo_now=["doc/search", "aisearch", "知识图谱 graph"],
            next_modules=["SQLite FTS", "向量索引", "问答引用证据卡"],
        ),
        CapabilityPillar(
            key="execution",
            title="可控执行 Agent",
            market_patterns=["创建任务", "发消息/邮件", "写文档", "自动化工作流"],
            dingmemo_now=["只读策略", "建议动作", "写动作阻断"],
            next_modules=["预览确认队列", "待办创建草稿", "日报/文档写回"],
        ),
        CapabilityPillar(
            key="governance",
            title="企业治理与安全",
            market_patterns=["继承企业权限", "审计与合规", "敏感信息保护"],
            dingmemo_now=["SafetyPolicy", "audit log", "范围 days/limit 控制"],
            next_modules=["脱敏策略配置", "保留周期", "角色权限与审批流"],
        ),
        CapabilityPillar(
            key="evaluation",
            title="质量评估与可解释性",
            market_patterns=["答案可信度", "来源覆盖", "反馈闭环", "自动评测"],
            dingmemo_now=["inspect-run", "smoke", "pytest", "coverage ratio"],
            next_modules=["golden set", "召回率/准确率", "人工反馈标签"],
        ),
    ]
    roadmap = [
        RoadmapItem("P0", "项目实体层", "让项目进展不再依赖关键词，而是聚合群、会议、文档、待办和人。", ["Project Entity", "Evidence Binder", "Milestone Tracker"]),
        RoadmapItem("P0", "人员身份图谱", "把人从姓名提升为可消歧、可追溯的协作实体。", ["Person Resolver", "Role Classifier", "Collaboration Graph"]),
        RoadmapItem("P1", "会前会后助手", "市场助手的高频价值在会议前准备和会后行动项闭环。", ["Meeting Brief", "Action Ledger", "Minutes Detail"]),
        RoadmapItem("P1", "企业搜索问答", "从报告生成升级为随问随答，需要本地索引和引用证据。", ["Local FTS", "Vector Index", "Citation Cards"]),
        RoadmapItem("P2", "可控执行队列", "执行能力必须配合预览、确认、审计，避免误发误改。", ["Approval Queue", "Todo Draft", "Report Writer"]),
    ]
    return AssistantBlueprint(pillars=pillars, roadmap=roadmap)


def render_blueprint_markdown(blueprint: AssistantBlueprint) -> str:
    lines = ["# DingMemo 市场能力蓝图", "", "## 目标", "", "把 DingMemo 从钉钉数据分析工具升级为庞大且精细的个人助手 Agent：覆盖人的一天、项目进展、任务闭环、企业治理。", ""]
    lines.extend(["## 能力支柱", ""])
    for pillar in blueprint.pillars:
        lines.append(f"### {pillar.title}")
        lines.append("- 市场模式：" + "；".join(pillar.market_patterns))
        lines.append("- 当前已有：" + "；".join(pillar.dingmemo_now))
        lines.append("- 下一模块：" + "；".join(pillar.next_modules))
        lines.append("")
    lines.extend(["## 对人的一天", "", "- 形成注意力、会议、沟通、协作对象、风险、动作项和产出画像。", "", "## 项目进展", "", "- 将项目群、会议、文档、待办、审批和责任人绑定为项目实体。", "", "## 任务闭环", "", "- 从 @我、待办、会议纪要和聊天中提取 action ledger。", "", "## 企业治理", "", "- 保持权限继承、只读默认、审计留痕和可控执行。", "", "## 路线图", ""])
    for item in blueprint.roadmap:
        lines.append(f"- **{item.priority} {item.title}**：{item.why}（{', '.join(item.modules)}）")
    return "\n".join(lines) + "\n"


def render_blueprint_html(blueprint: AssistantBlueprint) -> str:
    pillar_cards = "".join(_pillar_card(p) for p in blueprint.pillars)
    roadmap = "".join(f"<li><b>{escape(i.priority)} · {escape(i.title)}</b><br><span>{escape(i.why)}</span><br><code>{escape(', '.join(i.modules))}</code></li>" for i in blueprint.roadmap)
    return f'''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>DingMemo 市场能力蓝图</title><style>
body{{margin:0;font-family:"Avenir Next","PingFang SC",sans-serif;background:#f7efdd;color:#17211d}}.wrap{{width:min(1180px,calc(100% - 34px));margin:auto}}header{{padding:56px 0}}h1{{font-family:"Songti SC",serif;font-size:72px;letter-spacing:-.06em;line-height:.95;margin:0}}p,li{{color:#66736c;line-height:1.65}}.grid{{display:grid;grid-template-columns:repeat(2,1fr);gap:14px}}.card{{background:#fffaf0;border:1px solid #dbc8a7;border-radius:26px;padding:20px;box-shadow:0 16px 48px rgba(55,42,21,.10)}}h2{{font-family:"Songti SC",serif;font-size:44px;letter-spacing:-.04em}}h3{{margin:0 0 8px}}code{{color:#9d3a21}}@media(max-width:820px){{.grid{{grid-template-columns:1fr}}h1{{font-size:48px}}}}</style></head><body><main class="wrap"><header><h1>市场能力蓝图</h1><p>面向人的一天、项目进展、任务闭环、企业治理的庞大个人助手 Agent 架构。</p></header><section><h2>能力支柱</h2><div class="grid">{pillar_cards}</div></section><section><h2>路线图</h2><ul>{roadmap}</ul></section></main></body></html>'''


def write_blueprint_outputs(blueprint: AssistantBlueprint, out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    md = out_dir / "assistant_blueprint.md"
    html = out_dir / "assistant_blueprint.html"
    data = out_dir / "assistant_blueprint.json"
    md.write_text(render_blueprint_markdown(blueprint), encoding="utf-8")
    html.write_text(render_blueprint_html(blueprint), encoding="utf-8")
    data.write_text(json.dumps(to_dict(blueprint), ensure_ascii=False, indent=2), encoding="utf-8")
    return [md, html, data]


def _pillar_card(p: CapabilityPillar) -> str:
    return f'<article class="card"><h3>{escape(p.title)}</h3><p><b>市场模式</b>：{escape("；".join(p.market_patterns))}</p><p><b>当前已有</b>：{escape("；".join(p.dingmemo_now))}</p><p><b>下一模块</b>：{escape("；".join(p.next_modules))}</p></article>'
