import json

from dingmemo.narrative_summary import build_narrative_summary, render_narrative_summary_html
from dingmemo.cli import main


def write_json(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def test_narrative_summary_builds_conclusion_cause_progress_and_decisions(tmp_path):
    reports = tmp_path / "reports"
    write_json(reports / "professional_audit.json", {
        "executive_findings": ["一周内风险不是孤立事件"],
        "evidence_table": [{"text": "e"}] * 120,
        "projects": [{"name": "HMS", "status": "风险暴露但闭环不足", "evidence_count": 20, "people": ["张三"], "channels": ["HMS群"], "risks": [{"text": "接口异常"}], "actions": [], "decisions": []}],
        "data_gaps": [],
    })
    write_json(reports / "boss_workbench.json", {"execution_controls": [{"priority": "高", "project": "HMS", "owner": "张三", "issue": "接口异常"}]})
    write_json(reports / "comprehensive_assistant.json", {"follow_ups": [{"priority": "高"}], "work_logs": [{"x": 1}], "coverage_gaps": []})
    write_json(reports / "employee_workbench.json", {"today_cards": [{"x": 1}], "focus_inbox": [{"x": 1}]})
    write_json(reports / "action_ledger.json", {"risk_count": 3, "open_count": 5})
    write_json(reports / "run_evaluation.json", {"score": 88})
    write_json(reports / "entity_network.json", {"risk_hotspots": [{"x": 1}]})

    report = build_narrative_summary(tmp_path)
    html = render_narrative_summary_html(report)
    assert report.top_conclusions
    assert report.storyline
    assert report.progress[0].project == "HMS"
    assert report.decision_points
    for text in ["一句话结论", "前因后果", "项目进度情况", "需要决策/推进"]:
        assert text in html
    for banned in ["系统已可展示", "产品演示", "长期记忆", "看见发生了什么", "下一步建设"]:
        assert banned not in html


def test_cli_help_exposes_narrative_summary(capsys):
    try:
        main(["--help"])
    except SystemExit as exc:
        assert exc.code == 0
    assert "narrative-summary" in capsys.readouterr().out
