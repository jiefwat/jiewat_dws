import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable, List, Set

from .normalize import normalize_artifacts

DEFAULT_EXPECTED_SOURCES = {"chat", "doc", "calendar", "minutes", "todo", "report", "oa", "contact"}


@dataclass
class RunInspection:
    run_dir: str
    total_artifacts: int
    error_artifacts: int
    empty_artifacts: int
    observed_sources: List[str]
    expected_sources: List[str]
    missing_sources: List[str]
    coverage_ratio: float
    issues: List[str]
    recommendations: List[str]


def inspect_run(run_dir: Path, expected_sources: Iterable[str] = DEFAULT_EXPECTED_SOURCES) -> RunInspection:
    run_dir = Path(run_dir)
    raw_dir = run_dir / "raw"
    paths = sorted(raw_dir.glob("*.json")) if raw_dir.exists() else []
    expected: Set[str] = set(expected_sources)
    issues: List[str] = []
    error_count = 0
    empty_count = 0
    for path in paths:
        if path.name.endswith(".error.json"):
            error_count += 1
            issues.append(f"错误工件：{path.name}")
            continue
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:
            error_count += 1
            issues.append(f"JSON 解析失败：{path.name}: {exc}")
            continue
        if _is_empty_payload(payload):
            empty_count += 1
            issues.append(f"空结果工件：{path.name}")

    valid_paths = [path for path in paths if not path.name.endswith(".error.json")]
    events = normalize_artifacts(valid_paths)
    observed = sorted({event.source for event in events})
    missing = sorted(expected - set(observed))
    coverage = round(len(set(observed) & expected) / len(expected), 4) if expected else 1.0
    recommendations = _recommendations(missing, error_count, empty_count, len(events))
    return RunInspection(
        run_dir=str(run_dir),
        total_artifacts=len(paths),
        error_artifacts=error_count,
        empty_artifacts=empty_count,
        observed_sources=observed,
        expected_sources=sorted(expected),
        missing_sources=missing,
        coverage_ratio=coverage,
        issues=issues,
        recommendations=recommendations,
    )


def _is_empty_payload(payload) -> bool:
    if payload in ({}, [], None):
        return True
    if isinstance(payload, dict):
        if payload.get("dry_plan"):
            return False
        for key in ("items", "list", "data", "records", "messages"):
            if key in payload and payload[key] == []:
                return True
        return False
    return False


def _recommendations(missing: List[str], error_count: int, empty_count: int, event_count: int) -> List[str]:
    items = []
    if missing:
        items.append(f"补采缺失来源：{', '.join(missing)}")
    if error_count:
        items.append("优先重试错误工件对应的 dws 命令，并查看 artifacts/audit。")
    if empty_count:
        items.append("检查空结果是否由时间窗过窄、关键词不准或权限限制导致。")
    if event_count < 5:
        items.append("扩大 days/limit 或增加关键词别名，以提升报告证据密度。")
    if not items:
        items.append("运行质量良好，可以进入深度分析或人工复核。")
    return items


def render_inspection_markdown(report: RunInspection) -> str:
    lines = [
        "# DingMemo 运行质量报告",
        "",
        f"- 运行目录：{report.run_dir}",
        f"- 工件数量：{report.total_artifacts}",
        f"- 错误工件：{report.error_artifacts}",
        f"- 空结果工件：{report.empty_artifacts}",
        f"- 覆盖率：{report.coverage_ratio:.0%}",
        "",
        "## 已覆盖来源",
        "",
    ]
    lines.extend([f"- {source}" for source in report.observed_sources] or ["- 暂无"])
    lines.extend(["", "## 缺失来源", ""])
    lines.extend([f"- {source}" for source in report.missing_sources] or ["- 无"])
    lines.extend(["", "## 问题", ""])
    lines.extend([f"- {issue}" for issue in report.issues] or ["- 无"])
    lines.extend(["", "## 建议", ""])
    lines.extend([f"- {item}" for item in report.recommendations])
    return "\n".join(lines) + "\n"


def write_inspection_outputs(report: RunInspection, out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "inspection.json"
    md_path = out_dir / "inspection.md"
    json_path.write_text(json.dumps(asdict(report), ensure_ascii=False, indent=2), encoding="utf-8")
    md_path.write_text(render_inspection_markdown(report), encoding="utf-8")
    return [json_path, md_path]
