import json
import re
from datetime import datetime, timezone, timedelta
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from html import escape
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple
from .report_io import to_dict



@dataclass
class PersonProfile:
    name: str
    evidence_count: int = 0
    meetings: int = 0
    mentions: int = 0
    groups: List[str] = field(default_factory=list)
    tags: List[str] = field(default_factory=list)
    evidence: List[str] = field(default_factory=list)


@dataclass
class ProjectProgress:
    name: str
    evidence_count: int = 0
    sources: List[str] = field(default_factory=list)
    people: List[str] = field(default_factory=list)
    status: str = "观察中"
    risks: List[str] = field(default_factory=list)
    next_actions: List[str] = field(default_factory=list)
    evidence: List[str] = field(default_factory=list)


@dataclass
class DimensionInsight:
    key: str
    title: str
    score: int
    findings: List[str]


@dataclass
class MultiAngleReport:
    query: str
    run_dir: str
    people: List[PersonProfile]
    projects: List[ProjectProgress]
    dimensions: Dict[str, DimensionInsight]
    recommendations: List[str]
    data_quality: List[str]


PROJECT_HINTS = ("Agent", "AGENT", "BI", "WMS", "HMS", "项目", "客服", "算法", "海外仓", "skill", "MCP")
RISK_WORDS = ("告警", "风险", "阻塞", "延期", "失败", "异常", "问题", "缺口", "需要确认")
ACTION_WORDS = ("需要", "确认", "补齐", "推进", "处理", "回复", "跟进", "沉淀")


