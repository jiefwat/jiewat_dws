import json
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from html import escape
from pathlib import Path
from typing import Dict, List

RISK_WORDS = ("风险", "告警", "阻塞", "失败", "异常", "问题", "延期", "需要确认")
ACTION_WORDS = ("需要", "确认", "补齐", "推进", "处理", "回复", "跟进", "沉淀", "安排")
PROJECT_WORDS = ("Agent", "AGENT", "BI", "WMS", "HMS", "项目", "算法", "海外仓", "skill", "MCP", "客服")
from .report_io import to_dict



@dataclass
class Collaborator:
    name: str
    messages: int = 0
    meetings: int = 0
    mentions: int = 0
    roles: List[str] = field(default_factory=list)
    evidence: List[str] = field(default_factory=list)


@dataclass
class Topic:
    name: str
    score: int
    evidence: List[str] = field(default_factory=list)


@dataclass
class DayPortrait:
    run_dir: str
    message_count: int
    group_count: int
    direct_count: int
    collaborators: List[Collaborator]
    topics: List[Topic]
    risks: List[str]
    actions: List[str]
    group_summaries: List[str]
    direct_summaries: List[str]
    attention_summary: List[str]


def build_day_portrait(run_dir: Path) -> DayPortrait:
    run_dir = Path(run_dir)
    raw = run_dir / "raw"
    messages = []
    group_summaries = []
    direct_summaries = []
    people: Dict[str, Collaborator] = {}
    topics = defaultdict(lambda: Topic(name="", score=0))
    risks = []
    actions = []

    def person(name: str) -> Collaborator:
        name = (name or "未知").strip() or "未知"
        people.setdefault(name, Collaborator(name=name))
        return people[name]

    # Calendar gives meeting collaborators.
    for event in _get(_load(raw / "calendar_events.json"), "result", "events", default=[]):
        title = event.get("summary") or "未命名会议"
        topic_name = _topic_name(title)
        topics[topic_name].name = topic_name
        topics[topic_name].score += 2
        _add_unique(topics[topic_name].evidence, f"会议：{title}")
        for attendee in event.get("attendees") or []:
            profile = person(attendee.get("displayName"))
            profile.meetings += 1
            _add_unique(profile.roles, "会议参与者")
            _add_unique(profile.evidence, f"参会：{title}")

    # Mentions are high-priority direct pressure.
    for conv in _get(_load(raw / "mentions.json"), "result", "conversationMessagesList", default=[]):
        title = conv.get("title") or "未知群"
        for msg in conv.get("messages") or []:
            _record_message(messages, msg, title, "mention")

    enriched_dir = raw / "enriched"
    for path in sorted(enriched_dir.glob("group__*.json")) if enriched_dir.exists() else []:
        payload = _load(path)
        group_name = _clean_artifact_name(path.stem.replace("group__", ""))
        group_messages = _extract_messages(payload)
        for msg in group_messages:
            _record_message(messages, msg, group_name, "group")
        if group_messages:
            group_summaries.append(_summarize_message_bucket(group_name, group_messages))

    for path in sorted(enriched_dir.glob("direct__*.json")) if enriched_dir.exists() else []:
        payload = _load(path)
        peer = _clean_artifact_name(path.stem.replace("direct__", ""))
        direct_messages = _extract_messages(payload)
        for msg in direct_messages:
            _record_message(messages, msg, peer, "direct")
        if direct_messages:
            direct_summaries.append(_summarize_message_bucket(peer, direct_messages, direct=True))

    for msg in messages:
        sender = msg.get("sender") or msg.get("senderName") or "未知"
        content = msg.get("content") or msg.get("text") or ""
        context = msg.get("context") or ""
        profile = person(sender)
        profile.messages += 1
        _classify_collaborator_role(profile, content, msg.get("kind"))
        if msg.get("kind") == "mention":
            profile.mentions += 1
        _add_unique(profile.evidence, f"{context}: {_compact(content, 70)}")
        topic_name = _topic_name(" ".join([context, content]))
        topics[topic_name].name = topic_name
        topics[topic_name].score += 1
        _add_unique(topics[topic_name].evidence, f"{context}: {_compact(content, 90)}")
        if any(word in content for word in RISK_WORDS):
            _add_unique(risks, f"{context}: {_compact(content)}")
        if any(word in content for word in ACTION_WORDS):
            _add_unique(actions, f"{context}: {_compact(content)}")

    top_conversations = _get(_load(raw / "top_conversations.json"), "result", "conversations", default=[])
    unread = sum(int(c.get("unreadPoint") or 0) for c in top_conversations)
    muted_unread = sum(int(c.get("unreadPoint") or 0) for c in top_conversations if c.get("notificationOff"))
    attention = [
        f"置顶会话 {len(top_conversations)} 个，总未读 {unread} 条。",
        f"免打扰会话未读 {muted_unread} 条，需要单独判断是否为告警类信息。",
        f"群聊消息样本 {sum(1 for m in messages if m.get('kind') == 'group')} 条，单聊样本 {sum(1 for m in messages if m.get('kind') == 'direct')} 条，@我样本 {sum(1 for m in messages if m.get('kind') == 'mention')} 条。",
    ]

    collaborators = sorted(people.values(), key=lambda x: (-(x.messages + x.meetings + x.mentions), x.name))[:30]
    topic_list = sorted([t for t in topics.values() if t.name], key=lambda x: (-x.score, x.name))[:30]
    return DayPortrait(
        run_dir=str(run_dir),
        message_count=len(messages),
        group_count=len(group_summaries),
        direct_count=len(direct_summaries),
        collaborators=collaborators,
        topics=topic_list,
        risks=risks[:30],
        actions=actions[:30],
        group_summaries=group_summaries,
        direct_summaries=direct_summaries,
        attention_summary=attention,
    )


