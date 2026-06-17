import json

from dingmemo.inspector import inspect_run, render_inspection_markdown


def test_inspect_run_scores_coverage_and_detects_error_artifacts(tmp_path):
    raw = tmp_path / "raw"
    raw.mkdir()
    (raw / "chat_keyword.json").write_text(json.dumps({"items": [{"title": "消息"}]}), encoding="utf-8")
    (raw / "doc_search.json").write_text(json.dumps({"items": []}), encoding="utf-8")
    (raw / "calendar_events.error.json").write_text(json.dumps({"error": "timeout"}), encoding="utf-8")

    report = inspect_run(tmp_path, expected_sources={"chat", "doc", "calendar", "todo"})

    assert report.total_artifacts == 3
    assert report.error_artifacts == 1
    assert report.empty_artifacts == 1
    assert report.coverage_ratio == 0.5
    assert any("calendar_events.error.json" in issue for issue in report.issues)
    assert any("补采" in item for item in report.recommendations)


def test_render_inspection_markdown_summarizes_quality(tmp_path):
    raw = tmp_path / "raw"
    raw.mkdir()
    (raw / "todo_open.json").write_text(json.dumps({"items": [{"subject": "任务"}]}), encoding="utf-8")
    report = inspect_run(tmp_path, expected_sources={"todo"})
    markdown = render_inspection_markdown(report)
    assert "# DingMemo 运行质量报告" in markdown
    assert "覆盖率" in markdown
    assert "todo" in markdown
