import json
import re
from collections import Counter
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

RISK_WORDS = ("风险", "告警", "阻塞", "失败", "异常", "问题", "延期", "缺口", "报错", "卡住", "不可用")
ACTION_WORDS = ("需要", "确认", "补齐", "推进", "处理", "回复", "跟进", "沉淀", "安排", "修复", "排查", "同步")
DECISION_WORDS = ("决定", "结论", "确定", "已确认", "方案", "采用", "不做", "先", "统一")
QUESTION_WORDS = ("?", "？", "是否", "怎么", "为什么", "谁", "哪里", "能否", "是不是")
PROJECT_HINTS = ("Agent", "AGENT", "BI", "WMS", "HMS", "项目", "算法", "海外仓", "skill", "MCP", "客服", "数据")
WEAK_BUSINESS_SIGNALS = (
    "我猜gpt都有问题",
    "你们有这个问题吗",
    "有问题吗",
)
GENERIC_RECOMMENDATIONS = (
    "把风险逐条补 owner",
    "把动作项从聊天里抽到待办账本",
    "补 owner、关闭标准和复盘时间",
    "明确 owner、关闭标准和下一次复盘时间",
)


def load_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def get_path(payload: Any, *keys: str, default=None):
    current = payload
    for key in keys:
        if not isinstance(current, dict):
            return default
        current = current.get(key, default)
    return current if current is not None else default


def add_unique(items: List[str], value: Optional[str], limit: Optional[int] = None) -> None:
    value = compact(value or "", 240)
    if value and value not in items and (limit is None or len(items) < limit):
        items.append(value)


def compact(text: Any, limit: int = 140) -> str:
    value = " ".join(str(text or "").split())
    return value if len(value) <= limit else value[: limit - 1] + "…"


def clean_business_text(text: Any, limit: int = 180) -> str:
    """Remove transport artifacts so reports show business content only."""
    value = " ".join(str(text or "").split())
    value = re.sub(r"<[^>]+>", " ", value)
    value = re.sub(r"\[图片消息\]\(mediaId=[^)]+\)", "图片证据", value)
    value = re.sub(r"mediaId=[^\s)）]+", "图片证据", value)
    value = re.sub(r"fileId\s*[:=]\s*[^\s)）]+", "文件证据", value)
    value = re.sub(r"\$[A-Za-z0-9_+\-/=]{16,}", "文件证据", value)
    value = re.sub(r"url\s*[:=]\s*@[^\s)）]+", "视频证据", value)
    value = re.sub(r"[，,]?\s*请使用@开头的mediaId.*", "", value)
    value = re.sub(r"注意：如需下载使用dws[^，。；;]*", "", value)
    value = " ".join(value.split())
    return compact(value, limit)


def is_weak_business_signal(text: Any) -> bool:
    value = clean_business_text(text, 240).lower()
    if not value:
        return True
    normalized = re.sub(r"[\s，。？！?!,.、～~…]+", "", value)
    if normalized in {re.sub(r"[\s，。？！?!,.、～~…]+", "", x.lower()) for x in WEAK_BUSINESS_SIGNALS}:
        return True
    if len(normalized) <= 4 and any(token in normalized for token in ("问题", "gpt", "好", "嗯")):
        return True
    return False


def is_generic_recommendation(text: Any) -> bool:
    value = clean_business_text(text, 240)
    return any(token in value for token in GENERIC_RECOMMENDATIONS)


def concrete_next_step(project: str, fallback: str = "") -> str:
    project = project or "该事项"
    if "WMS" in project or "告警" in project:
        return "确认告警是否影响线上推荐结果，给出修复 owner、修复时间和验证日志。"
    if "海外仓" in project:
        return "对齐双跑报告差异项、当前一致率、发版/切换条件和回滚方案。"
    if "HMS" in project:
        return "确认回归责任人、生产发布前置条件、失败回滚标准和仓库影响范围。"
    if "Agent" in project or "Skill" in project or "BI" in project:
        return "给出生产报错复现路径、影响范围、修复 owner 和上线验证证据。"
    fallback_text = clean_business_text(fallback, 160)
    if fallback_text and not is_generic_recommendation(fallback_text):
        return fallback_text
    return f"确认 {project} 的当前状态、影响范围、负责人和预计关闭时间。"


def clean_artifact_name(value: str) -> str:
    return value.replace("_", " ").strip() or "未知会话"


def safe_name(value: Optional[str]) -> str:
    value = value or "unknown"
    value = re.sub(r"[^\w\u4e00-\u9fff-]+", "_", value).strip("_")
    return value[:48] or "unknown"


def looks_like_identifier(value: str) -> bool:
    return bool(re.fullmatch(r"[A-Za-z0-9_+\-/=]{12,}", value or ""))


def normalize_person_name(value: Optional[str]) -> str:
    name = compact(value or "", 60).strip()
    if not name or name in {"未知", "unknown", "None"} or looks_like_identifier(name):
        return ""
    return name


