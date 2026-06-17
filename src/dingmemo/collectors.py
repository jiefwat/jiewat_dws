from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

from .dws_client import DwsClient
from .models import CollectionPlan, CommandSpec


def _iso_window(days: int):
    now = datetime.now(timezone(timedelta(hours=8)))
    start = now - timedelta(days=days)
    return start.isoformat(timespec="seconds"), now.isoformat(timespec="seconds")


def _plain_time(days: int):
    now = datetime.now()
    start = now - timedelta(days=days)
    return start.strftime("%Y-%m-%d %H:%M:%S")


def build_collection_plan(mode: str, query: Optional[str], days: int, limit: int) -> CollectionPlan:
    start, end = _iso_window(days)
    mode = mode.lower()
    commands = []
    if mode == "project":
        q = query or ""
        commands.extend([
            CommandSpec("current_user", ["contact", "user", "get-self"]),
            CommandSpec("group_search", ["chat", "search"], {"keyword": q, "limit": limit, "cursor": "0"}),
            CommandSpec("chat_keyword", ["chat", "message", "search"], {"keyword": q, "start": start, "end": end, "limit": limit, "cursor": "0"}),
            CommandSpec("doc_search", ["doc", "search"], {"query": q, "page-size": limit}),
            CommandSpec("calendar_events", ["calendar", "event", "list"], {"start": start, "end": end}),
            CommandSpec("minutes_mine", ["minutes", "list", "mine"], {"start": start, "end": end, "max": limit}),
            CommandSpec("report_sent", ["report", "sent"], {"start": start, "end": end, "size": min(limit, 20)}),
            CommandSpec("todo_open", ["todo", "task", "list"], {"page": "1", "size": limit, "status": "false"}),
        ])
    elif mode == "person":
        q = query or ""
        plain_start = _plain_time(days)
        commands.extend([
            CommandSpec("person_search", ["aisearch", "person"], {"keyword": q, "dimension": "all"}),
            CommandSpec("contact_search", ["contact", "user", "search"], {"query": q}),
            CommandSpec("chat_sender_search", ["chat", "message", "list-by-sender"], {"sender-user-id": q, "start": start, "end": end, "limit": limit, "cursor": "0"}),
            CommandSpec("chat_keyword", ["chat", "message", "search"], {"keyword": q, "start": start, "end": end, "limit": limit, "cursor": "0"}),
            CommandSpec("doc_search", ["doc", "search"], {"query": q, "page-size": limit}),
            CommandSpec("calendar_events", ["calendar", "event", "list"], {"start": start, "end": end}),
            CommandSpec("attendance_hint", ["attendance", "summary"], {"user": q, "date": plain_start, "stats-type": "month"}),
        ])
    elif mode == "self":
        commands.extend([
            CommandSpec("current_user", ["contact", "user", "get-self"]),
            CommandSpec("top_conversations", ["chat", "list-top-conversations"], {"limit": str(limit), "cursor": "0"}),
            CommandSpec("mentions", ["chat", "message", "list-mentions"], {"start": start, "end": end, "limit": limit, "cursor": "0"}),
            CommandSpec("calendar_events", ["calendar", "event", "list"], {"start": start, "end": end}),
            CommandSpec("minutes_mine", ["minutes", "list", "mine"], {"start": start, "end": end, "max": limit}),
            CommandSpec("todo_open", ["todo", "task", "list"], {"page": "1", "size": limit, "status": "false"}),
            CommandSpec("report_sent", ["report", "sent"], {"start": start, "end": end, "size": min(limit, 20)}),
            CommandSpec("report_received", ["report", "list"], {"start": start, "end": end, "size": min(limit, 20)}),
            CommandSpec("oa_pending", ["oa", "approval", "list-pending"]),
        ])
    else:
        raise ValueError("mode must be one of: self, person, project")
    return CollectionPlan(mode=mode, query=query, days=days, limit=limit, commands=commands)


def execute_plan(plan: CollectionPlan, client: DwsClient, run_dir: Path, live: bool = False):
    raw_dir = Path(run_dir) / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    outputs = []
    for spec in plan.commands:
        out = raw_dir / f"{spec.output_name or spec.name}.json"
        if live:
            try:
                client.run_json(spec.path, spec.flags, output_path=out)
                outputs.append(out)
            except Exception as exc:
                import json
                error_out = raw_dir / f"{spec.output_name or spec.name}.error.json"
                error_out.write_text(
                    json.dumps(
                        {"error": str(exc), "command": spec.path, "flags": spec.flags},
                        ensure_ascii=False,
                        indent=2,
                    ),
                    encoding="utf-8",
                )
                outputs.append(error_out)
        else:
            import json
            out.write_text(json.dumps({"dry_plan": True, "command": spec.path, "flags": spec.flags}, ensure_ascii=False, indent=2), encoding="utf-8")
            outputs.append(out)
    return outputs


def resolve_person_identity(client: DwsClient, query: str, run_dir: Path):
    raw_dir = Path(run_dir) / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    payload = client.run_json(["contact", "user", "search"], {"query": query}, output_path=raw_dir / "identity_search.json")
    identity = _find_identity(payload)
    if not identity:
        return {"query": query, "resolved": False}
    identity["query"] = query
    identity["resolved"] = True
    return identity


def apply_person_identity(plan: CollectionPlan, identity):
    if plan.mode != "person" or not identity or not identity.get("userId"):
        return plan
    user_id = identity["userId"]
    for spec in plan.commands:
        if spec.name == "chat_sender_search":
            spec.flags.pop("sender-open-dingtalk-id", None)
            spec.flags["sender-user-id"] = user_id
        if spec.name == "attendance_hint":
            spec.flags["user"] = user_id
    return plan


def _find_identity(payload):
    if isinstance(payload, dict):
        user_id = payload.get("userId") or payload.get("userid") or payload.get("user_id")
        if user_id:
            return {
                "userId": user_id,
                "name": payload.get("name") or payload.get("userName") or payload.get("nick"),
                "openDingTalkId": payload.get("openDingTalkId"),
            }
        for value in payload.values():
            found = _find_identity(value)
            if found:
                return found
    if isinstance(payload, list):
        for item in payload:
            found = _find_identity(item)
            if found:
                return found
    return None
