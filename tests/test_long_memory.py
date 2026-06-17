import json
from pathlib import Path

from dingmemo.long_memory import build_long_memory_report


def write_json(path: Path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def make_run(root: Path, name: str, project: str, risk: str = ""):
    run = root / name
    write_json(run / "reports" / "project_entities.json", {"projects": [{"name": project, "status": "风险处理中" if risk else "推进中", "risks": [risk] if risk else [], "actions": ["需要推进"], "people": ["张三"], "evidence_count": 3}]})
    write_json(run / "reports" / "action_ledger.json", {"items": [{"kind": "risk" if risk else "action", "project": project, "owner": "张三", "text": risk or "需要推进"}]})
    return run


def test_long_memory_tracks_project_trends_across_runs(tmp_path):
    make_run(tmp_path, "20260612-self", "BI Agent", "接口异常")
    make_run(tmp_path, "20260613-self", "BI Agent")

    report = build_long_memory_report(tmp_path)
    project = next(item for item in report.projects if item.name == "BI Agent")

    assert project.run_count == 2
    assert project.risk_count == 1
    assert project.latest_status == "推进中"
    assert "张三" in project.people


def test_long_memory_reports_empty_state(tmp_path):
    report = build_long_memory_report(tmp_path)

    assert report.projects == []
    assert report.recommendations
