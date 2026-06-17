import json
from pathlib import Path

from dingmemo.dws_client import DwsClient, DwsResult


class FakeRunner:
    def __init__(self):
        self.commands = []

    def __call__(self, command, timeout):
        self.commands.append((command, timeout))
        return DwsResult(command=command, returncode=0, stdout=json.dumps({"ok": True}), stderr="")


def test_run_json_adds_format_json_and_writes_audit(tmp_path):
    runner = FakeRunner()
    client = DwsClient(audit_dir=tmp_path / "audit", runner=runner)
    data = client.run_json(["contact", "user", "get-self"], flags={"timeout": 10})

    assert data == {"ok": True}
    command, timeout = runner.commands[0]
    assert command[:4] == ["dws", "contact", "user", "get-self"]
    assert command[-2:] == ["--format", "json"]
    assert "--timeout" in command
    assert timeout == 30
    audit_files = list((tmp_path / "audit").glob("*.json"))
    assert len(audit_files) == 1
    audit = json.loads(audit_files[0].read_text())
    assert audit["returncode"] == 0
    assert audit["command"][0] == "dws"


def test_run_json_writes_raw_output_when_requested(tmp_path):
    runner = FakeRunner()
    client = DwsClient(audit_dir=tmp_path / "audit", runner=runner)
    raw_path = tmp_path / "raw" / "profile.json"
    client.run_json(["contact", "user", "get-self"], output_path=raw_path)

    assert json.loads(raw_path.read_text()) == {"ok": True}
