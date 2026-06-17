import json

from dingmemo.boss_workbench import build_boss_workbench, render_boss_workbench_html
from dingmemo.cli import main


def write_json(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def test_boss_workbench_builds_management_view(tmp_path):
    reports = tmp_path / "reports"
    write_json(reports / "professional_audit.json", {
        "projects": [{"name": "HMS", "status": "风险暴露但闭环不足", "evidence_count": 20, "people": ["张三"], "risks": [{"text": "接口异常"}, {"text": "延期风险"}], "actions": []}],
        "people_load": [{"name": "张三", "evidence": 22, "risks": 3, "actions": 1, "projects": ["HMS"]}],
    })
    write_json(reports / "comprehensive_assistant.json", {
        "project_rooms": [{"name": "HMS", "state": "风险暴露但闭环不足", "evidence_count": 20, "owners": ["张三"], "blockers": ["接口异常"], "next_actions": ["补 owner"]}],
        "colleague_profiles": [{"name": "张三", "projects": ["HMS"], "evidence": ["接口异常"]}],
        "follow_ups": [{"priority": "高", "owner": "张三", "project": "HMS", "task": "接口异常", "source": "ledger"}],
    })
    write_json(reports / "employee_workbench.json", {"today_cards": [{"title": "处理 HMS"}]})
    write_json(reports / "entity_network.json", {"risk_hotspots": [{"name": "HMS"}]})
    write_json(reports / "action_ledger.json", {"risk_count": 2, "open_count": 5, "items": []})
    write_json(reports / "person_graph.json", {"people": []})
    write_json(reports / "meeting_brief.json", {"meetings": [{"title": "HMS周会", "actions": [], "decisions": [], "risks": ["接口异常"]}]})
    write_json(reports / "run_evaluation.json", {"score": 86})

    report = build_boss_workbench(tmp_path)
    html = render_boss_workbench_html(report)
    assert report.portfolio[0].name == "HMS"
    assert report.execution_controls[0].priority == "高"
    assert report.leader_attention[0].name == "张三"
    for text in ["管理看板", "项目状态分布", "组织协作状态", "执行控制台", "会议治理"]:
        assert text in html


def test_cli_help_exposes_boss_workbench(capsys):
    try:
        main(["--help"])
    except SystemExit as exc:
        assert exc.code == 0
    assert "boss-workbench" in capsys.readouterr().out
