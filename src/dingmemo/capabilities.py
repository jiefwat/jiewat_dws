import json
from pathlib import Path
from typing import Any, Dict, Iterable, List

from .models import ProductCapability, ToolCapability


def build_capability_matrix(schema: Dict[str, Any]) -> List[ProductCapability]:
    rows: List[ProductCapability] = []
    for product in schema.get("products", []):
        tools = product.get("tools") or []
        tool_rows = []
        for tool in tools:
            if not isinstance(tool, dict):
                continue
            name = tool.get("canonical_name") or tool.get("name") or tool.get("cli_path") or "unknown"
            tool_rows.append(ToolCapability(name=name, description=tool.get("description") or ""))
        rows.append(
            ProductCapability(
                product=product.get("name") or product.get("product") or "unknown",
                description=product.get("description") or "",
                tool_count=len(tool_rows),
                tools=tool_rows,
            )
        )
    return rows


def render_capability_markdown(matrix: Iterable[ProductCapability]) -> str:
    lines = ["# dws 能力矩阵", "", "| 产品 | 工具数 | 说明 |", "| --- | ---: | --- |"]
    matrix_list = list(matrix)
    for row in matrix_list:
        lines.append(f"| {row.product} | {row.tool_count} | {row.description.replace('|', '/')} |")
    lines.append("")
    for row in matrix_list:
        lines.append(f"## {row.product}")
        lines.append("")
        for tool in row.tools[:80]:
            desc = tool.description.replace("\n", " ").strip()
            lines.append(f"- `{tool.name}`：{desc}")
        lines.append("")
    return "\n".join(lines)


def write_capability_outputs(schema: Dict[str, Any], out_dir: Path) -> List[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    matrix = build_capability_matrix(schema)
    json_path = out_dir / "capability_matrix.json"
    md_path = out_dir / "capability_matrix.md"
    json_path.write_text(json.dumps([row.__dict__ for row in matrix], ensure_ascii=False, default=lambda o: o.__dict__, indent=2), encoding="utf-8")
    md_path.write_text(render_capability_markdown(matrix), encoding="utf-8")
    return [json_path, md_path]
