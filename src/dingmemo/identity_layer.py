import json
from dataclasses import dataclass, field
from html import escape
from pathlib import Path
from typing import Dict, List, Optional

from .signals import (
    ACTION_WORDS,
    RISK_WORDS,
    add_unique,
    compact,
    iter_calendar_events,
    iter_contact_candidates,
    iter_enriched_direct_messages,
    iter_enriched_group_messages,
    iter_mentions,
    message_content,
    message_sender,
    normalize_person_name,
)
from .report_io import to_dict



@dataclass
class IdentityNode:
    stable_key: str
    display_name: str
    user_ids: List[str] = field(default_factory=list)
    departments: List[str] = field(default_factory=list)
    sources: List[str] = field(default_factory=list)
    roles: List[str] = field(default_factory=list)
    evidence: List[str] = field(default_factory=list)


@dataclass
class IdentityReport:
    run_dir: str
    identities: List[IdentityNode]
    quality: Dict[str, int]
    recommendations: List[str]


def build_identity_report(run_dir: Path) -> IdentityReport:
    run_dir = Path(run_dir)
    by_key: Dict[str, IdentityNode] = {}
    alias_to_key: Dict[str, str] = {}

    def key_for(name: str, user_id: Optional[str] = None) -> str:
        if user_id:
            return f"user:{user_id}"
        if name in alias_to_key:
            return alias_to_key[name]
        return f"name:{name}"

    def node(name: str, source: str, user_id: Optional[str] = None, dept: Optional[str] = None, evidence: str = "") -> Optional[IdentityNode]:
        name = normalize_person_name(name)
        if not name:
            return None
        key = key_for(name, user_id)
        if user_id and name in alias_to_key and alias_to_key[name] != key:
            old_key = alias_to_key[name]
            old = by_key.pop(old_key, None)
            if old:
                current = by_key.setdefault(key, IdentityNode(stable_key=key, display_name=name))
                _merge_identity(current, old)
        alias_to_key[name] = key
        item = by_key.setdefault(key, IdentityNode(stable_key=key, display_name=name))
        item.display_name = item.display_name or name
        if user_id:
            add_unique(item.user_ids, user_id)
        if dept:
            add_unique(item.departments, dept)
        add_unique(item.sources, source)
        add_unique(item.evidence, evidence, 10)
        return item

    for name, contact in iter_contact_candidates(run_dir):
        user_id = contact.get("userId") or contact.get("userid") or contact.get("user_id")
        dept = contact.get("deptName") or contact.get("department") or contact.get("dept") or contact.get("title")
        item = node(name, "contact", user_id=user_id, dept=dept, evidence=f"通讯录：{compact(dept or name)}")
        if item:
            add_unique(item.roles, "组织成员")

    for event in iter_calendar_events(run_dir):
        title = event.get("summary") or "未命名会议"
        for attendee in event.get("attendees") or []:
            item = node(attendee.get("displayName"), "calendar", attendee.get("userId") or attendee.get("userid"), evidence=f"参会：{title}")
            if item:
                add_unique(item.roles, "会议参与者")

    def add_message_identity(source: str, context: str, msg: dict):
        sender = message_sender(msg)
        text = message_content(msg)
        item = node(sender, source, evidence=f"{context}：{compact(text)}")
        if not item:
            return
        _classify_roles(item, sender, text, source)

    for context, msg in iter_mentions(run_dir):
        add_message_identity("mention", context, msg)
    for context, msg in iter_enriched_group_messages(run_dir):
        add_message_identity("group", context, msg)
    for context, msg in iter_enriched_direct_messages(run_dir):
        add_message_identity("direct", context, msg)

    identities = sorted(by_key.values(), key=lambda x: (0 if x.user_ids else 1, x.display_name))
    resolved = sum(1 for item in identities if item.user_ids)
    unresolved = sum(1 for item in identities if not item.user_ids)
    quality = {"total": len(identities), "resolved_with_user_id": resolved, "unresolved_display_names": unresolved}
    return IdentityReport(str(run_dir), identities, quality, _recommendations(quality))


