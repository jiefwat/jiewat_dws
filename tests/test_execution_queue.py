import json
from pathlib import Path

from dingmemo.execution_queue import build_execution_queue


def write_json(path: Path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def test_execution_queue_creates_preview_only_actions(tmp_path):
    reports = tmp_path / "reports"
    write_json(reports / "action_ledger.json", {"items": [
        {"kind": "action", "project": "BI Agent", "owner": "张三", "text": "需要补齐测试", "source": "group"},
        {"kind": "risk", "project": "WMS 告警", "owner": "机器人", "text": "接口异常", "source": "group"},
    ]})

    queue = build_execution_queue(tmp_path)

    assert len(queue.items) == 2
    assert all(item.mode == "preview_only" for item in queue.items)
    assert queue.items[0].requires_confirmation is True
    assert queue.policy == "preview-confirm-audit"


def test_execution_queue_empty_without_ledger(tmp_path):
    queue = build_execution_queue(tmp_path)

    assert queue.items == []
    assert queue.recommendations
