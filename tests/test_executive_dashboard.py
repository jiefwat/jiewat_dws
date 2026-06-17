import json
from pathlib import Path

from dingmemo.executive_dashboard import build_executive_dashboard


def write_json(path: Path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def test_executive_dashboard_combines_modules(tmp_path):
    write_json(tmp_path / "plan.json", {"commands": [{"output_name": "calendar_events"}, {"output_name": "top_conversations"}]})
    raw = tmp_path / "raw"
    write_json(raw / "calendar_events.json", {"result": {"events": [{"summary": "BI Agent 会", "attendees": [{"displayName": "张三"}]}]}})
    write_json(raw / "top_conversations.json", {"result": {"conversations": []}})
    write_json(raw / "mentions.json", {"result": {"conversationMessagesList": [{"title": "agents开发群", "messages": [{"sender": "李四", "content": "BI Agent 风险，需要处理"}]}]}})
    write_json(raw / "todo_open.json", {"result": {"todoCards": []}})

    dashboard = build_executive_dashboard(tmp_path, query="BI Agent")

    assert dashboard.projects.projects
    assert dashboard.people.people
    assert dashboard.ledger.risk_count >= 1
    assert dashboard.market_patterns
    assert dashboard.next_capabilities
