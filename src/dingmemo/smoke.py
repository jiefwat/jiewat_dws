import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import List

from .analyze import analyze_events
from .capabilities import build_capability_matrix
from .collectors import build_collection_plan
from .normalize import normalize_artifacts
from .graph import build_knowledge_graph
from .inspector import inspect_run
from .report import write_reports


@dataclass
class SmokeCheck:
    name: str
    status: str
    detail: str = ""


@dataclass
class SmokeReport:
    checks: List[SmokeCheck]
    passed: int
    failed: int
    gaps: List[str]


def run_smoke_checks(client, out_dir: Path) -> SmokeReport:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    checks: List[SmokeCheck] = []

    def check(name, func):
        try:
            detail = func()
            checks.append(SmokeCheck(name=name, status="pass", detail=str(detail or "ok")))
        except Exception as exc:
            checks.append(SmokeCheck(name=name, status="fail", detail=str(exc)))

    schema_holder = {}
    check("auth", lambda: _check_auth(client))
    check("schema", lambda: _check_schema(client, schema_holder))
    check("capability_matrix", lambda: _check_matrix(schema_holder.get("schema", {"products": []})))
    check("self_plan", lambda: len(build_collection_plan("self", None, 1, 3).commands))
    check("person_plan", lambda: len(build_collection_plan("person", "张三", 7, 5).commands))
    check("project_plan", lambda: len(build_collection_plan("project", "DingMemo", 7, 5).commands))
    check("demo_report", lambda: _check_demo_report(out_dir))
    check("knowledge_graph", lambda: _check_knowledge_graph(out_dir))
    check("run_inspector", lambda: _check_run_inspector(out_dir))

    failed = sum(1 for item in checks if item.status == "fail")
    report = SmokeReport(checks=checks, passed=len(checks) - failed, failed=failed, gaps=default_capability_gaps())
    (out_dir / "smoke_report.json").write_text(json.dumps(asdict(report), ensure_ascii=False, indent=2), encoding="utf-8")
    (out_dir / "smoke_report.md").write_text(render_smoke_markdown(report), encoding="utf-8")
    return report


def _check_auth(client):
    auth = client.run_json(["auth", "status"])
    if not auth.get("authenticated") or not auth.get("token_valid"):
        raise RuntimeError("dws auth is not valid")
    return "authenticated"


def _check_schema(client, holder):
    schema = client.run_json(["schema"])
    products = schema.get("products", [])
    if not products:
        raise RuntimeError("no dws products discovered")
    holder["schema"] = schema
    return f"{len(products)} products"


def _check_matrix(schema):
    matrix = build_capability_matrix(schema)
    if not matrix:
        raise RuntimeError("empty capability matrix")
    return f"{len(matrix)} rows"


def _check_demo_report(out_dir: Path):
    raw = out_dir / "demo_raw"
    raw.mkdir(parents=True, exist_ok=True)
    payload = {
        "items": [
            {
                "title": "DingMemo smoke",
                "content": "需要持续补齐 Web UI 和向量检索",
                "senderName": "系统",
                "sendTime": "2026-06-12T12:00:00+08:00",
            }
        ]
    }
    path = raw / "chat_keyword.json"
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    events = normalize_artifacts([path])
    if not events:
        raise RuntimeError("demo normalization produced no events")
    reports = write_reports(analyze_events(events, query="smoke"), out_dir / "demo_reports")
    return ", ".join(str(item.name) for item in reports)


def default_capability_gaps() -> List[str]:
    return [
        "Web UI：目前只有 CLI 和静态 HTML 报告，还没有持续运行的个人工作台。",
        "本地检索：目前是关键词/规则聚合，还没有向量索引、跨源问答和证据引用排序。",
        "深度采集：目前未自动展开文档正文、会议纪要详情、邮件正文和长会话分页。",
        "身份解析：person 模式还没有把姓名稳定解析成 userId 后再驱动单聊、考勤、审批等精确查询。",
        "项目实体模型：目前未把项目、群、文档、会议、待办、人员构造成持久知识图谱。",
        "可控执行：目前默认只读，还没有带审批预览的发消息、建待办、写日报、生成钉钉文档能力。",
        "权限治理：目前有本地审计和只读策略，还没有角色分级、数据保留周期、脱敏策略配置页。",
        "评测体系：目前是 pytest + smoke，还没有真实业务 golden set、召回率/准确率指标和人工验收表。",
    ]


def render_smoke_markdown(report: SmokeReport) -> str:
    lines = ["# DingMemo 模块自检报告", "", f"- 通过：{report.passed}", f"- 失败：{report.failed}", "", "## 模块检查", ""]
    for check in report.checks:
        marker = "✅" if check.status == "pass" else "❌"
        lines.append(f"- {marker} `{check.name}`：{check.detail}")
    lines.extend(["", "## 后续缺口", ""])
    for gap in report.gaps:
        lines.append(f"- {gap}")
    return "\n".join(lines) + "\n"


def _check_knowledge_graph(out_dir: Path):
    demo_raw = out_dir / "demo_raw" / "chat_keyword.json"
    if not demo_raw.exists():
        _check_demo_report(out_dir)
    events = normalize_artifacts([demo_raw])
    graph = build_knowledge_graph(events, query="smoke")
    if graph.node_count < 3 or graph.edge_count < 2:
        raise RuntimeError("knowledge graph is too sparse")
    return f"{graph.node_count} nodes, {graph.edge_count} edges"


def _check_run_inspector(out_dir: Path):
    demo_raw = out_dir / "demo_raw" / "chat_keyword.json"
    if not demo_raw.exists():
        _check_demo_report(out_dir)
    run_dir = out_dir / "inspector_demo_run"
    raw_dir = run_dir / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    (raw_dir / "chat_keyword.json").write_text(demo_raw.read_text(encoding="utf-8"), encoding="utf-8")
    report = inspect_run(run_dir, expected_sources={"chat"})
    if report.coverage_ratio < 1.0:
        raise RuntimeError("inspector coverage below expected smoke threshold")
    return f"coverage={report.coverage_ratio:.0%}"
