import json
from pathlib import Path

from dingmemo.day_portrait import build_day_portrait


def write_json(path: Path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def test_day_portrait_classifies_collaborator_roles(tmp_path):
    raw = tmp_path / "raw"
    write_json(raw / "calendar_events.json", {"result": {"events": [{"summary": "项目会", "attendees": [{"displayName": "张三"}]}]}})
    write_json(raw / "mentions.json", {"result": {"conversationMessagesList": [{"title": "项目群", "messages": [{"sender": "李四", "content": "@方结 需要确认风险", "createTime": "2026-06-12 10:00:00"}]}]}})
    enriched = raw / "enriched"
    write_json(enriched / "group__告警群.json", {"result": {"messages": [
        {"sender": "WMS-Robot", "content": "告警：接口异常", "createTime": "2026-06-12 10:05:00"},
        {"sender": "王五", "content": "我来处理这个问题", "createTime": "2026-06-12 10:06:00"},
    ]}})

    portrait = build_day_portrait(tmp_path)
    people = {person.name: person for person in portrait.collaborators}

    assert "会议参与者" in people["张三"].roles
    assert "动作发起者" in people["李四"].roles
    assert "风险信号源" in people["李四"].roles
    assert "机器人/告警源" in people["WMS-Robot"].roles
    assert "问题处理者" in people["王五"].roles
