import json

from dingmemo.smoke import run_smoke_checks, render_smoke_markdown


class FakeSmokeClient:
    def run_json(self, path, flags=None, output_path=None):
        if path == ["auth", "status"]:
            return {"authenticated": True, "token_valid": True}
        if path == ["schema"]:
            return {"products": [{"name": "contact", "tools": [{"canonical_name": "get_current_user_profile"}]}]}
        raise AssertionError(path)


def test_run_smoke_checks_covers_core_modules(tmp_path):
    report = run_smoke_checks(FakeSmokeClient(), tmp_path)
    names = {check.name for check in report.checks}
    assert {"auth", "schema", "capability_matrix", "self_plan", "person_plan", "project_plan", "demo_report", "knowledge_graph", "run_inspector"} <= names
    assert report.failed == 0
    assert (tmp_path / "smoke_report.json").exists()
    assert json.loads((tmp_path / "smoke_report.json").read_text())["failed"] == 0


def test_render_smoke_markdown_includes_missing_capabilities(tmp_path):
    report = run_smoke_checks(FakeSmokeClient(), tmp_path)
    markdown = render_smoke_markdown(report)
    assert "# DingMemo 模块自检报告" in markdown
    assert "后续缺口" in markdown
    assert "Web UI" in markdown
