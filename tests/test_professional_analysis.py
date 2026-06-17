import json
from pathlib import Path

from dingmemo.professional_analysis import build_professional_analysis


def write_json(path: Path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def test_professional_analysis_produces_executive_insights(tmp_path):
    reports = tmp_path / "reports"
    write_json(reports / "entity_network.json", {
        "nodes": [
            {"id": "person:张三", "type": "person", "name": "张三", "weight": 5},
            {"id": "project:BI Agent", "type": "project", "name": "BI Agent", "weight": 4},
            {"id": "risk:接口异常", "type": "risk", "name": "接口异常", "weight": 3},
        ],
        "edges": [
            {"source": "person:张三", "target": "project:BI Agent", "relation": "works_on", "weight": 2},
            {"source": "project:BI Agent", "target": "risk:接口异常", "relation": "has_risk", "weight": 3},
        ],
        "hubs": [{"id": "person:张三", "type": "person", "name": "张三", "weight": 5}],
        "risk_hotspots": [{"id": "project:BI Agent", "type": "project", "name": "BI Agent", "weight": 4}],
        "metrics": {"node_count": 3, "edge_count": 2, "density": 0.67},
    })
    write_json(reports / "run_evaluation.json", {"score": 88, "module_status": {"identity_layer": "present"}, "recommendations": []})
    write_json(reports / "action_ledger.json", {"items": [{"kind": "risk", "owner": "张三", "project": "BI Agent", "text": "接口异常"}]})

    report = build_professional_analysis(tmp_path)

    assert report.executive_summary
    assert any(insight.dimension == "组织协作结构" for insight in report.insights)
    assert any(insight.severity in {"high", "medium"} for insight in report.insights)
    assert report.playbook


def test_professional_analysis_flags_missing_network(tmp_path):
    report = build_professional_analysis(tmp_path)

    assert report.quality_gaps
    assert any("entity-network" in item for item in report.quality_gaps)
