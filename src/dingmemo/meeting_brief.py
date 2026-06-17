import json
from dataclasses import dataclass, field
from html import escape
from pathlib import Path
from typing import List

from .signals import ACTION_WORDS, DECISION_WORDS, RISK_WORDS, add_unique, compact, get_path, load_json
from .report_io import to_dict



@dataclass
class MeetingBrief:
    title: str
    attendees: List[str] = field(default_factory=list)
    matched_minutes: bool = False
    speakers: List[str] = field(default_factory=list)
    summary: str = ""
    actions: List[str] = field(default_factory=list)
    decisions: List[str] = field(default_factory=list)
    risks: List[str] = field(default_factory=list)
    evidence: List[str] = field(default_factory=list)


@dataclass
class MeetingBriefReport:
    run_dir: str
    meetings: List[MeetingBrief]
    recommendations: List[str]


def build_meeting_brief_report(run_dir: Path) -> MeetingBriefReport:
    run_dir = Path(run_dir)
    minutes = get_path(load_json(run_dir / "raw" / "minutes_mine.json"), "result", "minutesDetails", default=[]) or []
    meetings: List[MeetingBrief] = []
    for event in get_path(load_json(run_dir / "raw" / "calendar_events.json"), "result", "events", default=[]) or []:
        title = event.get("summary") or "未命名会议"
        brief = MeetingBrief(title=title)
        for attendee in event.get("attendees") or []:
            add_unique(brief.attendees, attendee.get("displayName"), 20)
        add_unique(brief.evidence, f"日程：{title}")
        matched = _match_minute(title, minutes)
        if matched:
            brief.matched_minutes = True
            brief.summary = compact(matched.get("summary") or matched.get("abstract") or matched.get("title") or "", 500)
            add_unique(brief.evidence, f"听记：{matched.get('title') or title}")
            for speaker in matched.get("speakerStats") or matched.get("speakers") or []:
                if isinstance(speaker, dict):
                    add_unique(brief.speakers, speaker.get("name") or speaker.get("speakerName"), 20)
                else:
                    add_unique(brief.speakers, str(speaker), 20)
            _extract_lines(brief, " ".join([brief.summary, json.dumps(matched, ensure_ascii=False)[:1200]]))
        meetings.append(brief)
    if not meetings:
        for minute in minutes[:20]:
            title = minute.get("title") or "未命名听记"
            brief = MeetingBrief(title=title, matched_minutes=True, summary=compact(minute.get("summary") or "", 500))
            _extract_lines(brief, json.dumps(minute, ensure_ascii=False)[:1500])
            meetings.append(brief)
    return MeetingBriefReport(str(run_dir), meetings, _recommendations(meetings))


def write_meeting_brief_outputs(report: MeetingBriefReport, out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "meeting_brief.json"
    html_path = out_dir / "meeting_brief.html"
    json_path.write_text(json.dumps(to_dict(report), ensure_ascii=False, indent=2), encoding="utf-8")
    html_path.write_text(render_meeting_brief_html(report), encoding="utf-8")
    return [json_path, html_path]


def render_meeting_brief_html(report: MeetingBriefReport) -> str:
    cards = "".join(_card(m) for m in report.meetings) or "<p>暂无会议</p>"
    recs = "".join(f"<li>{escape(x)}</li>" for x in report.recommendations)
    return f'<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><title>DingMemo 会议 Brief</title><style>body{{font-family:Arial,"PingFang SC",sans-serif;background:#f7efdd;color:#17211d}}main{{max-width:1100px;margin:40px auto}}article,.box{{background:#fffaf0;margin:12px 0;padding:18px;border-radius:20px}}span{{display:inline-block;background:#e5f0e8;border-radius:999px;padding:5px 9px;margin:3px}}</style></head><body><main><h1>会议 Brief</h1>{cards}<div class="box"><h2>建议</h2><ul>{recs}</ul></div></main></body></html>'


def _match_minute(title: str, minutes: list):
    for minute in minutes:
        minute_title = minute.get("title") or ""
        if title and (title in minute_title or minute_title in title):
            return minute
    title_tokens = set(title.lower().split())
    for minute in minutes:
        minute_tokens = set((minute.get("title") or "").lower().split())
        if title_tokens and title_tokens & minute_tokens:
            return minute
    return None


def _extract_lines(brief: MeetingBrief, text: str) -> None:
    chunks = [c.strip() for c in text.replace("。", "。\n").replace("；", "；\n").splitlines() if c.strip()]
    for chunk in chunks:
        if any(word in chunk for word in ACTION_WORDS):
            add_unique(brief.actions, compact(chunk, 140), 8)
        if any(word in chunk for word in DECISION_WORDS):
            add_unique(brief.decisions, compact(chunk, 140), 8)
        if any(word in chunk for word in RISK_WORDS):
            add_unique(brief.risks, compact(chunk, 140), 8)


def _recommendations(meetings: List[MeetingBrief]) -> List[str]:
    items = []
    if any(not m.matched_minutes for m in meetings):
        items.append("部分会议缺少听记详情，建议通过 minutes 详情补采发言人、摘要、待办和思维导图。")
    if any(m.actions for m in meetings):
        items.append("会议行动项应进入任务风险账本，并在确认后生成钉钉待办草稿。")
    if not meetings:
        items.append("当天没有会议信号，可跳过会议 Brief。")
    return items


def _card(m: MeetingBrief) -> str:
    attendees = "".join(f"<span>{escape(x)}</span>" for x in m.attendees) or "<span>无参会人</span>"
    actions = "".join(f"<li>{escape(x)}</li>" for x in m.actions) or "<li>暂无动作</li>"
    decisions = "".join(f"<li>{escape(x)}</li>" for x in m.decisions) or "<li>暂无决策</li>"
    risks = "".join(f"<li>{escape(x)}</li>" for x in m.risks) or "<li>暂无风险</li>"
    return f'<article><h2>{escape(m.title)}</h2><p>听记匹配：{m.matched_minutes}</p><p>{attendees}</p><p>{escape(m.summary)}</p><h3>动作</h3><ul>{actions}</ul><h3>决策</h3><ul>{decisions}</ul><h3>风险</h3><ul>{risks}</ul></article>'
