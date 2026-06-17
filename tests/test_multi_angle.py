import json
from pathlib import Path

from dingmemo.multi_angle import build_multi_angle_report, render_multi_angle_html


def write_json(path: Path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def test_build_multi_angle_report_extracts_people_projects_and_dimensions(tmp_path):
    raw = tmp_path / "raw"
    write_json(raw / "calendar_events.json", {
        "result": {"events": [{
            "summary": "BI Agent沟通会",
            "start": {"dateTime": "2026-06-12T15:00:00+08:00"},
            "end": {"dateTime": "2026-06-12T16:00:00+08:00"},
            "attendees": [{"displayName": "方结", "self": True}, {"displayName": "张三"}],
        }]}, "success": True
    })
    write_json(raw / "mentions.json", {
        "result": {"conversationMessagesList": [{
            "title": "agents开发群",
            "messages": [{"sender": "李四", "content": "@方结 BI Agent 这个任务需要确认", "createTime": "2026-06-12 15:13:30"}],
        }]}, "success": True
    })
    write_json(raw / "top_conversations.json", {
        "result": {"conversations": [{"title": "BI Agent项目群", "unreadPoint": 3, "notificationOff": 0}]}, "success": True
    })
    write_json(raw / "todo_open.json", {"result": {"todoCards": [{"subject": "补齐BI Agent方案", "priority": 20}]}})
    write_json(raw / "minutes_mine.json", {"result": {"minutesDetails": [{"title": "BI Agent方案讨论", "startTime": 1781273906000}]}})

    report = build_multi_angle_report(tmp_path, query="BI Agent")

    assert report.query == "BI Agent"
    assert any(person.name == "方结" for person in report.people)
    assert any(person.name == "张三" for person in report.people)
    assert any(project.name == "BI Agent" for project in report.projects)
    assert report.dimensions["meeting"].score > 0
    assert report.dimensions["communication"].score > 0
    assert report.dimensions["task"].score > 0
    assert report.recommendations


def test_render_multi_angle_html_contains_core_sections(tmp_path):
    raw = tmp_path / "raw"
    write_json(raw / "calendar_events.json", {"result": {"events": []}, "success": True})
    write_json(raw / "mentions.json", {"result": {"conversationMessagesList": []}, "success": True})
    write_json(raw / "top_conversations.json", {"result": {"conversations": []}, "success": True})
    report = build_multi_angle_report(tmp_path, query="测试项目")
    html = render_multi_angle_html(report)

    assert "多角度工作画像" in html
    assert "人的画像" in html
    assert "项目进展" in html
    assert "任务与风险" in html
    assert "数据质量" in html


def test_multi_angle_filters_minutes_outside_plan_window(tmp_path):
    write_json(tmp_path / "plan.json", {"commands": [{"name": "mentions", "flags": {"start": "2026-06-11T00:00:00+08:00", "end": "2026-06-12T23:59:59+08:00"}}]})
    raw = tmp_path / "raw"
    write_json(raw / "minutes_mine.json", {"result": {"minutesDetails": [
        {"title": "历史会议", "startTime": 1780650384000},
        {"title": "当天会议", "startTime": 1781273906000}
    ]}})
    report = build_multi_angle_report(tmp_path, query="当天")
    names = [project.name for project in report.projects]
    assert "历史会议" not in names
    assert "当天" in names
    assert any("听记接口返回了时间窗外数据" in item for item in report.data_quality)