def message_sender(message: Dict[str, Any]) -> str:
    return normalize_person_name(
        message.get("sender")
        or message.get("senderName")
        or message.get("senderNick")
        or message.get("creatorName")
        or message.get("name")
    )


def message_content(message: Dict[str, Any]) -> str:
    for key in ("content", "text", "summary", "title", "subject", "name"):
        if message.get(key):
            return compact(message.get(key), 800)
    return ""


def extract_messages(payload: Any) -> List[Dict[str, Any]]:
    if isinstance(payload, list):
        return [x for x in payload if isinstance(x, dict)]
    if not isinstance(payload, dict):
        return []
    for key in ("messages", "messageList", "list", "items"):
        value = payload.get(key)
        if isinstance(value, list):
            return [x for x in value if isinstance(x, dict)]
    for value in payload.values():
        found = extract_messages(value)
        if found:
            return found
    return []


def iter_calendar_events(run_dir: Path) -> Iterable[Dict[str, Any]]:
    payload = load_json(Path(run_dir) / "raw" / "calendar_events.json")
    yield from get_path(payload, "result", "events", default=[]) or []


def iter_todos(run_dir: Path) -> Iterable[Dict[str, Any]]:
    payload = load_json(Path(run_dir) / "raw" / "todo_open.json")
    yield from get_path(payload, "result", "todoCards", default=[]) or []


def iter_top_conversations(run_dir: Path) -> Iterable[Dict[str, Any]]:
    payload = load_json(Path(run_dir) / "raw" / "top_conversations.json")
    yield from get_path(payload, "result", "conversations", default=[]) or []


def iter_mentions(run_dir: Path) -> Iterable[Tuple[str, Dict[str, Any]]]:
    payload = load_json(Path(run_dir) / "raw" / "mentions.json")
    for conv in get_path(payload, "result", "conversationMessagesList", default=[]) or []:
        title = conv.get("title") or "@我会话"
        for msg in conv.get("messages") or []:
            if isinstance(msg, dict):
                yield title, msg


def iter_enriched_group_messages(run_dir: Path) -> Iterable[Tuple[str, Dict[str, Any]]]:
    enriched = Path(run_dir) / "raw" / "enriched"
    for path in sorted(enriched.glob("group__*.json")) if enriched.exists() else []:
        group = clean_artifact_name(path.stem.replace("group__", ""))
        for msg in extract_messages(load_json(path)):
            yield group, msg


def iter_enriched_direct_messages(run_dir: Path) -> Iterable[Tuple[str, Dict[str, Any]]]:
    enriched = Path(run_dir) / "raw" / "enriched"
    for path in sorted(enriched.glob("direct__*.json")) if enriched.exists() else []:
        peer = clean_artifact_name(path.stem.replace("direct__", ""))
        for msg in extract_messages(load_json(path)):
            yield peer, msg


def iter_contact_candidates(run_dir: Path) -> Iterable[Tuple[str, Dict[str, Any]]]:
    enriched = Path(run_dir) / "raw" / "enriched"
    for path in sorted(enriched.glob("contact__*.json")) if enriched.exists() else []:
        label = clean_artifact_name(path.stem.replace("contact__", ""))
        payload = load_json(path)
        for item in _flatten_dicts(payload):
            name = normalize_person_name(item.get("name") or item.get("userName") or item.get("displayName") or label)
            if name:
                yield name, item


def _flatten_dicts(payload: Any) -> Iterable[Dict[str, Any]]:
    if isinstance(payload, dict):
        if any(k in payload for k in ("name", "userName", "displayName", "userId", "userid")):
            yield payload
        for value in payload.values():
            yield from _flatten_dicts(value)
    elif isinstance(payload, list):
        for item in payload:
            yield from _flatten_dicts(item)


def project_name(text: str, fallback: str = "日常协作") -> str:
    text = compact(text or "", 160)
    upper = text.upper()
    if "BI" in upper and "AGENT" in upper:
        return "BI Agent"
    if "AGENTS" in text.lower() or "AGENT" in upper or "skill" in text.lower() or "MCP" in text:
        return "Agent / Skill"
    if "WMS" in upper or "告警" in text:
        return "WMS 告警"
    if "HMS" in upper:
        return "HMS 业务线"
    if "海外仓" in text:
        return "海外仓项目"
    if "数据" in text or "算法" in text:
        return "数据算法"
    for hint in PROJECT_HINTS:
        if hint in text:
            return text[:28]
    return text[:28] or fallback


def classify_work_text(text: str) -> List[str]:
    text = text or ""
    labels: List[str] = []
    if any(word in text for word in RISK_WORDS):
        labels.append("risk")
    if any(word in text for word in ACTION_WORDS):
        labels.append("action")
    if any(word in text for word in DECISION_WORDS):
        labels.append("decision")
    if any(word in text for word in QUESTION_WORDS):
        labels.append("question")
    return labels


def top_counts(values: Iterable[str], limit: int = 5) -> List[Tuple[str, int]]:
    return Counter(v for v in values if v).most_common(limit)
