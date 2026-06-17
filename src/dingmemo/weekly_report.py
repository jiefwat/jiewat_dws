import json
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from html import escape
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from .report_io import to_dict


@dataclass
class WeeklyItem:
    title: str
    text: str
    source: str
    time: str = ""
    actor: str = ""
    evidence: str = ""
    priority: str = "中"


@dataclass
class WeeklyTheme:
    name: str
    evidence_count: int
    signals: List[str] = field(default_factory=list)


@dataclass
class WeeklyReport:
    title: str
    run_dir: str
    user_name: str
    department: str
    period_label: str
    generated_at: str
    metrics: Dict[str, int]
    themes: List[WeeklyTheme]
    progress: List[WeeklyItem]
    risks: List[WeeklyItem]
    next_week_plan: List[WeeklyItem]
    collaborators: List[WeeklyItem]
    evidence: List[WeeklyItem]
    data_gaps: List[str]
    weekly_draft: str


def build_weekly_report(run_dir: Path, days: int = 7, title: str = "个人周报") -> WeeklyReport:
    run_dir = Path(run_dir)
    raw_dir = run_dir / "raw"
    data = {path.name: _load_json(path) for path in raw_dir.glob("*.json")} if raw_dir.exists() else {}
    user_name, department = _user_profile(data.get("current_user.json", {}))
    generated_at = datetime.now().strftime("%Y-%m-%d %H:%M")
    period_label = _period_label(days)

    mentions = _mention_items(data.get("mentions.json", {}))
    calendars = _calendar_items(data.get("calendar_events.json", {}))
    todos = _todo_items(data.get("todo_open.json", {}))
    conversations = _conversation_items(data.get("top_conversations.json", {}))
    minutes = _minutes_items(data.get("minutes_mine.json", {}))
    sent_reports = _sent_report_items(data.get("report_sent.json", {}))
    pending_oa = _oa_items(data.get("oa_pending.json", {}))

    evidence = [*mentions, *calendars, *todos, *conversations, *minutes, *sent_reports, *pending_oa]
    themes = _themes(conversations, mentions, calendars, minutes)
    risks = _risks(mentions, todos, conversations)
    progress = _progress(sent_reports, mentions, calendars, minutes, conversations)
    next_week_plan = _next_week_plan(todos, risks, mentions)
    collaborators = _collaborators(mentions, calendars)
    metrics = {
        "被@消息": len(mentions),
        "会议/日程": len(calendars),
        "开放待办": len(todos),
        "活跃会话": len(conversations),
        "AI听记": len(minutes),
        "已发日志": len(sent_reports),
        "待处理审批": len(pending_oa),
    }
    data_gaps = _data_gaps(data, sent_reports, minutes, calendars, mentions)
    draft = _weekly_draft(user_name, period_label, themes, progress, risks, next_week_plan, data_gaps)
    return WeeklyReport(
        title=title,
        run_dir=str(run_dir),
        user_name=user_name,
        department=department,
        period_label=period_label,
        generated_at=generated_at,
        metrics=metrics,
        themes=themes,
        progress=progress,
        risks=risks,
        next_week_plan=next_week_plan,
        collaborators=collaborators,
        evidence=evidence[:120],
        data_gaps=data_gaps,
        weekly_draft=draft,
    )


