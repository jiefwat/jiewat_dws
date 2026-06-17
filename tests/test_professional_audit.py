import json
from pathlib import Path

from dingmemo.professional_audit import build_professional_audit


def write_json(path: Path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def test_professional_audit_builds_specific_project_dossier(tmp_path):
    raw = tmp_path / "raw"
    write_json(raw / "calendar_events.json", {"result": {"events": [{"summary": "BI Agent 评审会", "attendees": [{"displayName": "张三"}]}]}})
    write_json(raw / "todo_open.json", {"result": {"todoCards": [{"subject": "补齐 BI Agent 风险清单", "creatorName": "李四"}]}})
    write_json(raw / "enriched" / "group__BI_Agent项目群.json", {"result": {"messages": [
        {"sender": "张三", "content": "BI Agent 接口异常，需要今天处理"},
        {"sender": "李四", "content": "结论：先灰度发布，补齐测试"},
    ]}})
    write_json(raw / "evidence" / "doc_search__BI_Agent.json", {"result": {"items": [{"name": "BI Agent 方案", "summary": "接口风险与灰度方案"}]}})

    report = build_professional_audit(tmp_path)
    project = next(item for item in report.projects if item.name == "BI Agent")

    assert project.evidence_count >= 4
    assert project.risks
    assert project.actions
    assert project.decisions
    assert "张三" in project.people
    assert any(item.source_type == "doc" for item in project.evidence)
    assert report.executive_findings


def test_professional_audit_reports_data_gaps_when_no_evidence(tmp_path):
    report = build_professional_audit(tmp_path)

    assert report.projects == []
    assert report.data_gaps