def build_multi_angle_report(run_dir: Path, query: Optional[str] = None) -> MultiAngleReport:
    run_dir = Path(run_dir)
    raw = run_dir / "raw"
    data = {path.name: _load(path) for path in raw.glob("*.json")} if raw.exists() else {}
    window = _plan_window(run_dir)

    people: Dict[str, PersonProfile] = {}
    projects: Dict[str, ProjectProgress] = {}
    data_quality: List[str] = []

    def person(name: str) -> Optional[PersonProfile]:
        name = (name or "").strip()
        if not name:
            return None
        if _looks_like_identifier(name):
            return None
        people.setdefault(name, PersonProfile(name=name))
        return people[name]

    def project(name: str) -> ProjectProgress:
        clean = _project_name(name, query)
        projects.setdefault(clean, ProjectProgress(name=clean))
        return projects[clean]

    # Calendar: strongest signal for agenda, attendees, project activity.
    for event in _get(data, "calendar_events.json", "result", "events", default=[]):
        title = event.get("summary") or "未命名日程"
        p = project(title)
        p.evidence_count += 1
        _add_unique(p.sources, "calendar")
        _add_unique(p.evidence, f"日程：{title}")
        for attendee in event.get("attendees") or []:
            profile = person(attendee.get("displayName"))
            if not profile:
                continue
            profile.meetings += 1
            profile.evidence_count += 1
            _add_unique(profile.tags, "会议参与")
            _add_unique(profile.evidence, f"参与日程：{title}")
            _add_unique(p.people, profile.name)

    # Mentions: action pressure and explicit collaboration signal.
    for conv in _get(data, "mentions.json", "result", "conversationMessagesList", default=[]):
        group = conv.get("title") or "未知会话"
        p = project(group)
        _add_unique(p.sources, "chat")
        for msg in conv.get("messages") or []:
            content = msg.get("content") or ""
            sender = msg.get("sender") or ""
            profile = person(sender)
            if profile:
                profile.mentions += 1
                profile.evidence_count += 1
                _add_unique(profile.groups, group)
                _add_unique(profile.tags, "发起协作")
                _add_unique(profile.evidence, f"在 {group} @我：{_compact(content)}")
                _add_unique(p.people, profile.name)
            p.evidence_count += 1
            _add_unique(p.evidence, f"群聊 {group}：{_compact(content)}")
            if any(word in content for word in ACTION_WORDS):
                _add_unique(p.next_actions, _compact(content))
            if any(word in content for word in RISK_WORDS):
                _add_unique(p.risks, _compact(content))

    # Top conversations: attention and unread pressure.
    for conv in _get(data, "top_conversations.json", "result", "conversations", default=[]):
        title = conv.get("title") or "未知会话"
        p = project(title)
        p.evidence_count += 1
        _add_unique(p.sources, "conversation")
        _add_unique(p.evidence, f"置顶会话：{title}，未读 {conv.get('unreadPoint') or 0}")
        if int(conv.get("unreadPoint") or 0) > 0:
            _add_unique(p.risks, f"置顶会话未读 {conv.get('unreadPoint')} 条")

    # Todos: task dimension.
    for todo in _get(data, "todo_open.json", "result", "todoCards", default=[]):
        subject = todo.get("subject") or "未命名待办"
        p = project(subject)
        p.evidence_count += 1
        _add_unique(p.sources, "todo")
        _add_unique(p.next_actions, f"待办：{subject}")
        _add_unique(p.evidence, f"待办：{subject}")
        if subject in ("[图片]", "[文件]"):
            data_quality.append("存在图片/文件型待办，AI 无法直接理解任务语义，建议补文字描述。")

    # Minutes: meeting memory. Some dws deployments return recent minutes even when a time window is passed,
    # so keep only in-window minutes when plan.json provides a collection window.
    out_of_window_minutes = 0
    for minute in _get(data, "minutes_mine.json", "result", "minutesDetails", default=[]):
        if window and not _in_window_ms(minute.get("startTime"), window):
            out_of_window_minutes += 1
            continue
        title = minute.get("title") or "未命名听记"
        p = project(title)
        p.evidence_count += 1
        _add_unique(p.sources, "minutes")
        _add_unique(p.evidence, f"听记：{title}")
    if out_of_window_minutes:
        data_quality.append(f"听记接口返回了时间窗外数据 {out_of_window_minutes} 条，已从项目进展中隔离。")

    # Reports and OA: empty states can be meaningful.
    if not _get(data, "report_sent.json", "result", "report_list", default=[]):
        data_quality.append("当天已发日志为空，日报/周报需要从会议、消息和待办自动生成草稿。")
    if not _get(data, "report_received.json", "result", "report_list", default=[]):
        data_quality.append("当天收到日志为空，团队同步不能仅依赖日志来源。")
    if not _get(data, "oa_pending.json", "result", "processInstanceList", default=[]):
        data_quality.append("当前待审批为空，流程阻塞暂未从 OA 待办暴露。")

    if query and query not in projects:
        # Keep the user-chosen query as a top-level project if related evidence exists.
        q_project = project(query)
        for p in list(projects.values()):
            if p.name != q_project.name and query.lower() in " ".join([p.name, *p.evidence]).lower():
                q_project.evidence_count += p.evidence_count
                for source in p.sources:
                    _add_unique(q_project.sources, source)
                for name in p.people:
                    _add_unique(q_project.people, name)
                q_project.evidence.extend([x for x in p.evidence if x not in q_project.evidence][:5])

    for p in projects.values():
        if p.risks:
            p.status = "需关注"
        elif p.next_actions:
            p.status = "待推进"
        elif p.evidence_count >= 2:
            p.status = "活跃"
        else:
            p.status = "观察中"

    dimensions = _build_dimensions(data, people, projects, data_quality)
    recommendations = _build_recommendations(people, projects, dimensions, data_quality)

    return MultiAngleReport(
        query=query or "多角度工作分析",
        run_dir=str(run_dir),
        people=sorted(people.values(), key=lambda x: (-x.evidence_count, x.name))[:30],
        projects=sorted(projects.values(), key=lambda x: (-x.evidence_count, x.name))[:30],
        dimensions=dimensions,
        recommendations=recommendations,
        data_quality=_dedupe(data_quality),
    )


