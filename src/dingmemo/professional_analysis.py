import json
from dataclasses import dataclass, field
from html import escape
from pathlib import Path
from typing import List

from .report_io import write_json_html
from .signals import compact, load_json


@dataclass
class ProfessionalInsight:
    dimension: str
    severity: str
    finding: str
    evidence: List[str] = field(default_factory=list)
    recommendation: str = ""


@dataclass
class ProfessionalAnalysis:
    run_dir: str
    executive_summary: str
    insights: List[ProfessionalInsight]
    playbook: List[str]
    quality_gaps: List[str]


def build_professional_analysis(run_dir: Path) -> ProfessionalAnalysis:
    run_dir = Path(run_dir)
    network = load_json(run_dir / "reports" / "entity_network.json")
    evaluation = load_json(run_dir / "reports" / "run_evaluation.json")
    ledger = load_json(run_dir / "reports" / "action_ledger.json")
    insights: List[ProfessionalInsight] = []
    gaps: List[str] = []

    if not network:
        gaps.append("缺少 entity-network，请先运行 entity-network 或 full-suite。")
        return ProfessionalAnalysis(str(run_dir), "当前缺少异构关系图，无法形成专业结构判断。", [], ["先生成 entity_network，再进行组织/项目/风险联动分析。"], gaps)

    hubs = network.get("hubs") or []
    risks = network.get("risk_hotspots") or []
    metrics = network.get("metrics") or {}
    risk_items = [x for x in (ledger.get("items") or []) if x.get("kind") == "risk"] if isinstance(ledger, dict) else []

    if hubs:
        top = hubs[0]
        insights.append(ProfessionalInsight(
            "组织协作结构",
            "high" if top.get("weight", 0) >= 8 else "medium",
            f"{top.get('name')} 是当前工作网络的关键枢纽，连接项目、风险或组织信号。",
            [f"hub weight={top.get('weight')}", f"node_count={metrics.get('node_count')}", f"edge_count={metrics.get('edge_count')}"],
            "保护枢纽人员注意力，减少无 owner 的同步，把重复问题沉淀成项目卡片。",
        ))
    if risks:
        names = "、".join(item.get("name", "") for item in risks[:3])
        insights.append(ProfessionalInsight(
            "风险传播",
            "high",
            f"风险集中在 {names}，这些项目已经不只是单点消息，而是连接了人员/任务/会话的风险热点。",
            [f"risk_hotspots={len(risks)}", f"risk_ledger_items={len(risk_items)}"],
            "为每个风险热点定义 owner、关闭条件、下一次检查时间，并在会议 Brief 中追踪。",
        ))
    density = float(metrics.get("density") or 0)
    insights.append(ProfessionalInsight(
        "依据中心完整度",
        "medium" if density < 0.08 else "low",
        "当前网络密度偏低，说明项目-人-组织-风险之间仍有不少断点。" if density < 0.08 else "当前网络已有可分析结构，可用于会前 brief 和跨团队同步。",
        [f"density={density}", f"evaluation_score={evaluation.get('score', 'unknown') if isinstance(evaluation, dict) else 'unknown'}"],
        "补齐单聊、文档、听记详情和稳定 userId 后，专业判断会更接近真实组织运行状态。",
    ))
    if risk_items and any((item.get("owner") or "") in {"待识别", "机器人"} for item in risk_items):
        insights.append(ProfessionalInsight(
            "责任闭环",
            "high",
            "部分风险 owner 仍不可执行，说明系统看到风险但还没形成明确责任闭环。",
            [compact(item.get("text"), 100) for item in risk_items[:4]],
            "把机器人/待识别 owner 转换成人类负责人，写回队列才适合进入确认写回。",
        ))

    summary = _summary(insights, metrics)
    return ProfessionalAnalysis(str(run_dir), summary, insights, _playbook(insights), gaps)