def render_day_portrait_html(portrait: DayPortrait) -> str:
    people = "".join(_person_card(p) for p in portrait.collaborators[:12]) or '<div class="empty">暂无协作对象</div>'
    topics = "".join(_topic_card(t) for t in portrait.topics[:12]) or '<div class="empty">暂无主题</div>'
    groups = "".join(f"<li>{escape(x)}</li>" for x in portrait.group_summaries) or "<li>暂无群聊总结</li>"
    directs = "".join(f"<li>{escape(x)}</li>" for x in portrait.direct_summaries) or "<li>暂无单聊总结或未解析到单聊</li>"
    risks = "".join(f"<li>{escape(x)}</li>" for x in portrait.risks) or "<li>暂无明显风险词命中</li>"
    actions = "".join(f"<li>{escape(x)}</li>" for x in portrait.actions) or "<li>暂无明显动作项</li>"
    attention = "".join(f"<li>{escape(x)}</li>" for x in portrait.attention_summary)
    return f'''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>DingMemo 人的一天画像</title><style>
:root{{--ink:#17211d;--muted:#66736c;--paper:#f7efdd;--card:#fffaf0;--green:#2f5d50;--orange:#c47721;--red:#9d3a21;--line:#dbc8a7;--shadow:0 20px 70px rgba(55,42,21,.14)}}*{{box-sizing:border-box}}body{{margin:0;font-family:"Avenir Next","PingFang SC",sans-serif;color:var(--ink);background:radial-gradient(circle at 8% 3%,rgba(196,119,33,.22),transparent 28rem),radial-gradient(circle at 90% 15%,rgba(47,93,80,.20),transparent 30rem),linear-gradient(135deg,#fbf5e7,#eee0c5)}}.wrap{{width:min(1180px,calc(100% - 34px));margin:auto}}header{{padding:58px 0 24px;display:grid;grid-template-columns:1.1fr .9fr;gap:24px;align-items:end}}.pill{{display:inline-flex;border:1px solid rgba(196,119,33,.35);background:rgba(255,224,163,.45);border-radius:999px;padding:8px 12px;color:#70420e;font-weight:900;font-size:13px}}h1,h2,h3{{margin:0}}h1{{font-family:"Songti SC",serif;font-size:clamp(44px,7vw,86px);line-height:.94;letter-spacing:-.06em;margin-top:16px}}.lead{{color:var(--muted);font-size:19px;line-height:1.75}}.hero,.card{{background:rgba(255,250,240,.78);border:1px solid rgba(23,33,29,.10);border-radius:30px;box-shadow:var(--shadow);padding:22px}}.metrics{{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:20px 0 34px}}.metric{{background:var(--card);border-radius:24px;border:1px solid rgba(23,33,29,.10);padding:18px}}.metric b{{font-family:"Songti SC",serif;font-size:42px;display:block;line-height:.9}}.metric span{{color:var(--muted);font-size:13px}}section{{padding:32px 0}}.head{{display:flex;justify-content:space-between;gap:18px;align-items:end;margin-bottom:16px}}.k{{color:var(--orange);font-weight:900;letter-spacing:.14em;font-size:12px;text-transform:uppercase}}h2{{font-family:"Songti SC",serif;font-size:clamp(32px,4vw,56px);line-height:1;letter-spacing:-.05em;margin-top:8px}}.desc{{max-width:620px;color:var(--muted);line-height:1.7}}.grid{{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}}.two{{display:grid;grid-template-columns:1fr 1fr;gap:14px}}.card h3{{font-size:22px;margin-bottom:10px}}.tag{{display:inline-flex;padding:6px 9px;border-radius:999px;background:rgba(47,93,80,.10);color:var(--green);font-size:12px;font-weight:900;margin:3px}}ul{{padding-left:20px;color:var(--muted);line-height:1.65}}.empty{{padding:18px;border-radius:20px;background:rgba(47,93,80,.08);color:var(--muted)}}footer{{padding:42px 0 68px;color:var(--muted);text-align:center;font-size:13px}}@media(max-width:900px){{header,.two{{grid-template-columns:1fr}}.grid,.metrics{{grid-template-columns:1fr 1fr}}}}@media(max-width:560px){{.grid,.metrics{{grid-template-columns:1fr}}.head{{display:block}}}}
</style></head><body><main class="wrap"><header><div><span class="pill">Day Portrait · 群聊 + 单聊 + 日程 + 待办</span><h1>人的一天</h1><p class="lead">从一天内的会议、群聊、单聊、@我、待办、置顶会话中形成多角度画像：注意力、协作对象、主题、风险和动作项。</p></div><div class="hero"><h3>Run</h3><p>{escape(portrait.run_dir)}</p><p style="color:var(--muted)">只读生成，不写回钉钉。</p></div></header><div class="metrics"><div class="metric"><b>{portrait.message_count}</b><span>消息样本</span></div><div class="metric"><b>{len(portrait.collaborators)}</b><span>协作对象</span></div><div class="metric"><b>{len(portrait.topics)}</b><span>主题/项目</span></div><div class="metric"><b>{len(portrait.actions)}</b><span>动作项</span></div></div><section><div class="head"><div><div class="k">People</div><h2>协作对象</h2></div><p class="desc">结合会议参与、群聊发言、单聊和 @我 形成“人的画像”。</p></div><div class="grid">{people}</div></section><section><div class="head"><div><div class="k">Topics</div><h2>一天主题</h2></div><p class="desc">从群名、会议标题、消息正文和待办里抽取主题，并按证据密度排序。</p></div><div class="grid">{topics}</div></section><section class="two"><div class="card"><h3>群聊总结</h3><ul>{groups}</ul></div><div class="card"><h3>单聊总结</h3><ul>{directs}</ul></div></section><section class="two"><div class="card"><h3>风险</h3><ul>{risks}</ul></div><div class="card"><h3>下一步动作</h3><ul>{actions}</ul></div></section><section><div class="card"><h3>注意力分布</h3><ul>{attention}</ul></div></section></main><footer class="wrap">DingMemo Day Portrait · 本地 HTML，仅基于当前账号有权限读取的数据。</footer></body></html>'''


