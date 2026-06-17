from dingmemo.collectors import build_collection_plan


def test_project_plan_uses_keyword_across_major_sources():
    plan = build_collection_plan(mode="project", query="DingMemo", days=7, limit=10)
    names = [spec.name for spec in plan.commands]
    assert "chat_keyword" in names
    assert "doc_search" in names
    assert "calendar_events" in names
    assert all(spec.read_only for spec in plan.commands)
    assert any("DingMemo" in value for spec in plan.commands for value in spec.flags.values())


def test_person_plan_includes_person_lookup_and_direct_evidence():
    plan = build_collection_plan(mode="person", query="张三", days=30, limit=20)
    names = [spec.name for spec in plan.commands]
    assert names[0] == "person_search"
    assert "chat_sender_search" in names
    assert "doc_search" in names


def test_self_plan_does_not_require_query():
    plan = build_collection_plan(mode="self", query=None, days=3, limit=5)
    names = [spec.name for spec in plan.commands]
    assert "current_user" in names
    assert "todo_open" in names
    assert "report_sent" in names

class PartiallyFailingClient:
    def run_json(self, path, flags, output_path):
        if "bad" in path:
            raise RuntimeError("boom")
        output_path.write_text('{"ok": true}', encoding="utf-8")


def test_execute_plan_continues_and_writes_error_artifact(tmp_path):
    from dingmemo.collectors import execute_plan
    from dingmemo.models import CollectionPlan, CommandSpec

    plan = CollectionPlan(
        mode="project",
        query="x",
        days=1,
        limit=1,
        commands=[CommandSpec("ok", ["contact", "user", "get-self"]), CommandSpec("bad", ["bad"])],
    )
    outputs = execute_plan(plan, PartiallyFailingClient(), tmp_path, live=True)
    assert len(outputs) == 2
    assert (tmp_path / "raw" / "ok.json").exists()
    assert "boom" in (tmp_path / "raw" / "bad.error.json").read_text(encoding="utf-8")

class IdentityClient:
    def run_json(self, path, flags=None, output_path=None):
        assert path == ["contact", "user", "search"]
        if output_path:
            output_path.write_text('{"items": [{"userId": "u-123", "name": "张三"}]}', encoding="utf-8")
        return {"items": [{"userId": "u-123", "name": "张三"}]}


def test_resolve_person_identity_extracts_user_id_and_writes_artifact(tmp_path):
    from dingmemo.collectors import resolve_person_identity

    identity = resolve_person_identity(IdentityClient(), "张三", tmp_path)
    assert identity["userId"] == "u-123"
    assert (tmp_path / "raw" / "identity_search.json").exists()


def test_apply_person_identity_rewrites_user_id_specific_commands():
    from dingmemo.collectors import apply_person_identity, build_collection_plan

    plan = build_collection_plan("person", "张三", days=7, limit=5)
    resolved = apply_person_identity(plan, {"userId": "u-123", "name": "张三"})
    by_name = {spec.name: spec for spec in resolved.commands}
    assert by_name["chat_sender_search"].flags["sender-user-id"] == "u-123"
    assert by_name["attendance_hint"].flags["user"] == "u-123"
    assert by_name["chat_keyword"].flags["keyword"] == "张三"
