from collections import Counter
from typing import Iterable, List

from .models import AnalysisSummary, MemoryEvent

RISK_WORDS = ("风险", "阻塞", "延期", "卡住", "失败", "问题", "告警", "缺口", "blocked", "risk")
ACTION_WORDS = ("待办", "需要", "跟进", "确认", "补齐", "推进", "处理", "完成", "todo", "action")


def analyze_events(events: Iterable[MemoryEvent], query: str = "") -> AnalysisSummary:
    event_list = list(events)
    source_counts = Counter(event.source for event in event_list)
    people_counts = Counter(actor for event in event_list for actor in event.actors)
    risks = []
    actions = []
    for event in event_list:
        blob = f"{event.title} {event.text}"
        if any(word.lower() in blob.lower() for word in RISK_WORDS):
            risks.append(_compact(blob))
        if event.source == "todo" or any(word.lower() in blob.lower() for word in ACTION_WORDS):
            actions.append(_compact(blob))
    timeline: List[MemoryEvent] = sorted(event_list, key=lambda e: e.time or "", reverse=True)[:30]
    return AnalysisSummary(
        query=query or "DingMemo",
        total_events=len(event_list),
        sources=source_counts.most_common(),
        people=people_counts.most_common(),
        timeline=timeline,
        risks=risks[:20],
        actions=actions[:20],
        events=event_list,
    )


def _compact(text: str, limit: int = 160) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= limit else text[: limit - 1] + "…"
