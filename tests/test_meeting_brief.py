import json
from pathlib import Path

from dingmemo.meeting_brief import build_meeting_brief_report


def write_json(path: Path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def test_meeting_brief_combines_calendar_and_minutes(tmp_path):
    raw = tmp_path / "raw"
    write_json(raw / "calendar_events.json", {"result": {"events": [{"summary": "BI Agent 评审", "attendees": [{"displayName": "张三"}, {"displayName": "李四"}]}]}})
    write_json(raw / "minutes_mine.json", {"result": {"minutesDetails": [{"title": "BI Agent 评审", "summary": "结论：先上线灰度。需要补齐风险清单", "speakerStats": [{"name": "张三"}]}]}})

    report = build_meeting_brief_report(tmp_path)
    meeting = report.meetings[0]

    assert meeting.title == "BI Agent 评审"
    assert "张三" in meeting.attendees
    assert meeting.decisions
    assert meeting.actions
    assert meeting.matched_minutes


def test_meeting_brief_recommends_detail_expansion_when_no_minutes(tmp_path):
    write_json(tmp_path / "raw" / "calendar_events.json", {"result": {"events": [{"summary": "项目会", "attendees": []}]}})

    report = build_meeting_brief_report(tmp_path)

    assert report.meetings[0].matched_minutes is False
    assert any("听记详情" in item for item in report.recommendations)
