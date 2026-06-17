import json
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, List

from .signals import (
    compact,
    iter_calendar_events,
    iter_enriched_direct_messages,
    iter_enriched_group_messages,
    iter_mentions,
    iter_todos,
    message_content,
    message_sender,
)


@dataclass
class SearchResult:
    source: str
    title: str
    text: str
    raw_ref: str
    score: float


def build_search_index(run_dir: Path, db_path: Path) -> dict:
    run_dir = Path(run_dir)
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    docs = list(_iter_documents(run_dir))
    with sqlite3.connect(db_path) as conn:
        conn.execute("DROP TABLE IF EXISTS docs")
        conn.execute("CREATE VIRTUAL TABLE docs USING fts5(source, title, text, raw_ref)")
        conn.executemany("INSERT INTO docs(source,title,text,raw_ref) VALUES(?,?,?,?)", docs)
        conn.commit()
    return {"documents": len(docs), "db_path": str(db_path)}


def search_index(db_path: Path, query: str, limit: int = 10) -> List[SearchResult]:
    db_path = Path(db_path)
    if not db_path.exists() or not query.strip():
        return []
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        try:
            rows = conn.execute(
                "SELECT source,title,text,raw_ref,bm25(docs) AS score FROM docs WHERE docs MATCH ? ORDER BY score LIMIT ?",
                (_fts_query(query), limit),
            ).fetchall()
        except sqlite3.OperationalError:
            rows = conn.execute(
                "SELECT source,title,text,raw_ref,0.0 AS score FROM docs WHERE text LIKE ? OR title LIKE ? LIMIT ?",
                (f"%{query}%", f"%{query}%", limit),
            ).fetchall()
    return [SearchResult(row["source"], row["title"], row["text"], row["raw_ref"], float(row["score"])) for row in rows]


def write_search_outputs(stats: dict, results: List[SearchResult], out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "search_results.json"
    html_path = out_dir / "search_results.html"
    payload = {"stats": stats, "results": [r.__dict__ for r in results]}
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    html_path.write_text(_render(payload), encoding="utf-8")
    return [json_path, html_path]


def _iter_documents(run_dir: Path) -> Iterable[tuple]:
    raw = run_dir / "raw"
    for event in iter_calendar_events(run_dir):
        title = event.get("summary") or "未命名日程"
        yield ("calendar", title, title, str(raw / "calendar_events.json"))
    for todo in iter_todos(run_dir):
        title = todo.get("subject") or todo.get("title") or "未命名待办"
        yield ("todo", title, title, str(raw / "todo_open.json"))
    for context, msg in iter_mentions(run_dir):
        yield ("mention", context, message_content(msg), str(raw / "mentions.json"))
    for context, msg in iter_enriched_group_messages(run_dir):
        title = f"群聊/{context}/{message_sender(msg) or '未知'}"
        yield ("group", title, message_content(msg), str(raw / "enriched" / f"group__{context.replace(' ', '_')}.json"))
    for context, msg in iter_enriched_direct_messages(run_dir):
        title = f"单聊/{context}/{message_sender(msg) or '未知'}"
        yield ("direct", title, message_content(msg), str(raw / "enriched" / f"direct__{context.replace(' ', '_')}.json"))
    for path in sorted((run_dir / "reports").glob("*.json")) if (run_dir / "reports").exists() else []:
        if path.name in {"executive_dashboard.json"}:
            continue
        text = compact(path.read_text(encoding="utf-8", errors="ignore"), 1800)
        yield ("report", path.stem, text, str(path))


def _fts_query(query: str) -> str:
    tokens = [t.strip('"') for t in query.replace("/", " ").split() if t.strip()]
    return " OR ".join(f'"{t}"' for t in tokens) or '""'


def _render(payload: dict) -> str:
    rows = "".join(f"<li><b>{r['source']}</b> {r['title']}<br><span>{r['text']}</span><br><code>{r['raw_ref']}</code></li>" for r in payload["results"]) or "<li>暂无结果</li>"
    return f'<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><title>DingMemo 搜索结果</title><style>body{{font-family:Arial,"PingFang SC",sans-serif;background:#f7efdd;color:#17211d}}main{{max-width:1000px;margin:40px auto}}li{{background:#fffaf0;margin:12px 0;padding:16px;border-radius:18px}}span{{color:#66736c}}code{{color:#9d3a21}}</style></head><body><main><h1>搜索结果</h1><p>索引文档 {payload["stats"].get("documents",0)} 条</p><ul>{rows}</ul></main></body></html>'