def render_multi_angle_html(report: MultiAngleReport) -> str:
    people_cards = "".join(_person_card(p) for p in report.people[:12]) or '<div class="empty">暂无人员画像信号</div>'
    project_cards = "".join(_project_card(p) for p in report.projects[:12]) or '<div class="empty">暂无项目进展信号</div>'
    dim_cards = "".join(_dimension_card(d) for d in report.dimensions.values())
    recs = "".join(f"<li>{escape(item)}</li>" for item in report.recommendations) or "<li>暂无建议</li>"
    quality = "".join(f"<li>{escape(item)}</li>" for item in report.data_quality) or "<li>未发现明显数据质量问题</li>"
    return f'''<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>DingMemo 多角度工作画像</title>
<style>
:root{{--ink:#17211d;--muted:#647269;--paper:#f7efdd;--card:#fffaf0;--green:#2f5d50;--orange:#c47721;--red:#9d3a21;--line:#dbc8a7;--shadow:0 20px 70px rgba(55,42,21,.14)}}
*{{box-sizing:border-box}} body{{margin:0;font-family:"Avenir Next","PingFang SC",sans-serif;color:var(--ink);background:radial-gradient(circle at 8% 3%,rgba(196,119,33,.22),transparent 28rem),radial-gradient(circle at 90% 15%,rgba(47,93,80,.20),transparent 30rem),linear-gradient(135deg,#fbf5e7,#eee0c5)}} .wrap{{width:min(1180px,calc(100% - 34px));margin:auto}} header{{padding:60px 0 28px;display:grid;grid-template-columns:1.1fr .9fr;gap:24px;align-items:end}} .pill{{display:inline-flex;border:1px solid rgba(196,119,33,.35);background:rgba(255,224,163,.45);border-radius:999px;padding:8px 12px;color:#70420e;font-weight:900;font-size:13px}} h1,h2,h3{{margin:0}} h1{{font-family:"Songti SC",serif;font-size:clamp(44px,7vw,86px);line-height:.94;letter-spacing:-.06em;margin-top:16px}} .lead{{color:var(--muted);font-size:19px;line-height:1.75}} .hero-card,.card{{background:rgba(255,250,240,.78);border:1px solid rgba(23,33,29,.10);border-radius:30px;box-shadow:var(--shadow);padding:22px}} .metrics{{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:20px 0 34px}} .metric{{background:var(--card);border-radius:24px;border:1px solid rgba(23,33,29,.10);padding:18px}} .metric b{{font-family:"Songti SC",serif;font-size:42px;display:block;line-height:.9}} .metric span{{color:var(--muted);font-size:13px}} section{{padding:34px 0}} .head{{display:flex;justify-content:space-between;gap:18px;align-items:end;margin-bottom:16px}} .k{{color:var(--orange);font-weight:900;letter-spacing:.14em;font-size:12px;text-transform:uppercase}} h2{{font-family:"Songti SC",serif;font-size:clamp(32px,4vw,56px);line-height:1;letter-spacing:-.05em;margin-top:8px}} .desc{{max-width:620px;color:var(--muted);line-height:1.7}} .grid{{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}} .two{{display:grid;grid-template-columns:1fr 1fr;gap:14px}} .card h3{{font-size:22px;margin-bottom:10px}} .meta{{display:flex;gap:8px;flex-wrap:wrap;margin:12px 0}} .tag{{display:inline-flex;padding:6px 9px;border-radius:999px;background:rgba(47,93,80,.10);color:var(--green);font-size:12px;font-weight:900}} ul{{padding-left:20px;color:var(--muted);line-height:1.65}} .status{{display:inline-flex;padding:7px 10px;border-radius:999px;background:#ffe0d1;color:var(--red);font-weight:900;font-size:12px}} .status.ok{{background:#e1efdf;color:var(--green)}} .empty{{padding:18px;border-radius:20px;background:rgba(47,93,80,.08);color:var(--muted)}} footer{{padding:42px 0 68px;color:var(--muted);text-align:center;font-size:13px}} @media(max-width:900px){{header,.two{{grid-template-columns:1fr}}.grid,.metrics{{grid-template-columns:1fr 1fr}}}} @media(max-width:560px){{.grid,.metrics{{grid-template-columns:1fr}}.head{{display:block}}}}
</style></head><body><main class="wrap">
<header><div><span class="pill">Multi-angle Insight · 只读分析</span><h1>多角度工作画像</h1><p class="lead">围绕“人、项目、任务、沟通、风险、数据质量”六个视角，把一次钉钉采集结果转成可追溯的工作判断。</p></div><div class="hero-card"><h3>分析对象</h3><p>{escape(report.query)}</p><p style="color:var(--muted)">Run: {escape(report.run_dir)}</p></div></header>
<div class="metrics"><div class="metric"><b>{len(report.people)}</b><span>人员画像</span></div><div class="metric"><b>{len(report.projects)}</b><span>项目/主题</span></div><div class="metric"><b>{len(report.recommendations)}</b><span>建议动作</span></div><div class="metric"><b>{len(report.data_quality)}</b><span>数据质量提示</span></div></div>
<section><div class="head"><div><div class="k">People</div><h2>人的画像</h2></div><p class="desc">从会议参会、@我消息、会话和任务证据中形成协作画像。它不是绩效结论，而是“可追溯的工作参与线索”。</p></div><div class="grid">{people_cards}</div></section>
<section><div class="head"><div><div class="k">Projects</div><h2>项目进展</h2></div><p class="desc">项目不是单纯关键词，而是会议、群聊、待办、听记、置顶会话共同形成的主题簇。</p></div><div class="grid">{project_cards}</div></section>
<section><div class="head"><div><div class="k">Dimensions</div><h2>多维度信息</h2></div><p class="desc">每个维度都有分数和证据说明，用来判断今天应该关注哪里。</p></div><div class="grid">{dim_cards}</div></section>
<section class="two"><div class="card"><h3>建议动作</h3><ul>{recs}</ul></div><div class="card"><h3>数据质量</h3><ul>{quality}</ul></div></section>
<section><div class="head"><div><div class="k">Task & Risk</div><h2>任务与风险</h2></div><p class="desc">系统会把“未读告警、@我问题、图片待办、缺失日志、接口返回窗口不一致”等作为风险或补采建议，而不是直接当作最终事实。</p></div></section>
</main><footer class="wrap">DingMemo · 本页由本地 raw artifacts 生成，保持 dws 只读安全边界。</footer></body></html>'''


