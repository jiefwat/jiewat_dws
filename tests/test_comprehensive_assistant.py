import json

from dingmemo.comprehensive_assistant import build_comprehensive_assistant, render_comprehensive_assistant_html
from dingmemo.cli import main


def write_json(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def test_comprehensive_assistant_builds_people_projects_logs_followups_and_retrospectives(tmp_path):
    reports = tmp_path / "reports"
    write_json(reports / "professional_audit.json", {
        "people_load": [{"name": "张三", "evidence": 12, "risks": 2, "actions": 1, "projects": ["HMS"]}],
        "projects": [{"name": "HMS", "status": "风险暴露但闭环不足", "evidence_count": 10, "people": ["张三"], "channels": ["HMS群"], "risks": [{"text": "接口异常"}], "actions": [], "decisions": [], "recommended_moves": ["补 owner"]}],
        "data_gaps": [],
    })
    write_json(reports / "person_graph.json", {"people": [{"name": "张三", "score": 20, "roles": ["风险信号源"], "projects": ["HMS"], "channels": ["HMS群"], "evidence": ["HMS 接口异常"]}]})
    write_json(reports / "identity_layer.json", {"identities": [{"display_name": "张三", "roles": ["组织成员"], "sources": ["contact"]}]})
    write_json(reports / "action_ledger.json", {"items": [{"kind": "risk", "priority": "高", "project": "HMS", "owner": "张三", "text": "接口异常需要排查", "source": "group", "evidence": "群聊证据"}]})
    write_json(reports / "meeting_brief.json", {"meetings": [{"title": "HMS 周会", "summary": "讨论接口异常"}]})
    write_json(reports / "project_entities.json", {"projects": []})
    write_json(tmp_path / "raw" / "report_sent.json", {"result": {"items": [{"creatorName": "方结", "title": "日报", "content": "HMS 接口异常需要跟进"}]}})
    write_json(tmp_path / "raw" / "report_received.json", {"result": {"items": []}})

    report = build_comprehensive_assistant(tmp_path)
    html = render_comprehensive_assistant_html(report)
    assert report.colleague_profiles[0].name == "张三"
    assert report.project_rooms[0].name == "HMS"
    assert report.work_logs[0].project == "HMS 业务线"
    assert report.follow_ups[0].priority == "高"
    assert report.retrospectives[0].project == "HMS"
    for text in ["同事协作画像", "项目进展卡", "日志与同步信号", "事项进展跟进", "问题复盘"]:
        assert text in html


def test_cli_help_exposes_comprehensive_assistant(capsys):
    try:
        main(["--help"])
    except SystemExit as exc:
        assert exc.code == 0
    assert "comprehensive-assistant" in capsys.readouterr().out
