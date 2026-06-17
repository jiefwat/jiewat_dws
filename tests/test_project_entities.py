import json
from pathlib import Path

from dingmemo.project_entities import build_project_entity_report


def write_json(path: Path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def test_project_entities_merge_sources_and_status(tmp_path):
    raw = tmp_path / "raw"
    write_json(raw / "calendar_events.json", {"result": {"events": [{"summary": "BI Agent 项目会", "attendees": [{"displayName": "张三"}]}]}})
    write_json(raw / "todo_open.json", {"result": {"todoCards": [{"subject": "推进 BI Agent 风险处理", "creatorName": "李四"}]}})
    write_json(raw / "enriched" / "group__agents开发群.json", {"result": {"messages": [{"sender": "王五", "content": "BI Agent 接口异常，需要排查"}]}})

    report = build_project_entity_report(tmp_path)
    project = next(p for p in report.projects if p.name == "BI Agent")

    assert project.status == "风险处理中"
    assert {"calendar", "todo", "group"}.issubset(set(project.sources))
    assert "张三" in project.people
    assert project.risks
    assert project.actions


def test_project_entities_writes_recommendations_for_group_without_direct(tmp_path):
    raw = tmp_path / "raw" / "enriched"
    write_json(raw / "group__WMS告警群.json", {"result": {"messages": [{"sender": "机器人", "content": "WMS 告警：失败，需要处理"}]}})

    report = build_project_entity_report(tmp_path)

    assert any("单聊信号不足" in item for item in report.recommendations)
