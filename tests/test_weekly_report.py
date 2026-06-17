import json

from dingmemo.cli import main
from dingmemo.weekly_report import build_weekly_report, render_weekly_report_html


def _write(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def test_weekly_report_builds_personal_draft_from_dws_raw_artifacts(tmp_path):
    raw = tmp_path / "raw"
    _write(raw / "current_user.json", {
        "success": True,
        "result": [{"orgEmployeeModel": {"orgUserName": "方结", "depts": [{"deptName": "Agent智能"}]}}],
    })
    _write(raw / "mentions.json", {
        "success": True,
        "result": {"conversationMessagesList": [{
            "title": "agents开发群",
            "messages": [
                {"sender": "Cindy", "createTime": "2026-06-15 14:37:02", "content": "@方结 接口到现在还没通呢，明天要开周会了哦"},
                {"sender": "马浩", "createTime": "2026-06-15 15:40:17", "content": "@方结 能出个人参与的吗"},
            ],
        }]},
    })
    _write(raw / "calendar_events.json", {
        "success": True,
        "result": {"events": [{
            "title": "AI 周会",
            "startTime": "2026-06-13 10:00:00",
            "attendees": [{"displayName": "方结"}, {"displayName": "Cindy"}],
        }]},
    })
    _write(raw / "todo_open.json", {
        "result": {"todoCards": [{"subject": "补齐接口联调", "priority": 40, "taskId": "todo-1"}]},
    })
    _write(raw / "top_conversations.json", {
        "success": True,
        "result": {"conversations": [
            {"title": "agents开发群", "unreadPoint": 2, "lastMsgCreateAt": 1781511003067},
            {"title": "HMS业务线产研群", "unreadPoint": 0, "lastMsgCreateAt": 1781508795052},
        ]},
    })
    _write(raw / "minutes_mine.json", {
        "success": True,
        "result": {"minutesDetails": [{"title": "AI协同开发效率提升", "durationMicros": 926163000}]},
    })
    _write(raw / "report_sent.json", {"success": True, "result": {"report_list": []}})
    _write(raw / "oa_pending.json", {"success": True, "result": {"processInstanceList": []}})

    report = build_weekly_report(tmp_path, days=7)

    assert report.user_name == "方结"
    assert report.metrics["被@消息"] == 2
    assert report.metrics["会议/日程"] == 1
    assert report.metrics["开放待办"] == 1
    assert any("接口到现在还没通" in item.text for item in report.risks)
    assert any("补齐接口联调" in item.text for item in report.next_week_plan)
    assert "agents开发群" in report.weekly_draft


def test_weekly_report_html_is_standalone_precise_and_copyable(tmp_path):
    raw = tmp_path / "raw"
    _write(raw / "current_user.json", {"result": [{"orgEmployeeModel": {"orgUserName": "方结"}}]})
    _write(raw / "mentions.json", {
        "result": {"conversationMessagesList": [{
            "title": "项目群",
            "messages": [{"sender": "同事A", "createTime": "2026-06-15 09:00:00", "content": "@方结 请确认周报口径"}],
        }]}
    })
    _write(raw / "todo_open.json", {"result": {"todoCards": []}})
    _write(raw / "calendar_events.json", {"result": {"events": []}})

    html = render_weekly_report_html(build_weekly_report(tmp_path, days=7))

    for text in ["个人周报", "可复制周报正文", "证据流水", "数据缺口", "请确认周报口径"]:
        assert text in html
    assert "<html" in html
    assert "mediaId" not in html


def test_cli_help_exposes_weekly_report(capsys):
    try:
        main(["--help"])
    except SystemExit as exc:
        assert exc.code == 0
    assert "weekly-report" in capsys.readouterr().out