def write_identity_outputs(report: IdentityReport, out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "identity_layer.json"
    html_path = out_dir / "identity_layer.html"
    json_path.write_text(json.dumps(to_dict(report), ensure_ascii=False, indent=2), encoding="utf-8")
    html_path.write_text(render_identity_html(report), encoding="utf-8")
    return [json_path, html_path]


def render_identity_html(report: IdentityReport) -> str:
    cards = "".join(_card(item) for item in report.identities[:60]) or '<div class="empty">暂无身份</div>'
    recs = "".join(f"<li>{escape(x)}</li>" for x in report.recommendations)
    return f'''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>DingMemo 身份层</title><style>{_css()}</style></head><body><main class="wrap"><header><span class="pill">Identity Layer</span><h1>稳定身份层</h1><p>把通讯录、日程、群聊、@我、单聊里的展示名尽量合并为稳定人员实体。</p></header><div class="metrics"><div><b>{report.quality['total']}</b><span>身份</span></div><div><b>{report.quality['resolved_with_user_id']}</b><span>已解析 userId</span></div><div><b>{report.quality['unresolved_display_names']}</b><span>仅展示名</span></div></div><section class="grid">{cards}</section><section class="card"><h2>建议</h2><ul>{recs}</ul></section></main></body></html>'''


def _classify_roles(item: IdentityNode, name: str, text: str, source: str) -> None:
    if source == "direct":
        add_unique(item.roles, "直接协作对象")
    if source == "mention":
        add_unique(item.roles, "直接触达我")
    if any(word in text for word in ACTION_WORDS):
        add_unique(item.roles, "动作发起者")
    if any(word in text for word in RISK_WORDS):
        add_unique(item.roles, "风险信号源")
    if "robot" in (name or "").lower() or "机器人" in name or "告警" in text:
        add_unique(item.roles, "机器人/告警源")
    if not item.roles:
        add_unique(item.roles, "协作参与者")


def _merge_identity(target: IdentityNode, source: IdentityNode) -> None:
    for attr in ("user_ids", "departments", "sources", "roles", "evidence"):
        for value in getattr(source, attr):
            add_unique(getattr(target, attr), value)


def _recommendations(quality: Dict[str, int]) -> List[str]:
    items = []
    if quality["unresolved_display_names"]:
        items.append("仍有仅展示名身份，建议扩大通讯录查询或用 userId 回填，避免同名误合并。")
    if quality["resolved_with_user_id"]:
        items.append("已解析 userId 的身份可作为跨天记忆和权限继承的主键。")
    if not quality["total"]:
        items.append("没有可用人员信号，需要先完成 self run 或 enrich-day。")
    return items


def _card(item: IdentityNode) -> str:
    roles = "".join(f'<span class="tag">{escape(x)}</span>' for x in item.roles) or '<span class="tag">观察中</span>'
    sources = "、".join(item.sources)
    depts = "、".join(item.departments) or "未知部门"
    evidence = "".join(f"<li>{escape(x)}</li>" for x in item.evidence[:4])
    return f'<article class="card"><h2>{escape(item.display_name)}</h2><p>{escape(item.stable_key)} · {escape(depts)} · 来源 {escape(sources)}</p><div>{roles}</div><ul>{evidence}</ul></article>'


def _css() -> str:
    return ':root{--ink:#14211d;--muted:#63736a;--card:#fffaf0;--green:#285f50;--amber:#bd741b}*{box-sizing:border-box}body{margin:0;font-family:"Avenir Next","PingFang SC",sans-serif;color:var(--ink);background:linear-gradient(135deg,#fbf4e3,#ecdfc4)}.wrap{width:min(1200px,calc(100% - 34px));margin:auto}header{padding:56px 0 24px}h1{font-family:"Songti SC",serif;font-size:72px;line-height:.95;margin:12px 0}.pill,.tag{display:inline-flex;border-radius:999px;padding:7px 10px;font-size:12px;font-weight:900}.pill{background:#ffe4ad;color:#70420e}.tag{background:rgba(40,95,80,.1);color:var(--green);margin:3px}.metrics{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin:16px 0 28px}.metrics div,.card{background:rgba(255,250,240,.82);border:1px solid rgba(20,33,29,.1);border-radius:28px;padding:20px;box-shadow:0 20px 60px rgba(58,43,20,.12)}.metrics b{font-family:"Songti SC",serif;font-size:42px;display:block}.metrics span,p,ul{color:var(--muted);line-height:1.65}.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}.empty{padding:20px}@media(max-width:900px){.grid,.metrics{grid-template-columns:1fr}}'
