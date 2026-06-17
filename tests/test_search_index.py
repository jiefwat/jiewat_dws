import json
from pathlib import Path

from dingmemo.search_index import build_search_index, search_index


def write_json(path: Path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def test_search_index_returns_traceable_results(tmp_path):
    run = tmp_path / "run"
    write_json(run / "raw" / "enriched" / "group__agents开发群.json", {"result": {"messages": [{"sender": "张三", "content": "BI Agent 风险需要处理"}]}})
    db = tmp_path / "index.sqlite"

    stats = build_search_index(run, db)
    results = search_index(db, "BI Agent 风险", limit=5)

    assert stats["documents"] >= 1
    assert results[0].source == "group"
    assert "BI Agent" in results[0].text
    assert results[0].raw_ref.endswith("group__agents开发群.json")


def test_search_index_handles_no_match(tmp_path):
    run = tmp_path / "run"
    write_json(run / "raw" / "todo_open.json", {"result": {"todoCards": [{"subject": "补日报"}]}})
    db = tmp_path / "index.sqlite"
    build_search_index(run, db)

    assert search_index(db, "完全不存在的关键词", limit=5) == []