def write_professional_analysis_outputs(report: ProfessionalAnalysis, out_dir: Path):
    return write_json_html(out_dir, "professional_analysis", report, render_professional_analysis_html(report))


def render_professional_analysis_html(report: ProfessionalAnalysis) -> str:
    insight_cards = "".join(_insight_card(item) for item in report.insights) or "<p>暂无洞察</p>"
    playbook = "".join(f"<li>{escape(x)}</li>" for x in report.playbook)
    gaps = "".join(f"<li>{escape(x)}</li>" for x in report.quality_gaps) or "<li>暂无关键缺口</li>"
    return f'''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>DingMemo 专业分析</title><style>{_css()}</style></head><body><main class="wrap"><header><span class="pill">Professional Analysis · 结构判断 / 风险闭环 / 管理动作</span><h1>专业分析报告</h1><p>{escape(report.executive_summary)}</p></header><section class="grid">{insight_cards}</section><section class="panel"><h2>管理 Playbook</h2><ol>{playbook}</ol></section><section class="panel"><h2>数据质量缺口</h2><ul>{gaps}</ul></section></main></body></html>'''


def _summary(insights: List[ProfessionalInsight], metrics: dict) -> str:
    high = sum(1 for item in insights if item.severity == "high")
    return f"本次分析从异构关系图中识别出 {len(insights)} 条结构性洞察，其中高优先级 {high} 条；网络包含 {int(metrics.get('node_count', 0))} 个节点、{int(metrics.get('edge_count', 0))} 条关系。"


def _playbook(insights: List[ProfessionalInsight]) -> List[str]:
    items = [item.recommendation for item in insights if item.recommendation]
    items.append("每天先看风险热点和枢纽节点，再看普通待办，避免被消息流牵着走。")
    items.append("把专业分析中的判断逐条绑定证据，低证据判断只作为假设，不作为结论。")
    out = []
    for item in items:
        if item not in out:
            out.append(item)
    return out


def _insight_card(item: ProfessionalInsight) -> str:
    ev = "".join(f"<li>{escape(x)}</li>" for x in item.evidence) or "<li>暂无证据</li>"
    return f'<article class="{escape(item.severity)}"><h2>{escape(item.dimension)}</h2><span>{escape(item.severity)}</span><p>{escape(item.finding)}</p><ul>{ev}</ul><h3>建议</h3><p>{escape(item.recommendation)}</p></article>'


def _css() -> str:
    return ':root{--ink:#14211d;--muted:#63736a;--card:#fffaf0;--green:#285f50;--amber:#bd741b;--red:#99351f}*{box-sizing:border-box}body{margin:0;font-family:"Avenir Next","PingFang SC",sans-serif;color:var(--ink);background:radial-gradient(circle at 8% 0,rgba(153,53,31,.16),transparent 28rem),linear-gradient(135deg,#fbf4e3,#ecdfc4)}.wrap{width:min(1180px,calc(100% - 34px));margin:auto}header{padding:58px 0 24px}h1{font-family:"Songti SC",serif;font-size:clamp(46px,7vw,92px);line-height:.9;margin:14px 0;letter-spacing:-.06em}p,li{color:var(--muted);line-height:1.7}.pill{display:inline-flex;border-radius:999px;background:#ffe4ad;color:#70420e;padding:8px 12px;font-weight:900;font-size:12px}.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}.panel,article{background:rgba(255,250,240,.84);border:1px solid rgba(20,33,29,.1);border-radius:28px;padding:20px;margin:14px 0;box-shadow:0 20px 60px rgba(58,43,20,.12)}article.high{border-color:rgba(153,53,31,.35)}article.medium{border-color:rgba(189,116,27,.35)}article span{display:inline-flex;border-radius:999px;background:rgba(153,53,31,.10);color:var(--red);padding:5px 9px;font-size:12px;font-weight:900}@media(max-width:900px){.grid{grid-template-columns:1fr}}'
