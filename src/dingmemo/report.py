import html
import json
from dataclasses import asdict
from pathlib import Path

from .models import AnalysisSummary


def render_markdown_report(summary: AnalysisSummary) -> str:
    lines = [
        "# DingMemo 工作记忆报告",
        "",
        f"- 查询目标：{summary.query}",
        f"- 事件数量：{summary.total_events}",
        "",
        "## 来源分布",
        "",
    ]
    for source, count in summary.sources:
        lines.append(f"- {source}: {count}")
    lines.extend(["", "## 关键人员", ""])
    for person, count in summary.people[:20]:
        lines.append(f"- {person}: {count}")
    lines.extend(["", "## 风险 / 阻塞", ""])
    lines.extend([f"- {item}" for item in summary.risks] or ["- 暂无明显风险词命中"])
    lines.extend(["", "## 建议动作", ""])
    lines.extend([f"- {item}" for item in summary.actions] or ["- 暂无明显动作项命中"])
    lines.extend(["", "## 时间线证据", ""])
    for event in summary.timeline:
        actor = ", ".join(event.actors) if event.actors else "未知"
        lines.append(f"- [{event.source}] {event.time} {event.title}（{actor}）")
        if event.text and event.text != event.title:
            lines.append(f"  - {event.text[:240]}")
    return "\n".join(lines) + "\n"


def render_html_report(summary: AnalysisSummary) -> str:
    body = html.escape(render_markdown_report(summary))
    return f"""<!doctype html>
<html lang=\"zh-CN\">
<head>
  <meta charset=\"utf-8\">
  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">
  <title>DingMemo 工作记忆报告</title>
  <style>
    body {{ margin: 0; font-family: 'Songti SC', 'Noto Serif CJK SC', serif; background: #f5f1e8; color: #222; }}
    main {{ max-width: 980px; margin: 40px auto; padding: 32px; background: #fffaf0; border: 1px solid #d7c7a2; box-shadow: 0 18px 60px rgba(80,60,30,.12); }}
    pre {{ white-space: pre-wrap; line-height: 1.72; font-size: 15px; }}
  </style>
</head>
<body><main><pre>{body}</pre></main></body>
</html>"""


def write_reports(summary: AnalysisSummary, out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    md = out_dir / "report.md"
    html_path = out_dir / "report.html"
    json_path = out_dir / "summary.json"
    md.write_text(render_markdown_report(summary), encoding="utf-8")
    html_path.write_text(render_html_report(summary), encoding="utf-8")
    json_path.write_text(json.dumps(asdict(summary), ensure_ascii=False, indent=2), encoding="utf-8")
    return [md, html_path, json_path]
