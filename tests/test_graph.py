from dingmemo.graph import build_knowledge_graph, render_graph_markdown
from dingmemo.models import MemoryEvent


def test_build_knowledge_graph_links_people_sources_and_events():
    events = [
        MemoryEvent(source="chat", title="项目风险", text="接口阻塞", actors=["张三", "李四"], time="2026-06-12T10:00:00+08:00"),
        MemoryEvent(source="doc", title="方案文档", text="里程碑", actors=["张三"], time="2026-06-12T11:00:00+08:00"),
    ]
    graph = build_knowledge_graph(events, query="DingMemo")

    assert graph.query == "DingMemo"
    assert graph.node_count >= 5
    assert any(node.kind == "person" and node.label == "张三" for node in graph.nodes)
    assert any(edge.kind == "participated_in" for edge in graph.edges)
    assert any(edge.kind == "evidence_from" for edge in graph.edges)


def test_render_graph_markdown_contains_top_people_and_sources():
    graph = build_knowledge_graph([
        MemoryEvent(source="chat", title="推进", actors=["张三"]),
        MemoryEvent(source="todo", title="补齐测试", actors=["李四"]),
    ])
    markdown = render_graph_markdown(graph)
    assert "# DingMemo 知识图谱" in markdown
    assert "张三" in markdown
    assert "chat" in markdown
