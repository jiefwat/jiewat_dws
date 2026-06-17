import json
from pathlib import Path

from dingmemo.analyze import analyze_events
from dingmemo.normalize import normalize_artifacts
from dingmemo.report import render_html_report, render_markdown_report


def test_normalize_artifacts_extracts_memory_events(tmp_path):
    artifact = tmp_path / "chat_keyword.json"
    artifact.write_text(json.dumps({"items": [{"title": "项目启动", "content": "DingMemo 需要推进", "senderName": "王五", "sendTime": "2026-06-12T10:00:00+08:00"}]}), encoding="utf-8")
    events = normalize_artifacts([artifact])
    assert len(events) == 1
    assert events[0].source == "chat"
    assert events[0].title == "项目启动"
    assert "王五" in events[0].actors


def test_analyze_events_builds_timeline_people_and_actions():
    events = normalize_artifacts_from_payloads([
        ("chat_keyword.json", {"items": [{"title": "风险", "content": "接口阻塞，需要李四确认", "senderName": "王五", "sendTime": "2026-06-12T10:00:00+08:00"}]}),
        ("todo_open.json", {"items": [{"subject": "补齐测试", "creatorName": "李四", "dueTime": "2026-06-13"}]}),
    ])
    summary = analyze_events(events, query="DingMemo")
    assert summary.total_events == 2
    assert summary.people[0][0] in {"王五", "李四"}
    assert any("阻塞" in item for item in summary.risks)
    assert any("补齐测试" in item for item in summary.actions)


def test_report_renderers_include_evidence(tmp_path):
    events = normalize_artifacts_from_payloads([("doc_search.json", {"items": [{"name": "方案文档", "summary": "项目方案", "creatorName": "赵六"}]})])
    summary = analyze_events(events, query="DingMemo")
    markdown = render_markdown_report(summary)
    html = render_html_report(summary)
    assert "# DingMemo 工作记忆报告" in markdown
    assert "方案文档" in markdown
    assert "<html" in html
    assert "方案文档" in html


def normalize_artifacts_from_payloads(payloads):
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        paths = []
        for name, payload in payloads:
            path = Path(td) / name
            path.write_text(json.dumps(payload), encoding="utf-8")
            paths.append(path)
        return normalize_artifacts(paths)