def write_multi_angle_outputs(report: MultiAngleReport, out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "multi_angle.json"
    html_path = out_dir / "multi_angle.html"
    json_path.write_text(json.dumps(to_dict(report), ensure_ascii=False, indent=2), encoding="utf-8")
    html_path.write_text(render_multi_angle_html(report), encoding="utf-8")
    return [json_path, html_path]


def _person_card(p: PersonProfile) -> str:
    tags = "".join(f'<span class="tag">{escape(t)}</span>' for t in p.tags) or '<span class="tag">观察中</span>'
    evidence = "".join(f"<li>{escape(x)}</li>" for x in p.evidence[:4]) or "<li>暂无证据</li>"
    groups = "、".join(p.groups[:3]) or "暂无群聊线索"
    return f'<article class="card"><h3>{escape(p.name)}</h3><div class="meta">{tags}</div><p>证据 {p.evidence_count} · 会议 {p.meetings} · @我相关 {p.mentions}</p><p style="color:var(--muted)">群组：{escape(groups)}</p><ul>{evidence}</ul></article>'


def _project_card(p: ProjectProgress) -> str:
    status_class = "" if p.status in ("需关注", "待推进") else " ok"
    sources = "".join(f'<span class="tag">{escape(s)}</span>' for s in p.sources) or '<span class="tag">unknown</span>'
    evidence = "".join(f"<li>{escape(x)}</li>" for x in p.evidence[:4]) or "<li>暂无证据</li>"
    people = "、".join(p.people[:5]) or "未识别"
    return f'<article class="card"><h3>{escape(p.name)}</h3><span class="status{status_class}">{escape(p.status)}</span><div class="meta">{sources}</div><p>证据 {p.evidence_count} · 相关人：{escape(people)}</p><ul>{evidence}</ul></article>'


def _dimension_card(d: DimensionInsight) -> str:
    findings = "".join(f"<li>{escape(x)}</li>" for x in d.findings) or "<li>暂无发现</li>"
    return f'<article class="card"><h3>{escape(d.title)}</h3><p><b>{d.score}</b> 分</p><ul>{findings}</ul></article>'


def _build_dimensions(data, people, projects, data_quality) -> Dict[str, DimensionInsight]:
    meetings = _get(data, "calendar_events.json", "result", "events", default=[])
    mentions = []
    for conv in _get(data, "mentions.json", "result", "conversationMessagesList", default=[]):
        mentions.extend(conv.get("messages") or [])
    convs = _get(data, "top_conversations.json", "result", "conversations", default=[])
    todos = _get(data, "todo_open.json", "result", "todoCards", default=[])
    unread = sum(int(c.get("unreadPoint") or 0) for c in convs)
    risky = sum(1 for p in projects.values() if p.risks)
    return {
        "meeting": DimensionInsight("meeting", "会议密度", min(100, len(meetings) * 25), [f"识别到 {len(meetings)} 个日程", "可用于生成会议前上下文和会后复盘"]),
        "communication": DimensionInsight("communication", "沟通压力", min(100, len(mentions) * 35 + unread), [f"@我消息 {len(mentions)} 条", f"置顶会话未读 {unread} 条"]),
        "task": DimensionInsight("task", "任务闭环", min(100, len(todos) * 40), [f"开放待办 {len(todos)} 条", "可结合 @我消息生成下一步动作"]),
        "project": DimensionInsight("project", "项目活跃度", min(100, len(projects) * 8), [f"识别到 {len(projects)} 个项目/主题", "可进一步做项目实体合并"]),
        "risk": DimensionInsight("risk", "风险暴露", min(100, risky * 25 + len(data_quality) * 10), [f"需关注主题 {risky} 个", f"数据质量提示 {len(data_quality)} 条"]),
    }


def _build_recommendations(people, projects, dimensions, data_quality) -> List[str]:
    items = []
    if dimensions["communication"].score > 0:
        items.append("先处理 @我消息和高未读置顶会话，尤其是告警/项目群。")
    if dimensions["meeting"].score > 0:
        items.append("将当天会议自动沉淀为项目时间线，并补充会后待办。")
    if dimensions["task"].score > 0:
        items.append("把图片/文件型待办转写成文本任务，便于 AI 跟踪闭环。")
    active = [p for p in projects.values() if p.status in ("需关注", "待推进")]
    if active:
        items.append("对“需关注/待推进”的项目生成负责人、风险和下一步动作表。")
    if data_quality:
        items.append("先修复数据质量问题：时间窗过滤、缺失文档补采、空日志来源说明。")
    return _dedupe(items)


def _project_name(text: str, query: Optional[str]) -> str:
    text = (text or "").strip()
    if query and query.lower() in text.lower():
        return query
    for hint in PROJECT_HINTS:
        if hint in text:
            # Keep a compact project-like phrase.
            if "BI" in text.upper() and "AGENT" in text.upper():
                return "BI Agent"
            if "agents" in text.lower() or "skill" in text.lower() or "MCP" in text:
                return "Agent / Skill"
            if "告警" in text or "WMS" in text:
                return "WMS 告警"
            if "海外仓" in text:
                return "海外仓项目"
            return text[:24]
    return text[:24] or "未命名主题"


def _load(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _get(data, file_name, *keys, default=None):
    current = data.get(file_name, {})
    for key in keys:
        if not isinstance(current, dict):
            return default
        current = current.get(key, default)
    return current if current is not None else default


def _add_unique(items: List[str], value: str) -> None:
    value = (value or "").strip()
    if value and value not in items:
        items.append(value)


def _dedupe(items: List[str]) -> List[str]:
    out = []
    for item in items:
        if item and item not in out:
            out.append(item)
    return out


def _compact(text: str, limit: int = 120) -> str:
    text = " ".join(str(text or "").split())
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _looks_like_identifier(value: str) -> bool:
    return bool(re.fullmatch(r"[A-Za-z0-9_+\-/=]{12,}", value or ""))


def _plan_window(run_dir: Path) -> Optional[Tuple[datetime, datetime]]:
    plan_path = run_dir / "plan.json"
    if not plan_path.exists():
        return None
    plan = _load(plan_path)
    for command in plan.get("commands", []):
        flags = command.get("flags") or {}
        start = flags.get("start")
        end = flags.get("end")
        if start and end:
            try:
                return datetime.fromisoformat(start), datetime.fromisoformat(end)
            except Exception:
                return None
    return None


def _in_window_ms(ms, window: Tuple[datetime, datetime]) -> bool:
    if not ms:
        return False
    try:
        value = datetime.fromtimestamp(int(ms) / 1000, tz=timezone(timedelta(hours=8)))
        start, end = window
        return start <= value <= end
    except Exception:
        return False
