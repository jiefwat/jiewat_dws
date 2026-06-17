import json
from pathlib import Path
from typing import Any, Dict, Iterable, List

from .models import MemoryEvent


def normalize_artifacts(paths: Iterable[Path]) -> List[MemoryEvent]:
    events: List[MemoryEvent] = []
    for path in paths:
        try:
            payload = json.loads(Path(path).read_text(encoding="utf-8"))
        except Exception:
            continue
        events.extend(_normalize_payload(Path(path), payload))
    return events


def _normalize_payload(path: Path, payload: Any) -> List[MemoryEvent]:
    items = _extract_items(payload)
    if not items and isinstance(payload, dict) and not payload.get("dry_plan"):
        items = [payload]
    return [_event_from_item(path, item) for item in items if isinstance(item, dict)]


def _extract_items(payload: Any) -> List[Any]:
    if isinstance(payload, list):
        return payload
    if not isinstance(payload, dict):
        return []
    for key in ("items", "list", "data", "result", "records", "messages"):
        value = payload.get(key)
        if isinstance(value, list):
            return value
        if isinstance(value, dict):
            nested = _extract_items(value)
            if nested:
                return nested
    return []


def _event_from_item(path: Path, item: Dict[str, Any]) -> MemoryEvent:
    source = _source_from_name(path.name)
    title = _first(item, "title", "subject", "name", "summary", "content", "text", default=path.stem)
    text = _first(item, "content", "text", "summary", "description", "body", "snippet", default="")
    time = _first(item, "sendTime", "createTime", "createdTime", "startTime", "dueTime", "modifiedTime", "time", default="")
    actors = []
    for key in ("senderName", "creatorName", "ownerName", "userName", "name", "from"):
        value = item.get(key)
        if isinstance(value, str) and value and value not in actors:
            actors.append(value)
    links = []
    for key in ("url", "link", "jumpUrl", "processInstanceUrl"):
        value = item.get(key)
        if isinstance(value, str) and value:
            links.append(value)
    return MemoryEvent(source=source, title=str(title), text=str(text), time=str(time), actors=actors, links=links, raw_ref=str(path))


def _first(item: Dict[str, Any], *keys: str, default: str = "") -> Any:
    for key in keys:
        value = item.get(key)
        if value not in (None, ""):
            return value
    return default


def _source_from_name(name: str) -> str:
    prefixes = {
        "chat": "chat", "doc": "doc", "calendar": "calendar", "minutes": "minutes",
        "todo": "todo", "oa": "oa", "report": "report", "mail": "mail", "contact": "contact",
        "person": "contact", "current": "contact", "attendance": "attendance", "enterprise": "aisearch",
        "group": "chat", "top": "chat", "mentions": "chat",
    }
    for prefix, source in prefixes.items():
        if name.startswith(prefix):
            return source
    return name.split("_")[0]
