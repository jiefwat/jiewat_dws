import json
from pathlib import Path

from dingmemo.entity_network import build_entity_network_report


def write_json(path: Path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def test_entity_network_builds_heterogeneous_nodes_and_edges(tmp_path):
    reports = tmp_path / "reports"
    write_json(reports / "project_entities.json", {"projects": [{"name": "BI Agent", "status": "风险处理中", "people": ["张三"], "risks": ["接口异常"], "actions": ["需要处理"], "sources": ["group"]}]})
    write_json(reports / "identity_layer.json", {"identities": [{"display_name": "张三", "stable_key": "user:u1", "departments": ["研发部"], "roles": ["动作发起者"], "sources": ["contact", "group"]}]})
    write_json(reports / "action_ledger.json", {"items": [{"kind": "risk", "project": "BI Agent", "owner": "张三", "text": "接口异常", "source": "group"}]})
    write_json(tmp_path / "raw" / "top_conversations.json", {"result": {"conversations": [{"title": "BI Agent 项目群", "unreadPoint": 2}]}})

    report = build_entity_network_report(tmp_path)
    node_types = {node.type for node in report.nodes}
    edge_types = {edge.relation for edge in report.edges}

    assert {"person", "project", "org", "risk", "channel"}.issubset(node_types)
    assert {"belongs_to", "works_on", "has_risk", "owns", "discussed_in"}.issubset(edge_types)
    assert report.metrics["node_count"] == len(report.nodes)
    assert report.clusters


def test_entity_network_identifies_hubs_and_risk_projects(tmp_path):
    reports = tmp_path / "reports"
    write_json(reports / "project_entities.json", {"projects": [
        {"name": "BI Agent", "status": "风险处理中", "people": ["张三", "李四"], "risks": ["接口异常"], "actions": []},
        {"name": "WMS 告警", "status": "风险处理中", "people": ["张三"], "risks": ["告警失败"], "actions": []},
    ]})
    write_json(reports / "identity_layer.json", {"identities": [{"display_name": "张三", "stable_key": "user:u1", "departments": ["研发部"], "roles": []}]})

    report = build_entity_network_report(tmp_path)

    assert report.hubs[0].name == "张三"
    assert any(item.name == "BI Agent" for item in report.risk_hotspots)