def write_day_portrait_outputs(portrait: DayPortrait, out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "day_portrait.json"
    html_path = out_dir / "day_portrait.html"
    json_path.write_text(json.dumps(to_dict(portrait), ensure_ascii=False, indent=2), encoding="utf-8")
    html_path.write_text(render_day_portrait_html(portrait), encoding="utf-8")
    return [json_path, html_path]


def _record_message(messages: List[dict], msg: dict, context: str, kind: str) -> None:
    copied = dict(msg)
    copied["context"] = context
    copied["kind"] = kind
    messages.append(copied)


def _extract_messages(payload) -> List[dict]:
    if isinstance(payload, list):
        return [x for x in payload if isinstance(x, dict)]
    if not isinstance(payload, dict):
        return []
    for key in ("messages", "messageList", "list", "items"):
        value = payload.get(key)
        if isinstance(value, list):
            return [x for x in value if isinstance(x, dict)]
    for value in payload.values():
        found = _extract_messages(value)
        if found:
            return found
    return []


def _summarize_message_bucket(name: str, messages: List[dict], direct: bool = False) -> str:
    senders = Counter((m.get("sender") or m.get("senderName") or "未知") for m in messages)
    risks = [m for m in messages if any(word in (m.get("content") or "") for word in RISK_WORDS)]
    actions = [m for m in messages if any(word in (m.get("content") or "") for word in ACTION_WORDS)]
    kind = "单聊" if direct else "群聊"
    top_sender = senders.most_common(1)[0][0] if senders else "未知"
    return f"{kind} {name}：{len(messages)} 条消息，主要互动对象 {top_sender}；动作项 {len(actions)}，风险信号 {len(risks)}。"


def _person_card(p: Collaborator) -> str:
    evidence = "".join(f"<li>{escape(x)}</li>" for x in p.evidence[:4]) or "<li>暂无证据</li>"
    roles = ''.join(f'<span class="tag">{escape(r)}</span>' for r in p.roles) or '<span class="tag">观察中</span>'
    return f'<article class="card"><h3>{escape(p.name)}</h3><span class="tag">消息 {p.messages}</span><span class="tag">会议 {p.meetings}</span><span class="tag">@我 {p.mentions}</span>{roles}<ul>{evidence}</ul></article>'


def _topic_card(t: Topic) -> str:
    evidence = "".join(f"<li>{escape(x)}</li>" for x in t.evidence[:4]) or "<li>暂无证据</li>"
    return f'<article class="card"><h3>{escape(t.name)}</h3><span class="tag">分数 {t.score}</span><ul>{evidence}</ul></article>'


def _topic_name(text: str) -> str:
    text = text or ""
    if "BI" in text.upper() and "AGENT" in text.upper():
        return "BI Agent"
    if "agents" in text.lower() or "skill" in text.lower() or "MCP" in text:
        return "Agent / Skill"
    if "WMS" in text or "告警" in text:
        return "WMS 告警"
    if "HMS" in text:
        return "HMS"
    if "海外仓" in text:
        return "海外仓项目"
    for word in PROJECT_WORDS:
        if word in text:
            return text[:24]
    return text[:24] or "日常协作"


def _clean_artifact_name(value: str) -> str:
    return value.replace("_", " ")


def _load(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _get(payload, *keys, default=None):
    current = payload
    for key in keys:
        if not isinstance(current, dict):
            return default
        current = current.get(key, default)
    return current if current is not None else default


def _add_unique(items: List[str], value: str) -> None:
    value = (value or "").strip()
    if value and value not in items:
        items.append(value)


def _compact(text: str, limit: int = 120) -> str:
    text = " ".join(str(text or "").split())
    return text if len(text) <= limit else text[:limit-1] + "…"


def _classify_collaborator_role(profile: Collaborator, content: str, kind: str) -> None:
    content = content or ""
    name = profile.name or ""
    if kind == "mention" or "@" in content or any(word in content for word in ACTION_WORDS):
        _add_unique(profile.roles, "动作发起者")
    if any(word in content for word in RISK_WORDS):
        _add_unique(profile.roles, "风险信号源")
    if "robot" in name.lower() or "机器人" in name or "告警" in content:
        _add_unique(profile.roles, "机器人/告警源")
    if any(word in content for word in ("我来", "处理", "修复", "补齐", "推进")):
        _add_unique(profile.roles, "问题处理者")
    if kind == "direct":
        _add_unique(profile.roles, "直接协作对象")
    if kind == "group" and not profile.roles:
        _add_unique(profile.roles, "群聊参与者")
