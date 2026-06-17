from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


@dataclass
class CommandSpec:
    name: str
    path: List[str]
    flags: Dict[str, Any] = field(default_factory=dict)
    read_only: bool = True
    output_name: Optional[str] = None


@dataclass
class CollectionPlan:
    mode: str
    query: Optional[str]
    days: int
    limit: int
    commands: List[CommandSpec]


@dataclass
class ToolCapability:
    name: str
    description: str = ""


@dataclass
class ProductCapability:
    product: str
    description: str
    tool_count: int
    tools: List[ToolCapability]


@dataclass
class MemoryEvent:
    source: str
    title: str
    text: str = ""
    time: str = ""
    actors: List[str] = field(default_factory=list)
    links: List[str] = field(default_factory=list)
    raw_ref: str = ""
    sensitivity: str = "normal"


@dataclass
class AnalysisSummary:
    query: str
    total_events: int
    sources: List[Tuple[str, int]]
    people: List[Tuple[str, int]]
    timeline: List[MemoryEvent]
    risks: List[str]
    actions: List[str]
    events: List[MemoryEvent]
