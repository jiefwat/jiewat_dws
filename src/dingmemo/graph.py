import json
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable, List

from .models import MemoryEvent


@dataclass
class GraphNode:
    id: str
    kind: str
    label: str
    weight: int = 1


@dataclass
class GraphEdge:
    source: str
    target: str
    kind: str
    weight: int = 1


@dataclass
class KnowledgeGraph:
    query: str
    nodes: List[GraphNode]
    edges: List[GraphEdge]

    @property
    def node_count(self) -> int:
        return len(self.nodes)

    @property
    def edge_count(self) -> int:
        return len(self.edges)


def build_knowledge_graph(events: Iterable[MemoryEvent], query: str = "") -> KnowledgeGraph:
    event_list = list(events)
    node_weights = Counter()
    node_labels = {}
    node_kinds = {}
    edge_weights = Counter()

    def add_node(kind: str, label: str, weight: int = 1) -> str:
        node_id = f"{kind}:{label}"
        node_weights[node_id] += weight
        node_labels[node_id] = label
        node_kinds[node_id] = kind
        return node_id

    root_id = add_node("query", query or "workspace")
    for index, event in enumerate(event_list):
        source_id = add_node("source", event.source)
        event_label = event.title or f"event-{index + 1}"
        event_id = add_node("event", event_label)
        edge_weights[(root_id, event_id, "has_evidence")] += 1
        edge_weights[(event_id, source_id, "evidence_from")] += 1
        for actor in event.actors or []:
            person_id = add_node("person", actor)
            edge_weights[(person_id, event_id, "participated_in")] += 1
        for link in event.links or []:
            link_id = add_node("link", link)
            edge_weights[(event_id, link_id, "links_to")] += 1

    nodes = [GraphNode(id=node_id, kind=node_kinds[node_id], label=node_labels[node_id], weight=weight) for node_id, weight in node_weights.items()]
    edges = [GraphEdge(source=s, target=t, kind=k, weight=w) for (s, t, k), w in edge_weights.items()]
    nodes.sort(key=lambda n: (n.kind, -n.weight, n.label))
    edges.sort(key=lambda e: (e.kind, e.source, e.target))
    return KnowledgeGraph(query=query or "workspace", nodes=nodes, edges=edges)


def render_graph_markdown(graph: KnowledgeGraph) -> str:
    people = [node for node in graph.nodes if node.kind == "person"][:20]
    sources = [node for node in graph.nodes if node.kind == "source"][:20]
    events = [node for node in graph.nodes if node.kind == "event"][:30]
    lines = [
        "# DingMemo 知识图谱",
        "",
        f"- 查询目标：{graph.query}",
        f"- 节点数：{graph.node_count}",
        f"- 边数：{graph.edge_count}",
        "",
        "## 关键人员",
        "",
    ]
    lines.extend([f"- {node.label}: {node.weight}" for node in people] or ["- 暂无人员节点"])
    lines.extend(["", "## 来源节点", ""])
    lines.extend([f"- {node.label}: {node.weight}" for node in sources] or ["- 暂无来源节点"])
    lines.extend(["", "## 证据节点", ""])
    lines.extend([f"- {node.label}: {node.weight}" for node in events] or ["- 暂无证据节点"])
    return "\n".join(lines) + "\n"


def write_graph_outputs(graph: KnowledgeGraph, out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "graph.json"
    md_path = out_dir / "graph.md"
    json_path.write_text(json.dumps(asdict(graph), ensure_ascii=False, indent=2), encoding="utf-8")
    md_path.write_text(render_graph_markdown(graph), encoding="utf-8")
    return [json_path, md_path]
