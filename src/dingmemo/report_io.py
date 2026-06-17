import json
from pathlib import Path
from typing import Any, List


def to_dict(obj: Any) -> Any:
    if hasattr(obj, "__dict__"):
        return {key: to_dict(value) for key, value in obj.__dict__.items()}
    if isinstance(obj, list):
        return [to_dict(value) for value in obj]
    if isinstance(obj, tuple):
        return [to_dict(value) for value in obj]
    if isinstance(obj, dict):
        return {key: to_dict(value) for key, value in obj.items()}
    return obj


def write_json_html(out_dir: Path, stem: str, payload: Any, html: str) -> List[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / f"{stem}.json"
    html_path = out_dir / f"{stem}.html"
    json_path.write_text(json.dumps(to_dict(payload), ensure_ascii=False, indent=2), encoding="utf-8")
    html_path.write_text(html, encoding="utf-8")
    return [json_path, html_path]
