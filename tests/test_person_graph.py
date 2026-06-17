import json
from pathlib import Path

from dingmemo.person_graph import build_person_graph_report


def write_json(path: Path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def test_person_graph_builds_nodes_edges_and_roles(tmp_path):
    raw = tmp_path / "raw"
    write_json(raw / "calendar_events.json", {"result": {"events": [{"summary": "项目会", "attendees": [{"displayName": "张三"}, {"displayName": "李四"}]}]}})
    write_json(raw / "mentions.json", {"result": {"conversationMessagesList": [{"title": "项目群", "messages": [{"sender": "王五", "content": "@我 需要确认风险"}]}]}})
    write_json(raw / "enriched" / "group__项目群.json", {"result": {"messages": [{"sender": "机器人", "content": "告警：异常"}, {"sender": "王五", "content": "我来处理"}]}})

    report = build_person_graph_report(tmp_path)
    people = {p.name: p for p in report.people}

    assert "张三" in people
    assert "李四" in people
    assert any(e.source == "张三" and e.target == "李四" for e in report.edges)
    assert "风险信号源" in people["王五"].roles
    assert any("告警" in role for role in people["机器人"].roles)


def test_person_graph_recommends_when_no_direct_samples(tmp_path):
    write_json(tmp_path / "raw" / "enriched" / "group__项目群.json", {"result": {"messages": [{"sender": "张三", "content": "需要推进"}]}})

    report = build_person_graph_report(tmp_path)

    assert any("单聊样本不足" in item for item in report.recommendations)
