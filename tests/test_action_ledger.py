import json
from pathlib import Path

from dingmemo.action_ledger import build_action_ledger_report


def write_json(path: Path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def test_action_ledger_extracts_risks_actions_decisions_questions(tmp_path):
    raw = tmp_path / "raw"
    write_json(raw / "todo_open.json", {"result": {"todoCards": [{"subject": "补齐安全审计", "creatorName": "张三"}]}})
    write_json(raw / "enriched" / "group__agents开发群.json", {"result": {"messages": [
        {"sender": "李四", "content": "接口异常，需要排查"},
        {"sender": "王五", "content": "结论：先采用方案 A"},
        {"sender": "赵六", "content": "是否今天发布？"},
    ]}})

    report = build_action_ledger_report(tmp_path)
    kinds = {item.kind for item in report.items}

    assert {"risk", "action", "decision", "question"}.issubset(kinds)
    assert report.open_count >= 3
    assert report.risk_count >= 1
    assert report.decision_count >= 1
