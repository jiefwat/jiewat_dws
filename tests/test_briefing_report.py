import json

from dingmemo.briefing_report import build_briefing_report, render_briefing_report_html
from dingmemo.cli import main


def _write(path, payload):
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def test_briefing_report_renders_large_multi_tab_html(tmp_path):
    reports = tmp_path / "reports"
    reports.mkdir()
    _write(reports / "professional_audit.json", {
        "executive_findings": ["HMS 风险需要闭环"],
        "projects": [{"name": "HMS 业务线", "status": "风险暴露但闭环不足", "evidence_count": 12, "people": ["方结"], "channels": ["HMS群"], "risks": [{"text": "接口阻塞"}], "actions": [{"text": "安排排查"}], "recommended_moves": ["补负责人"]}],
        "people_load": [{"name": "方结", "evidence": 9, "risks": 2, "actions": 3, "projects": ["HMS"]}],
        "channel_load": [{"name": "HMS群", "evidence": 12, "risks": 2, "actions": 3, "projects": ["HMS"]}],
        "evidence_table": [{"text": "证据"}],
        "data_gaps": ["缺少文档正文"],
    })
    _write(reports / "entity_network.json", {"nodes": [{"id": "p1", "type": "person", "name": "方结", "weight": 8}], "edges": [], "metrics": {"node_count": 1}, "hubs": [], "risk_hotspots": [], "clusters": []})
    _write(reports / "person_graph.json", {"people": [{"name": "方结"}], "role_counts": {"风险信号源": 1}})
    _write(reports / "action_ledger.json", {"items": [], "open_count": 1, "risk_count": 1})
    _write(reports / "meeting_brief.json", {"meetings": []})
    _write(reports / "identity_layer.json", {"identities": []})
    _write(reports / "run_evaluation.json", {"score": 86, "data_quality_score": 80, "module_status": {"audit": {"status": "ok", "score": 90}}, "recommendations": ["补采单聊"]})
    _write(reports / "search_results.json", {"stats": {"documents": 10}, "results": []})
    _write(reports / "github_assistant_benchmark.json", {"maturity_score": 64, "capabilities": [{"title": "长期记忆", "maturity": 25, "status": "待建设", "inspired_by": ["mem0"], "dingmemo_mapping": "跨天画像", "gaps": ["缺少遗忘机制"], "next_actions": ["建立 people_memory"]}], "implementation_backlog": ["P0 长期记忆"]})

    report = build_briefing_report(tmp_path)
    html = render_briefing_report_html(report)
    assert report.metrics["审计证据"] == 1
    for text in ["结论总览", "汇报总览", "项目进展", "人员画像", "关系图", "任务风险", "会议文档", "质量缺口", "系统能力"]:
        assert text in html
    assert 'data-tab="system"' not in html
    assert 'data-tab="benchmark"' not in html
    assert "HMS 业务线" in html
    assert "补采单聊" in html
    for banned in ["建议汇报话术", "老板视角自动化", "如果我是员工", "员工真实需求", "下一阶段自动化", "全面助手定位", "运行节奏"]:
        assert banned not in html


def test_briefing_report_result_page_filters_noise_and_product_copy(tmp_path):
    reports = tmp_path / "reports"
    reports.mkdir()
    _write(reports / "professional_audit.json", {
        "executive_findings": ["WMS 22048 告警需要确认是否影响线上推荐"],
        "projects": [{"name": "WMS 告警", "status": "风险暴露", "evidence_count": 3, "people": ["王五"], "channels": ["WMS群"], "risks": [{"text": "22048 推荐错误告警"}], "actions": [], "recommended_moves": ["把风险逐条补 owner、关闭条件、下次检查时间。"]}],
        "evidence_table": [{"text": "22048 推荐错误告警"}],
    })
    _write(reports / "entity_network.json", {"nodes": [], "edges": [], "metrics": {}, "hubs": [], "risk_hotspots": [], "clusters": []})
    _write(reports / "person_graph.json", {"people": [], "role_counts": {}})
    _write(reports / "action_ledger.json", {"items": [
        {"kind": "risk", "priority": "高", "project": "Agent / Skill", "owner": "李四", "text": "我猜gpt都有问题"},
        {"kind": "risk", "priority": "高", "project": "WMS 告警", "owner": "王五", "text": "[图片消息](mediaId=@abc)prod 生产报错"},
    ], "open_count": 2, "risk_count": 2})
    _write(reports / "meeting_brief.json", {"meetings": []})
    _write(reports / "identity_layer.json", {"identities": []})
    _write(reports / "run_evaluation.json", {"score": 86, "data_quality_score": 80, "module_status": {}, "recommendations": []})
    _write(reports / "search_results.json", {"stats": {"documents": 2}, "results": []})
    _write(reports / "github_assistant_benchmark.json", {})
    _write(reports / "comprehensive_assistant.json", {"assistant_positioning": ["系统定位"], "operating_cadence": ["运行节奏"], "follow_ups": []})
    _write(reports / "employee_workbench.json", {"today_cards": [], "focus_inbox": [], "employee_needs": [], "work_moments": [], "automation_backlog": []})
    _write(reports / "boss_workbench.json", {"execution_controls": [{"priority": "高", "project": "WMS 告警", "owner": "王五", "issue": "22048 推荐错误告警", "closure_standard": "确认影响范围、修复时间和验证日志", "escalation_path": "当天未响应升级"}], "automations": [{"title": "老板视角自动化"}]})
    _write(reports / "narrative_summary.json", {"headline": "WMS 告警需闭环", "one_sentence": "22048 推荐错误告警需要确认影响范围", "board_conclusion": "先处理 WMS 告警", "top_conclusions": [], "storyline": [], "progress": [], "decision_points": []})
    _write(reports / "actionable_workpack.json", {"operating_summary": "请王五确认 WMS 告警影响范围", "top_actions": [], "todo_drafts": [], "message_drafts": [], "project_status": []})

    html = render_briefing_report_html(build_briefing_report(tmp_path))

    assert "22048 推荐错误告警" in html
    assert "prod 生产报错" in html
    for banned in ["我猜gpt都有问题", "mediaId", "把风险逐条补 owner", "系统定位", "运行节奏", "老板视角自动化", "建议汇报话术"]:
        assert banned not in html


def test_cli_help_exposes_briefing_report(capsys):
    try:
        main(["--help"])
    except SystemExit as exc:
        assert exc.code == 0
    assert "briefing-report" in capsys.readouterr().out