def write_weekly_report_outputs(report: WeeklyReport, out_dir: Path) -> List[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "weekly_report.json"
    html_path = out_dir / "weekly_report.html"
    json_path.write_text(json.dumps(to_dict(report), ensure_ascii=False, indent=2), encoding="utf-8")
    html_path.write_text(render_weekly_report_html(report), encoding="utf-8")
    return [json_path, html_path]


def render_weekly_report_html(report: WeeklyReport) -> str:
    metrics = "".join(f"<article><b>{value}</b><span>{escape(key)}</span></article>" for key, value in report.metrics.items())
    themes = "".join(_theme_card(item) for item in report.themes) or '<p class="empty">暂无足够主题信号</p>'
    progress = "".join(_item_card(item) for item in report.progress) or '<p class="empty">暂无可归纳进展，建议补充日报或项目文档。</p>'
    risks = "".join(_item_card(item) for item in report.risks) or '<p class="empty">未发现明确阻塞词，但仍需结合项目事实确认。</p>'
    plans = "".join(_item_card(item) for item in report.next_week_plan) or '<p class="empty">暂无开放待办，可从风险项转计划。</p>'
    collaborators = "".join(_person_chip(item) for item in report.collaborators) or '<p class="empty">暂无高频协作人信号</p>'
    gaps = "".join(f"<li>{escape(item)}</li>" for item in report.data_gaps) or "<li>本次采集未发现明显数据缺口。</li>"
    evidence = "".join(_evidence_row(item) for item in report.evidence) or '<tr><td colspan="5">暂无证据</td></tr>'
    draft = escape(report.weekly_draft)
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{escape(report.title)}</title>
  <style>{_css()}</style>
</head>
<body>
  <main class="page">
    <header class="hero">
      <div>
        <p class="eyebrow">DingMemo Weekly · dws evidence mode</p>
        <h1>{escape(report.title)}</h1>
        <p class="lead">基于本地 dws 只读采集结果生成。每条判断尽量落到消息、日程、待办、听记或日志证据；不足处明确标为数据缺口。</p>
      </div>
      <aside class="identity">
        <span>汇报人</span><b>{escape(report.user_name)}</b>
        <small>{escape(report.department or "未识别部门")}</small>
        <small>{escape(report.period_label)}</small>
      </aside>
    </header>

    <section class="metrics">{metrics}</section>

    <section class="panel draft">
      <div class="section-title"><span>01</span><h2>可复制周报正文</h2><p>适合粘贴到钉钉周报，提交前建议人工核对事实和措辞。</p></div>
      <pre>{draft}</pre>
    </section>

    <section class="grid two">
      <article class="panel">
        <div class="section-title"><span>02</span><h2>本周重点主题</h2><p>从会话、@我、日程、听记标题聚类。</p></div>
        <div class="cards">{themes}</div>
      </article>
      <article class="panel">
        <div class="section-title"><span>03</span><h2>高频协作对象</h2><p>从 @ 发送人和日程参与者提取。</p></div>
        <div class="people">{collaborators}</div>
      </article>
    </section>

    <section class="grid three">
      <article class="panel"><div class="section-title"><span>04</span><h2>本周进展</h2></div><div class="cards">{progress}</div></article>
      <article class="panel risk"><div class="section-title"><span>05</span><h2>风险与阻塞</h2></div><div class="cards">{risks}</div></article>
      <article class="panel plan"><div class="section-title"><span>06</span><h2>下周计划</h2></div><div class="cards">{plans}</div></article>
    </section>

    <section class="panel">
      <div class="section-title"><span>07</span><h2>数据缺口</h2><p>这些缺口会影响周报完整度，不代表工作不存在。</p></div>
      <ul class="gaps">{gaps}</ul>
    </section>

    <section class="panel evidence">
      <div class="section-title"><span>08</span><h2>证据流水</h2><p>用于回溯周报来源，默认只展示本地采集到的可访问记录。</p></div>
      <table><thead><tr><th>来源</th><th>时间</th><th>对象</th><th>主题</th><th>证据</th></tr></thead><tbody>{evidence}</tbody></table>
    </section>
  </main>
</body>
</html>"""


def _load_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _user_profile(payload: Dict[str, Any]) -> tuple:
    result = payload.get("result") if isinstance(payload, dict) else None
    profile = result[0].get("orgEmployeeModel", {}) if isinstance(result, list) and result else {}
    departments = [item.get("deptName", "") for item in profile.get("depts", []) if item.get("deptName")]
    return profile.get("orgUserName") or "我", " / ".join(departments)


def _mention_items(payload: Dict[str, Any]) -> List[WeeklyItem]:
    out: List[WeeklyItem] = []
    groups = _dig(payload, "result", "conversationMessagesList", default=[])
    for group in groups if isinstance(groups, list) else []:
        title = str(group.get("title") or "未命名会话")
        for msg in group.get("messages", []) if isinstance(group.get("messages"), list) else []:
            text = _clean_text(msg.get("content", ""))
            if not text:
                continue
            out.append(WeeklyItem(title=title, text=text, source="@我", time=str(msg.get("createTime") or ""), actor=str(msg.get("sender") or ""), evidence=text))
    return out


def _calendar_items(payload: Dict[str, Any]) -> List[WeeklyItem]:
    out: List[WeeklyItem] = []
    events = _dig(payload, "result", "events", default=[])
    for event in events if isinstance(events, list) else []:
        title = _clean_text(event.get("title") or event.get("summary") or "未命名日程")
        attendees = event.get("attendees", []) if isinstance(event.get("attendees"), list) else []
        people = "、".join(str(item.get("displayName") or item.get("name") or "") for item in attendees[:8]).strip("、")
        text = f"参与人：{people}" if people else "无参与人明细"
        out.append(WeeklyItem(title=title, text=text, source="日程", time=_format_time(event.get("startTime")), actor=people, evidence=title))
    return out


def _todo_items(payload: Dict[str, Any]) -> List[WeeklyItem]:
    cards = _dig(payload, "result", "todoCards", default=[])
    out = []
    for card in cards if isinstance(cards, list) else []:
        subject = _clean_text(card.get("subject") or "未命名待办")
        priority = "高" if int(card.get("priority") or 0) >= 40 else "中"
        out.append(WeeklyItem(title="开放待办", text=subject, source="待办", time=_format_time(card.get("dueTime") or card.get("createdTime")), evidence=subject, priority=priority))
    return out


def _conversation_items(payload: Dict[str, Any]) -> List[WeeklyItem]:
    conversations = _dig(payload, "result", "conversations", default=[])
    out = []
    for item in conversations if isinstance(conversations, list) else []:
        title = _clean_text(item.get("title") or "未命名会话")
        unread = int(item.get("unreadPoint") or 0)
        text = f"未读 {unread}，消息提醒{'关闭' if item.get('notificationOff') else '开启'}"
        out.append(WeeklyItem(title=title, text=text, source="会话", time=_format_time(item.get("lastMsgCreateAt")), evidence=title, priority="高" if unread else "中"))
    return out


def _minutes_items(payload: Dict[str, Any]) -> List[WeeklyItem]:
    minutes = _dig(payload, "result", "minutesDetails", default=[])
    out = []
    for item in minutes if isinstance(minutes, list) else []:
        title = _clean_text(item.get("title") or "未命名听记")
        duration = int(item.get("durationMicros") or 0) // 1_000_000 // 60
        out.append(WeeklyItem(title=title, text=f"时长约 {duration} 分钟", source="AI听记", time=_format_time(item.get("startTime")), evidence=title))
    return out


def _sent_report_items(payload: Dict[str, Any]) -> List[WeeklyItem]:
    reports = _dig(payload, "result", "report_list", default=[])
    out = []
    for item in reports if isinstance(reports, list) else []:
        title = _clean_text(item.get("title") or item.get("templateName") or "已发日志")
        text = _clean_text(item.get("content") or item.get("summary") or title)
        out.append(WeeklyItem(title=title, text=text, source="日志", time=_format_time(item.get("createTime") or item.get("sendTime")), evidence=text))
    return out


def _oa_items(payload: Dict[str, Any]) -> List[WeeklyItem]:
    items = _dig(payload, "result", "processInstanceList", default=[])
    return [WeeklyItem(title=_clean_text(item.get("title") or "待处理审批"), text=_clean_text(item.get("title") or "待处理审批"), source="审批", time=_format_time(item.get("createTime"))) for item in items if isinstance(item, dict)]


def _themes(*groups: Iterable[WeeklyItem]) -> List[WeeklyTheme]:
    counter: Counter = Counter()
    samples: Dict[str, List[str]] = {}
    for group in groups:
        for item in group:
            for token in _tokens(item.title + " " + item.text):
                counter[token] += 1
                samples.setdefault(token, [])
                if len(samples[token]) < 3:
                    samples[token].append(item.title)
    return [WeeklyTheme(name=name, evidence_count=count, signals=samples.get(name, [])) for name, count in counter.most_common(8)]


def _risks(mentions: List[WeeklyItem], todos: List[WeeklyItem], conversations: List[WeeklyItem]) -> List[WeeklyItem]:
    keywords = ("风险", "阻塞", "问题", "异常", "报错", "告警", "还没通", "没通", "确认", "缺", "延期", "线上")
    risks = [item for item in mentions if any(word in item.text for word in keywords)]
    risks.extend(item for item in todos if item.priority == "高")
    risks.extend(item for item in conversations if item.priority == "高")
    return _dedupe_items(risks)[:12]


def _progress(sent_reports: List[WeeklyItem], mentions: List[WeeklyItem], calendars: List[WeeklyItem], minutes: List[WeeklyItem], conversations: List[WeeklyItem]) -> List[WeeklyItem]:
    progress = list(sent_reports[:6])
    progress.extend(item for item in mentions if any(word in item.text for word in ("完成", "输出", "上线", "通过", "推进", "出个人参与")))
    progress.extend(calendars[:4])
    progress.extend(minutes[:4])
    if not progress:
        progress.extend(conversations[:5])
    return _dedupe_items(progress)[:12]


def _next_week_plan(todos: List[WeeklyItem], risks: List[WeeklyItem], mentions: List[WeeklyItem]) -> List[WeeklyItem]:
    plans = list(todos[:8])
    for item in risks[:6]:
        plans.append(WeeklyItem(title="风险跟进", text=f"跟进：{item.text}", source=item.source, time=item.time, actor=item.actor, evidence=item.evidence, priority=item.priority))
    for item in mentions:
        if any(word in item.text for word in ("明天", "下周", "周会", "需要", "请", "确认")):
            plans.append(WeeklyItem(title="协同确认", text=item.text, source=item.source, time=item.time, actor=item.actor, evidence=item.evidence))
    return _dedupe_items(plans)[:12]


def _collaborators(mentions: List[WeeklyItem], calendars: List[WeeklyItem]) -> List[WeeklyItem]:
    counter: Counter = Counter()
    for item in mentions:
        if item.actor:
            counter[item.actor] += 2
    for item in calendars:
        for name in re.split(r"[、,，\s]+", item.actor):
            if name:
                counter[name] += 1
    return [WeeklyItem(title=name, text=f"{count} 条协作信号", source="协作", evidence=name) for name, count in counter.most_common(12)]


def _data_gaps(data: Dict[str, Any], sent_reports: List[WeeklyItem], minutes: List[WeeklyItem], calendars: List[WeeklyItem], mentions: List[WeeklyItem]) -> List[str]:
    gaps = []
    if not sent_reports:
        gaps.append("未读取到本周已发送日志，周报进展主要从 @我、日程、待办和听记推断。")
    if not minutes:
        gaps.append("未读取到本周 AI 听记，会议结论可能不完整。")
    if not calendars:
        gaps.append("未读取到本周日程，会议参与与节奏判断不足。")
    if not mentions:
        gaps.append("未读取到 @我消息，协作请求和阻塞识别会偏少。")
    if "report_received.json" in data and not _dig(data["report_received.json"], "result", "report_list", default=[]):
        gaps.append("未读取到收到的日志，无法对齐他人周报上下文。")
    return gaps[:8]


def _weekly_draft(user_name: str, period_label: str, themes: List[WeeklyTheme], progress: List[WeeklyItem], risks: List[WeeklyItem], plans: List[WeeklyItem], gaps: List[str]) -> str:
    def lines(items: List[Any], getter) -> List[str]:
        return [f"- {getter(item)}" for item in items[:5]]

    parts = [
        f"【个人周报】{user_name}｜{period_label}",
        "",
        "一、本周重点",
        *lines(themes, lambda item: f"{item.name}：{item.evidence_count} 条证据信号"),
        "",
        "二、本周进展",
        *lines(progress, lambda item: f"{item.title} - {item.text}（来源：{item.source}）"),
        "",
        "三、风险/阻塞",
        *(lines(risks, lambda item: f"{item.text}（来源：{item.source}{' / ' + item.actor if item.actor else ''}）") if risks else ["- 暂未从本次采集中识别到明确风险，建议人工补充项目事实。"]),
        "",
        "四、下周计划",
        *lines(plans, lambda item: f"{item.text}（来源：{item.source}）"),
        "",
        "五、数据说明",
        *(lines([WeeklyItem("", gap, "数据缺口") for gap in gaps], lambda item: item.text) if gaps else ["- 本次周报基于 dws 可访问数据自动生成，提交前已预留人工核对。"]),
    ]
    return "\n".join(parts)


def _theme_card(item: WeeklyTheme) -> str:
    signals = "".join(f"<li>{escape(signal)}</li>" for signal in item.signals)
    return f'<div class="theme"><b>{escape(item.name)}</b><span>{item.evidence_count} 条证据</span><ul>{signals}</ul></div>'


def _item_card(item: WeeklyItem) -> str:
    meta = " · ".join(part for part in [item.source, item.time, item.actor] if part)
    return f'<div class="item {escape(item.priority)}"><strong>{escape(item.title)}</strong><p>{escape(item.text)}</p><small>{escape(meta)}</small></div>'


def _person_chip(item: WeeklyItem) -> str:
    return f'<span class="person"><b>{escape(item.title)}</b><small>{escape(item.text)}</small></span>'


def _evidence_row(item: WeeklyItem) -> str:
    return f"<tr><td>{escape(item.source)}</td><td>{escape(item.time)}</td><td>{escape(item.actor)}</td><td>{escape(item.title)}</td><td>{escape(item.evidence or item.text)}</td></tr>"


def _dig(value: Any, *keys: str, default: Any = None) -> Any:
    cur = value
    for key in keys:
        if not isinstance(cur, dict):
            return default
        cur = cur.get(key)
    return default if cur is None else cur


def _clean_text(value: Any) -> str:
    text = str(value or "")
    text = re.sub(r"mediaId=[^\s)）]+", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:260]


def _tokens(text: str) -> List[str]:
    candidates = re.findall(r"[A-Za-z][A-Za-z0-9_-]{2,}|[\u4e00-\u9fff]{2,12}", text)
    stop = {"方结", "未命名会话", "参与人", "消息提醒开启", "消息提醒关闭", "接口到现在还没通呢"}
    return [item for item in candidates if item not in stop][:12]


def _format_time(value: Any) -> str:
    if value in (None, ""):
        return ""
    if isinstance(value, str):
        return value[:19]
    try:
        number = int(value)
    except (TypeError, ValueError):
        return str(value)
    seconds = number / 1000 if number > 10_000_000_000 else number
    try:
        return datetime.fromtimestamp(seconds).strftime("%Y-%m-%d %H:%M")
    except (OSError, OverflowError, ValueError):
        return str(value)


def _period_label(days: int) -> str:
    end = datetime.now()
    start = end - timedelta(days=max(days - 1, 0))
    return f"{start:%Y-%m-%d} 至 {end:%Y-%m-%d}"


def _dedupe_items(items: List[WeeklyItem]) -> List[WeeklyItem]:
    seen = set()
    out = []
    for item in items:
        key = (item.title, item.text, item.source)
        if key in seen:
            continue
        seen.add(key)
        out.append(item)
    return out


def _css() -> str:
    return """
:root{--ink:#17211b;--muted:#617067;--paper:#f5f0e4;--panel:#fffaf0;--line:#d8ccb8;--green:#0f6b4d;--blue:#244d73;--amber:#b76b17;--red:#a13d2d;--shadow:0 22px 60px rgba(44,34,18,.12)}
*{box-sizing:border-box}body{margin:0;background:radial-gradient(circle at 20% 0%,#e6f0dc 0,transparent 32%),linear-gradient(135deg,#f7f0df,#edf4ed 55%,#f4ead8);color:var(--ink);font-family:"Avenir Next","PingFang SC","Noto Sans CJK SC",sans-serif}
.page{width:min(1240px,94vw);margin:0 auto;padding:42px 0 64px}.hero{display:grid;grid-template-columns:1fr 280px;gap:28px;align-items:stretch;margin-bottom:24px}.hero>div,.identity,.panel,.metrics article{background:rgba(255,250,240,.88);border:1px solid var(--line);box-shadow:var(--shadow);backdrop-filter:blur(16px)}
.hero>div{padding:42px;border-radius:34px}.eyebrow{margin:0 0 18px;color:var(--green);letter-spacing:.14em;text-transform:uppercase;font-size:12px;font-weight:800}.hero h1{font-family:Georgia,"Songti SC",serif;font-size:clamp(46px,8vw,96px);line-height:.92;margin:0 0 18px;letter-spacing:-.06em}.lead{max-width:760px;margin:0;color:var(--muted);font-size:18px;line-height:1.8}
.identity{border-radius:34px;padding:30px;display:flex;flex-direction:column;justify-content:flex-end;gap:10px}.identity span{color:var(--muted);font-size:13px}.identity b{font-size:40px;font-family:Georgia,"Songti SC",serif}.identity small{color:var(--muted);line-height:1.5}.metrics{display:grid;grid-template-columns:repeat(7,1fr);gap:12px;margin:18px 0}.metrics article{border-radius:24px;padding:18px}.metrics b{display:block;font-size:34px;color:var(--green)}.metrics span{font-size:13px;color:var(--muted)}
.panel{border-radius:30px;padding:26px;margin:16px 0}.section-title{display:grid;grid-template-columns:auto 1fr;gap:0 12px;align-items:start;margin-bottom:18px}.section-title span{grid-row:1/3;border:1px solid var(--line);border-radius:999px;padding:6px 10px;color:var(--amber);font-weight:900}.section-title h2{margin:0;font-family:Georgia,"Songti SC",serif;font-size:28px}.section-title p{grid-column:2;margin:4px 0 0;color:var(--muted);line-height:1.6}
.draft pre{white-space:pre-wrap;margin:0;background:#17211b;color:#f9efd8;border-radius:24px;padding:26px;line-height:1.85;font-size:15px}.grid{display:grid;gap:16px}.two{grid-template-columns:1.2fr .8fr}.three{grid-template-columns:repeat(3,1fr)}.cards{display:grid;gap:12px}.theme,.item{border:1px solid var(--line);background:rgba(255,255,255,.54);border-radius:22px;padding:16px}.theme b,.item strong{display:block;font-size:17px}.theme span,.item small{color:var(--muted);font-size:12px}.theme ul{margin:10px 0 0;padding-left:18px;color:var(--muted);line-height:1.6}.item p{margin:8px 0 10px;line-height:1.65}.item.高{border-color:rgba(161,61,45,.45);box-shadow:inset 4px 0 0 var(--red)}.risk{background:rgba(255,246,240,.9)}.plan{background:rgba(240,249,244,.9)}
.people{display:flex;flex-wrap:wrap;gap:10px}.person{border:1px solid var(--line);border-radius:999px;padding:10px 14px;background:white}.person b{margin-right:8px}.person small{color:var(--muted)}.gaps{line-height:1.8;color:var(--muted)}.evidence{overflow:auto}table{width:100%;border-collapse:collapse;font-size:14px}th,td{border-bottom:1px solid var(--line);padding:12px;text-align:left;vertical-align:top}th{color:var(--green);font-size:12px;text-transform:uppercase;letter-spacing:.08em}.empty{color:var(--muted);line-height:1.7}
@media (max-width:900px){.hero,.two,.three{grid-template-columns:1fr}.metrics{grid-template-columns:repeat(2,1fr)}.hero>div{padding:30px}.panel{padding:20px}.page{padding-top:18px}}
@media (prefers-reduced-motion:no-preference){.panel,.metrics article,.hero>div,.identity{animation:rise .55s ease both}.metrics article:nth-child(n){animation-delay:calc(var(--i,0)*40ms)}@keyframes rise{from{opacity:0;transform:translateY(14px)}to{opacity:1;transform:none}}}
"""
