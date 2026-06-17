from dataclasses import dataclass
import json

from dingmemo.report_io import to_dict, write_json_html


@dataclass
class Child:
    value: int


@dataclass
class Parent:
    name: str
    child: Child


def test_to_dict_recursively_serializes_dataclasses_and_lists():
    payload = to_dict({"items": [Parent("demo", Child(3))]})

    assert payload == {"items": [{"name": "demo", "child": {"value": 3}}]}


def test_write_json_html_creates_pair(tmp_path):
    paths = write_json_html(tmp_path, "sample", {"ok": True}, "<html><body><h1>OK</h1></body></html>")

    assert [p.name for p in paths] == ["sample.json", "sample.html"]
    assert json.loads((tmp_path / "sample.json").read_text(encoding="utf-8")) == {"ok": True}
    assert "<h1>OK</h1>" in (tmp_path / "sample.html").read_text(encoding="utf-8")
