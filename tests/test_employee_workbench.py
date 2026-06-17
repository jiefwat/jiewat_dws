import json

from dingmemo.employee_workbench import build_employee_workbench, render_employee_workbench_html
from dingmemo.cli import main


def write_json(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def test_employee_workbench_reframes_system_as_daily_employee_os(tmp_path):
    reports = tmp_path / "reports"
    write_json(reports / "comprehensive_assistant.json", {
        "follow_ups": [{"priority": "高", "project": "HMS", "owner": "张三", "task": "接口异常需要排查", "suggested_next_step": "确认关闭时间", "source": "ledger"}],
        "project_rooms": [{"name": "HMS", "state": "风险暴露但闭环不足", "progress_summary": "HMS 有接口异常", "blockers": ["接口异常"], "next_actions": ["补 owner"], "review_questions": ["谁负责"], "owners": ["张三"]}],
        "colleague_profiles": [{"name": "张三", "collaboration_mode": "风险暴露多", "role_summary": "风险信号源", "projects": ["HMS"], "engagement_suggestions": ["确认 HMS 风险"], "evidence": ["接口异常"]}],
    })
    write_json(reports / "action_ledger.json", {"items": [{"kind": "risk", "priority": "高", "project": "HMS", "owner": "张三", "text": "接口异常", "source": "group"}]})
    write_json(reports / "professional_audit.json", {"projects": [{"name": "HMS", "people": ["张三"], "risks": [{"text": "接口异常"}], "actions": []}]})
    write_json(reports / "meeting_brief.json", {"meetings": [{"title": "HMS周会"}]})
    write_json(reports / "run_evaluation.json", {"score": 86, "recommendations": ["补日志"]})

    report = build_employee_workbench(tmp_path)
    html = render_employee_workbench_html(report)
    assert report.product_thesis.startswith("如果我是员工")
    assert report.today_cards
    assert report.focus_inbox[0].priority == "高"
    assert report.people_briefs[0].name == "张三"
    assert report.project_context_packs[0].name == "HMS"
    for text in ["个人工作台", "聚焦收件箱", "今天建议找谁", "项目上下文包"]:
        assert text in html
    for banned in ["重构原则", "安全边界", "如果我是员工", "员工真实需求", "一天里的使用时刻", "下一阶段自动化"]:
        assert banned not in html


def test_employee_workbench_filters_weak_chat_noise_and_generic_moves(tmp_path):
    reports = tmp_path / "reports"
    write_json(reports / "comprehensive_assistant.json", {
        "follow_ups": [
            {"priority": "高", "project": "Agent / Skill", "owner": "李四", "task": "我猜gpt都有问题", "suggested_next_step": "把风险逐条补 owner、关闭条件、下次检查时间。", "source": "group"},
            {"priority": "高", "project": "WMS 告警", "owner": "王五", "task": "22048 推荐错误告警持续出现", "suggested_next_step": "确认影响范围和验证日志", "source": "group"},
        ],
        "project_rooms": [{"name": "WMS 告警", "state": "风险暴露", "progress_summary": "22048 推荐错误告警持续出现", "blockers": ["22048 推荐错误告警"], "next_actions": ["确认影响范围和验证日志"], "review_questions": ["是否影响线上推荐结果"], "owners": ["王五"]}],
        "colleague_profiles": [],
    })
    write_json(reports / "action_ledger.json", {"items": [
        {"kind": "risk", "priority": "高", "project": "Agent / Skill", "owner": "李四", "text": "你们有这个问题吗", "source": "group"},
        {"kind": "risk", "priority": "高", "project": "WMS 告警", "owner": "王五", "text": "[图片消息](mediaId=@abc)prod 生产报错", "source": "group"},
    ]})
    write_json(reports / "professional_audit.json", {"projects": []})
    write_json(reports / "meeting_brief.json", {"meetings": []})
    write_json(reports / "run_evaluation.json", {"score": 95})

    report = build_employee_workbench(tmp_path)
    html = render_employee_workbench_html(report)

    assert "22048 推荐错误告警" in html
    assert "prod 生产报错" in html
    for banned in ["我猜gpt都有问题", "你们有这个问题吗", "有问题吗", "mediaId", "把风险逐条补 owner"]:
        assert banned not in html


def test_cli_help_exposes_employee_workbench(capsys):
    try:
        main(["--help"])
    except SystemExit as exc:
        assert exc.code == 0
    assert "employee-workbench" in capsys.readouterr().out
