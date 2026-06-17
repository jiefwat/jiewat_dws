import json
from pathlib import Path

from dingmemo.suite import build_full_suite


def write_json(path: Path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def test_full_suite_generates_all_core_reports_and_consistent_evaluation(tmp_path):
    run = tmp_path / "run"
    write_json(run / "plan.json", {"commands": [{"output_name": "calendar_events"}, {"output_name": "top_conversations"}]})
    write_json(run / "raw" / "calendar_events.json", {"result": {"events": [{"summary": "BI Agent 会", "attendees": [{"displayName": "张三", "userId": "u1"}]}]}})
    write_json(run / "raw" / "top_conversations.json", {"result": {"conversations": []}})
    write_json(run / "raw" / "mentions.json", {"result": {"conversationMessagesList": [{"title": "agents开发群", "messages": [{"sender": "李四", "content": "BI Agent 风险，需要处理"}]}]}})
    write_json(run / "raw" / "todo_open.json", {"result": {"todoCards": []}})

    result = build_full_suite(run, query="BI Agent", search_query="BI Agent 风险")

    expected = {
        "project_entities.html",
        "person_graph.html",
        "entity_network.html",
        "professional_analysis.html",
        "action_ledger.html",
        "identity_layer.html",
        "meeting_brief.html",
        "execution_queue.html",
        "search_results.html",
        "executive_dashboard.html",
        "run_evaluation.html",
        "briefing_report.html",
        "system_console.html",
        "dingmemo_home.html",
    }
    assert expected.issubset({p.name for p in result.paths})
    evaluation = json.loads((run / "reports" / "run_evaluation.json").read_text(encoding="utf-8"))
    dashboard = json.loads((run / "reports" / "executive_dashboard.json").read_text(encoding="utf-8"))
    assert evaluation["score"] == dashboard["evaluation"]["score"]
    assert (run / "reports" / "entity_network.json").exists()
    assert (run / "reports" / "professional_analysis.json").exists()
    assert result.stats["evaluation_score"] == evaluation["score"]
    assert result.stats["system_capabilities"] >= 8
