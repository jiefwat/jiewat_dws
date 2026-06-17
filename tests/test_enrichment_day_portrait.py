import json
from pathlib import Path

from dingmemo.enrichment import build_enrichment_plan, execute_enrichment_plan
from dingmemo.day_portrait import build_day_portrait, render_day_portrait_html


def write_json(path: Path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def sample_run(tmp_path: Path):
    write_json(tmp_path / "plan.json", {"commands": [{"name": "mentions", "flags": {"start": "2026-06-11T23:00:00+08:00", "end": "2026-06-12T23:00:00+08:00"}}]})
    raw = tmp_path / "raw"
    write_json(raw / "top_conversations.json", {"result": {"conversations": [
        {"title": "BI Agent项目群", "openConversationId": "cid-1", "singleChat": False, "unreadPoint": 2},
        {"title": "张三", "openConversationId": "cid-2", "singleChat": True, "unreadPoint": 0},
    ]}})
    write_json(raw / "calendar_events.json", {"result": {"events": [{"summary": "BI Agent沟通会", "attendees": [{"displayName": "方结", "self": True}, {"displayName": "李四"}]}]}})
    write_json(raw / "mentions.json", {"result": {"conversationMessagesList": [{"title": "BI Agent项目群", "messages": [{"sender": "王五", "content": "@方结 需要确认接口风险", "createTime": "2026-06-12 10:00:00"}]}]}})
    return tmp_path


def test_build_enrichment_plan_reads_groups_and_people(tmp_path):
    run_dir = sample_run(tmp_path)
    plan = build_enrichment_plan(run_dir, max_groups=1, max_people=2, group_limit=30, direct_limit=20)

    assert plan.window_start == "2026-06-11 23:00:00"
    assert len(plan.group_commands) == 1
    assert plan.group_commands[0].flags["group"] == "cid-1"
    assert plan.group_commands[0].flags["limit"] == 30
    assert any(cmd.name == "contact_search__李四" for cmd in plan.direct_commands)


class FakeClient:
    def __init__(self):
        self.calls = []

    def run_json(self, path, flags=None, output_path=None):
        self.calls.append((path, flags, str(output_path)))
        payload = {"result": {"messages": [{"sender": "李四", "content": "项目已推进", "createTime": "2026-06-12 11:00:00"}]}}
        if path == ["contact", "user", "search"]:
            payload = {"result": [{"userId": "u-1", "name": flags["query"]}]}
        if output_path:
            output_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        return payload


def test_execute_enrichment_plan_writes_group_and_direct_artifacts(tmp_path):
    run_dir = sample_run(tmp_path)
    plan = build_enrichment_plan(run_dir, max_groups=1, max_people=1)
    outputs = execute_enrichment_plan(plan, FakeClient(), run_dir)

    names = {p.name for p in outputs}
    assert "group__BI_Agent项目群.json" in names
    assert any(name.startswith("direct__") for name in names)


def test_day_portrait_uses_enriched_messages_for_summary(tmp_path):
    run_dir = sample_run(tmp_path)
    write_json(run_dir / "raw" / "enriched" / "group__BI_Agent项目群.json", {"result": {"messages": [
        {"sender": "李四", "content": "BI Agent 接口风险需要今天确认", "createTime": "2026-06-12 11:00:00"},
        {"sender": "王五", "content": "我来补齐方案和测试", "createTime": "2026-06-12 11:10:00"},
    ]}})

    portrait = build_day_portrait(run_dir)

    assert portrait.message_count >= 3
    assert any(topic.name == "BI Agent" for topic in portrait.topics)
    assert any(person.name == "李四" for person in portrait.collaborators)
    assert any("风险" in risk for risk in portrait.risks)
    html = render_day_portrait_html(portrait)
    assert "人的一天" in html
    assert "协作对象" in html
    assert "群聊总结" in html
