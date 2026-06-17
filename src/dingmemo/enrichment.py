import json
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

from .models import CommandSpec


@dataclass
class EnrichmentPlan:
    run_dir: str
    window_start: str
    group_commands: List[CommandSpec] = field(default_factory=list)
    direct_commands: List[CommandSpec] = field(default_factory=list)


def build_enrichment_plan(run_dir: Path, max_groups: int = 5, max_people: int = 5, group_limit: int = 50, direct_limit: int = 30) -> EnrichmentPlan:
    run_dir = Path(run_dir)
    window_start = _window_start(run_dir)
    top = _load(run_dir / "raw" / "top_conversations.json")
    calendar = _load(run_dir / "raw" / "calendar_events.json")
    mentions = _load(run_dir / "raw" / "mentions.json")

    group_commands: List[CommandSpec] = []
    for conv in _get(top, "result", "conversations", default=[]):
        if conv.get("singleChat"):
            continue
        group_id = conv.get("openConversationId")
        title = conv.get("title") or "group"
        if not group_id:
            continue
        safe = _safe_name(title)
        group_commands.append(CommandSpec(
            name=f"group__{safe}",
            path=["chat", "message", "list"],
            flags={"group": group_id, "time": window_start, "forward": True, "limit": group_limit},
            read_only=True,
            output_name=f"enriched/group__{safe}",
        ))
        if len(group_commands) >= max_groups:
            break

    names: List[str] = []
    for event in _get(calendar, "result", "events", default=[]):
        for attendee in event.get("attendees") or []:
            if attendee.get("self"):
                continue
            _add_unique(names, attendee.get("displayName"))
    for conv in _get(mentions, "result", "conversationMessagesList", default=[]):
        for msg in conv.get("messages") or []:
            _add_unique(names, msg.get("sender"))

    direct_commands: List[CommandSpec] = []
    for name in names[:max_people]:
        direct_commands.append(CommandSpec(
            name=f"contact_search__{_safe_name(name)}",
            path=["contact", "user", "search"],
            flags={"query": name},
            read_only=True,
            output_name=f"enriched/contact__{_safe_name(name)}",
        ))
    return EnrichmentPlan(run_dir=str(run_dir), window_start=window_start, group_commands=group_commands, direct_commands=direct_commands)


def execute_enrichment_plan(plan: EnrichmentPlan, client, run_dir: Path) -> List[Path]:
    run_dir = Path(run_dir)
    out_dir = run_dir / "raw" / "enriched"
    out_dir.mkdir(parents=True, exist_ok=True)
    outputs: List[Path] = []

    for command in plan.group_commands:
        out = run_dir / "raw" / f"{command.output_name}.json"
        try:
            client.run_json(command.path, command.flags, output_path=out)
        except Exception as exc:
            out = run_dir / "raw" / f"{command.output_name}.error.json"
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps({"error": str(exc), "command": command.path, "flags": _safe_flags(command.flags)}, ensure_ascii=False, indent=2), encoding="utf-8")
        outputs.append(out)

    # Resolve contact -> userId -> direct chat list. Keep both contact and direct artifacts.
    for command in plan.direct_commands:
        contact_out = run_dir / "raw" / f"{command.output_name}.json"
        try:
            payload = client.run_json(command.path, command.flags, output_path=contact_out)
            outputs.append(contact_out)
            identity = _find_identity(payload)
            if not identity:
                continue
            safe = _safe_name(command.flags.get("query") or identity.get("name") or identity.get("userId"))
            direct_out = out_dir / f"direct__{safe}.json"
            client.run_json(["chat", "message", "list-direct"], {"user": identity["userId"], "time": plan.window_start, "forward": True, "limit": 30}, output_path=direct_out)
            outputs.append(direct_out)
        except Exception as exc:
            err = run_dir / "raw" / f"{command.output_name}.error.json"
            err.parent.mkdir(parents=True, exist_ok=True)
            err.write_text(json.dumps({"error": str(exc), "command": command.path, "flags": _safe_flags(command.flags)}, ensure_ascii=False, indent=2), encoding="utf-8")
            outputs.append(err)
    return outputs


def _window_start(run_dir: Path) -> str:
    plan = _load(run_dir / "plan.json")
    for command in plan.get("commands", []):
        flags = command.get("flags") or {}
        if flags.get("start"):
            try:
                return datetime.fromisoformat(flags["start"]).strftime("%Y-%m-%d %H:%M:%S")
            except Exception:
                return str(flags["start"]).replace("T", " ")[:19]
    return datetime.now().strftime("%Y-%m-%d 00:00:00")


def _find_identity(payload) -> Optional[Dict[str, str]]:
    if isinstance(payload, dict):
        user_id = payload.get("userId") or payload.get("userid") or payload.get("user_id")
        if user_id:
            return {"userId": user_id, "name": payload.get("name") or payload.get("userName") or ""}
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


def _safe_flags(flags):
    clean = dict(flags)
    for key in list(clean):
        if "id" in key.lower() or "user" in key.lower() or "group" in key.lower():
            clean[key] = "<redacted>"
    return clean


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


def _add_unique(items: List[str], value: Optional[str]) -> None:
    value = (value or "").strip()
    if value and value not in items and not _looks_like_identifier(value):
        items.append(value)


def _safe_name(value: Optional[str]) -> str:
    value = value or "unknown"
    value = re.sub(r"[^\w\u4e00-\u9fff-]+", "_", value).strip("_")
    return value[:40] or "unknown"


def _looks_like_identifier(value: str) -> bool:
    return bool(re.fullmatch(r"[A-Za-z0-9_+\-/=]{12,}", value or ""))
