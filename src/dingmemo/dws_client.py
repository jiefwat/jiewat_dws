import json
import subprocess
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from .safety import SafetyPolicy, redact_sensitive


@dataclass
class DwsResult:
    command: List[str]
    returncode: int
    stdout: str
    stderr: str


Runner = Callable[[List[str], int], DwsResult]


def default_runner(command: List[str], timeout: int) -> DwsResult:
    proc = subprocess.run(command, capture_output=True, text=True, timeout=timeout)
    return DwsResult(command=command, returncode=proc.returncode, stdout=proc.stdout, stderr=proc.stderr)


class DwsClient:
    def __init__(self, audit_dir: Path, runner: Runner = default_runner, policy: Optional[SafetyPolicy] = None):
        self.audit_dir = Path(audit_dir)
        self.runner = runner
        self.policy = policy or SafetyPolicy()
        self.audit_dir.mkdir(parents=True, exist_ok=True)

    def run_json(
        self,
        path: List[str],
        flags: Optional[Dict[str, Any]] = None,
        output_path: Optional[Path] = None,
        timeout: int = 30,
    ) -> Any:
        command = self._build_command(path, flags or {})
        self.policy.assert_allowed(command)
        result = self.runner(command, timeout)
        parsed = self._parse_json(result)
        if output_path is not None:
            output_path = Path(output_path)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(json.dumps(parsed, ensure_ascii=False, indent=2), encoding="utf-8")
        self._write_audit(result, output_path)
        if result.returncode != 0:
            raise RuntimeError(f"dws command failed: {' '.join(command)}\n{result.stderr}")
        return parsed

    def _build_command(self, path: List[str], flags: Dict[str, Any]) -> List[str]:
        command = ["dws", *path]
        for key, value in flags.items():
            if value is None:
                continue
            flag = key if key.startswith("--") else f"--{key.replace('_', '-')}"
            if isinstance(value, bool):
                command.extend([flag, "true" if value else "false"])
            else:
                command.extend([flag, str(value)])
        if "--format" not in command and "-f" not in command:
            command.extend(["--format", "json"])
        return command

    def _parse_json(self, result: DwsResult) -> Any:
        text = result.stdout.strip()
        if not text:
            return {"success": result.returncode == 0, "stderr": result.stderr.strip()}
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return {"raw": text, "stderr": result.stderr.strip(), "success": result.returncode == 0}

    def _write_audit(self, result: DwsResult, output_path: Optional[Path]) -> None:
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        audit = {
            "timestamp": stamp,
            "command": result.command,
            "returncode": result.returncode,
            "stderr": result.stderr[-2000:],
            "output_path": str(output_path) if output_path else None,
        }
        audit_path = self.audit_dir / f"{stamp}.json"
        audit_path.write_text(json.dumps(redact_sensitive(audit), ensure_ascii=False, indent=2), encoding="utf-8")
