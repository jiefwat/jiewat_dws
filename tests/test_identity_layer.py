import json
from pathlib import Path

from dingmemo.identity_layer import build_identity_report


def write_json(path: Path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def test_identity_layer_merges_contact_calendar_and_messages(tmp_path):
    raw = tmp_path / "raw"
    write_json(raw / "calendar_events.json", {"result": {"events": [{"summary": "项目会", "attendees": [{"displayName": "张三", "userId": "u1"}]}]}})
    write_json(raw / "enriched" / "contact__张三.json", {"result": {"users": [{"name": "张三", "userId": "u1", "deptName": "研发部"}]}})
    write_json(raw / "enriched" / "group__项目群.json", {"result": {"messages": [{"sender": "张三", "content": "需要推进"}]}})

    report = build_identity_report(tmp_path)
    identity = next(item for item in report.identities if item.display_name == "张三")

    assert identity.stable_key == "user:u1"
    assert set(identity.sources) == {"calendar", "contact", "group"}
    assert "研发部" in identity.departments
    assert "动作发起者" in identity.roles
    assert report.quality["resolved_with_user_id"] == 1


def test_identity_layer_marks_unresolved_display_names(tmp_path):
    write_json(tmp_path / "raw" / "enriched" / "group__项目群.json", {"result": {"messages": [{"sender": "李四", "content": "收到"}]}})

    report = build_identity_report(tmp_path)

    assert report.quality["unresolved_display_names"] == 1
    assert report.recommendations
