import json
from pathlib import Path

from dingmemo.run_evaluation import evaluate_run


def write_json(path: Path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def test_run_evaluation_scores_completed_modules(tmp_path):
    reports = tmp_path / "reports"
    for name in ["day_portrait.json", "project_entities.json", "person_graph.json", "action_ledger.json", "executive_dashboard.json"]:
        write_json(reports / name, {"ok": True})
    write_json(tmp_path / "plan.json", {"commands": [{"output_name": "calendar_events"}, {"output_name": "top_conversations"}]})
    write_json(tmp_path / "raw" / "calendar_events.json", {"result": {"events": []}})
    write_json(tmp_path / "raw" / "top_conversations.json", {"result": {"conversations": []}})

    report = evaluate_run(tmp_path)

    assert report.score >= 80
    assert report.module_status["project_entities"] == "present"
    assert report.module_status["search_index"] == "missing"


def test_run_evaluation_recommends_missing_modules(tmp_path):
    report = evaluate_run(tmp_path)

    assert report.score < 50
    assert report.recommendations
