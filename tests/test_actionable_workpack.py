import csv
import json
from pathlib import Path

from dingmemo.actionable_workpack import build_actionable_workpack, write_actionable_workpack_outputs, render_today_brief_md
from dingmemo.cli import main


def write_json(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def test_actionable_workpack_outputs_real_work_files(tmp_path):
    reports = tmp_path / "reports"
    write_json(reports / "narrative_summary.json", {
        "board_conclusion": "围绕 HMS 建立责任闭环。",
        "decision_points": [{"priority": "高", "decision": "为 HMS 指定闭环 owner", "owner": "张三", "rationale": "接口异常", "due_hint": "今天"}],
        "progress": [{"project": "HMS", "stage": "风险暴露但闭环不足", "progress": "HMS 有 20 条证据", "blocker": "接口异常", "next_milestone": "补 owner", "owner_hint": "张三"}],
        "open_questions": ["HMS 的 owner 是否明确？"],
    })
    write_json(reports / "employee_workbench.json", {
        "focus_inbox": [{"priority": "高", "project": "HMS", "owner": "张三", "message": "接口异常", "action": "确认关闭时间", "source": "group"}],
        "people_briefs": [{"name": "张三", "talk_about": ["确认 HMS 风险"], "suggested_message": "请确认 HMS 当前状态", "evidence": ["群聊证据"]}],
        "today_cards": [{"title": "处理 HMS", "priority": "高"}],
        "project_context_packs": [],
    })
    write_json(reports / "boss_workbench.json", {"execution_controls": [{"priority": "高", "project": "HMS", "owner": "张三", "issue": "接口异常", "closure_standard": "给出关闭时间", "escalation_path": "未响应升级"}]})
    write_json(reports / "comprehensive_assistant.json", {"work_logs": [{"x": 1}], "retrospectives": [{"project": "HMS", "issue": "接口异常", "likely_cause": "缺 owner", "prevention": ["补 owner"], "review_questions": ["谁负责"]}]})

    pack = build_actionable_workpack(tmp_path)
    paths = write_actionable_workpack_outputs(pack, reports)
    assert pack.top_actions
    assert pack.message_drafts
    assert any(path.name == "workpack_todo_drafts.csv" for path in paths)
    assert (reports / "workpack_today_brief.md").exists()
    assert "今日工作简报" in render_today_brief_md(pack)
    with (reports / "workpack_todo_drafts.csv").open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert rows[0]["project"] == "HMS"


def test_actionable_workpack_filters_weak_actions_and_generic_copy(tmp_path):
    reports = tmp_path / "reports"
    write_json(reports / "narrative_summary.json", {
        "board_conclusion": "WMS 告警需要当天确认影响范围。",
        "decision_points": [{"priority": "高", "decision": "推进 WMS 告警 的闭环", "owner": "王五", "rationale": "22048 推荐错误告警", "due_hint": "今天"}],
        "progress": [{"project": "WMS 告警", "stage": "风险暴露", "progress": "22048 推荐错误告警持续出现", "blocker": "22048 推荐错误告警", "next_milestone": "确认影响范围和验证日志", "owner_hint": "王五"}],
        "open_questions": [],
    })
    write_json(reports / "employee_workbench.json", {
        "focus_inbox": [
            {"priority": "高", "project": "Agent / Skill", "owner": "李四", "message": "有问题吗", "action": "把风险逐条补 owner、关闭条件、下次检查时间。", "source": "group"},
            {"priority": "高", "project": "WMS 告警", "owner": "王五", "message": "[图片消息](mediaId=@abc)prod 生产报错", "action": "确认影响范围和验证日志", "source": "group"},
        ],
        "people_briefs": [],
        "today_cards": [],
        "project_context_packs": [],
    })
    write_json(reports / "boss_workbench.json", {"execution_controls": []})
    write_json(reports / "comprehensive_assistant.json", {"work_logs": [], "retrospectives": []})

    pack = build_actionable_workpack(tmp_path)
    html = pack.operating_summary + "\n" + "\n".join(f"{x.title} {x.next_action} {x.evidence}" for x in pack.top_actions)

    assert "prod 生产报错" in html
    for banned in ["有问题吗", "mediaId", "把风险逐条补 owner", "本工作包已进一步落成"]:
        assert banned not in html


def test_cli_help_exposes_actionable_workpack(capsys):
    try:
        main(["--help"])
    except SystemExit as exc:
        assert exc.code == 0
    assert "actionable-workpack" in capsys.readouterr().out
