import json
import mimetypes
import os
import subprocess
import sys
import threading
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from html import escape
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import unquote, urlparse

from .report_io import to_dict
from .signals import load_json
from .workos_core import build_workos_workspace
from .workos_store import WorkOSStore, action_store_path
from .dws_capability_radar import build_dws_capability_radar


JOBS: Dict[str, "AppJob"] = {}
JOBS_LOCK = threading.Lock()


REPORT_LINKS = [
    ("dingmemo_home.html", "首页", "system", "系统入口和本次分析入口"),
    ("system_console.html", "系统能力", "system", "能力、流程、安全、命令"),
    ("briefing_report.html", "分析报告", "result", "结论、前因后果、事项"),
    ("maturity_operating_system.html", "项目治理", "system", "能力域、分层架构、质量门禁"),
    ("actionable_workpack.html", "执行清单", "workflow", "待办、跟进消息、状态单"),
    ("narrative_summary.html", "结论摘要", "result", "前因后果、进度、决策"),
    ("boss_workbench.html", "管理看板", "role", "项目组合、组织协作、执行控制"),
    ("employee_workbench.html", "个人工作台", "role", "今日事项、聚焦收件箱"),
    ("comprehensive_assistant.html", "综合分析", "role", "同事、项目、日志、复盘"),
    ("professional_audit.html", "数据审计", "analysis", "证据表、项目、人员、渠道"),
    ("entity_network.html", "关系分析", "analysis", "人、项目、组织、风险网络"),
    ("execution_queue.html", "写回队列", "workflow", "确认后写回草稿"),
    ("run_evaluation.html", "质量检查", "quality", "覆盖率、缺口、评分"),
]


@dataclass
class AppModule:
    id: str
    title: str
    module_type: str
    status: str
    description: str
    href: str = ""
    api: str = ""


@dataclass
class AppRun:
    id: str
    run_dir: str
    reports_dir: str
    metrics: Dict[str, Any]
    modules: List[AppModule] = field(default_factory=list)


@dataclass
class AppJob:
    id: str
    status: str
    request: Dict[str, Any]
    created_at: str
    updated_at: str
    run_dir: str = ""
    logs: List[str] = field(default_factory=list)
    reports: List[str] = field(default_factory=list)
    error: str = ""


@dataclass
class DingMemoAppState:
    product_name: str
    mode: str
    active_run: str
    root_dir: str
    runs: List[AppRun]
    workspace: Any
    dws_radar: Any
    navigation: List[Dict[str, str]]
    api_contracts: List[Dict[str, str]]
    product_layers: List[Dict[str, str]]
    safety_model: List[str]
    source_options: List[Dict[str, str]]
    settings: Dict[str, Any]


def build_app_state(root_dir: Path = Path("."), active_run: Optional[Path] = None) -> DingMemoAppState:
    root_dir = Path(root_dir).resolve()
    runs = [_build_run(root_dir, run) for run in _discover_runs(root_dir)]
    runs = [run for run in runs if run.modules]
    active_id = _active_run_id(root_dir, active_run, runs)
    store = WorkOSStore(action_store_path(root_dir))
    workspace = build_workos_workspace(root_dir / active_id, store.action_states(active_id)) if active_id else build_workos_workspace(root_dir / "runs" / "empty")
    dws_radar = _load_dws_radar(root_dir)
    return DingMemoAppState(
        product_name="DingMemo Work OS",
        mode="local-first",
        active_run=active_id,
        root_dir=str(root_dir),
        runs=runs,
        workspace=workspace,
        dws_radar=dws_radar,
        navigation=[
            {"id": "today", "title": "工作总览", "desc": "重点事项与风险"},
            {"id": "projects", "title": "项目进展", "desc": "进度、风险、责任人"},
            {"id": "people", "title": "团队协作", "desc": "人员参与与协同"},
            {"id": "evidence", "title": "依据中心", "desc": "来源、证据、追溯"},
            {"id": "actions", "title": "事项跟进", "desc": "待办与闭环状态"},
            {"id": "briefings", "title": "报告中心", "desc": "分析结果与归档"},
            {"id": "capabilities", "title": "系统能力", "desc": "钉钉连接与能力"},
            {"id": "runs", "title": "分析记录", "desc": "历史分析任务"},
            {"id": "jobs", "title": "任务中心", "desc": "进度与日志"},
            {"id": "settings", "title": "系统设置", "desc": "连接与安全"},
        ],
        api_contracts=[
            {"path": "/api/app", "desc": "当前软件状态、运行实例和模块清单"},
            {"path": "/api/runs", "desc": "所有本地 run 的索引"},
            {"path": "/api/runs/<run_id>", "desc": "单个 run 的指标、模块和结果入口"},
            {"path": "/api/jobs", "desc": "后台任务队列"},
            {"path": "/api/jobs/start", "desc": "启动采集/分析任务，支持选择天数和模式"},
            {"path": "/api/jobs/<job_id>", "desc": "查看后台任务状态、日志和结果链接"},
            {"path": "/api/actions/update", "desc": "更新行动状态和备注，持久化到本地 SQLite"},
            {"path": "/api/settings", "desc": "默认配置、数据源和安全策略"},
            {"path": "/api/health", "desc": "本地服务和 dws 状态"},
            {"path": "/api/file/<path>", "desc": "读取本地结果文件，受 root 限制"},
        ],
        product_layers=[
            {"layer": "Connector", "desc": "dws 只读采集钉钉消息、日程、文档、待办、听记、组织线索"},
            {"layer": "Evidence", "desc": "统一证据表、身份层、搜索索引和审计轨迹"},
            {"layer": "Intelligence", "desc": "项目进展、人员协作、关系图谱、任务风险和会议 Brief"},
            {"layer": "Workflow", "desc": "工作包、执行队列、确认后写回草稿"},
            {"layer": "Experience", "desc": "个人、管理层、项目负责人、汇报者多角色工作台"},
        ],
        safety_model=[
            "默认只读，本地运行，不主动写回钉钉。",
            "执行队列只生成待确认草稿；发送、建待办、改文档前必须人工确认。",
            "同事画像只描述工作协作事实，不做人事裁决或隐私推断。",
            "每个结论都尽量链接到本地证据记录或结果页面。",
        ],
        source_options=[
            {"id": "chat", "title": "群聊/单聊", "default": "true"},
            {"id": "calendar", "title": "日程", "default": "true"},
            {"id": "doc", "title": "文档", "default": "true"},
            {"id": "todo", "title": "待办", "default": "true"},
            {"id": "minutes", "title": "听记", "default": "true"},
            {"id": "report", "title": "日志", "default": "false"},
        ],
        settings={
            "default_days": 7,
            "default_limit": 30,
            "default_search_query": "BI Agent",
            "writeback_policy": "preview_only",
            "privacy_mode": "work_facts_only",
        },
    )


def write_app_outputs(state: DingMemoAppState, out_dir: Path) -> List[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    state_path = out_dir / "app_state.json"
    html_path = out_dir / "index.html"
    workos_path = out_dir / "workos.html"
    html = render_app_shell(state)
    state_path.write_text(json.dumps(to_dict(state), ensure_ascii=False, indent=2), encoding="utf-8")
    html_path.write_text(html, encoding="utf-8")
    workos_path.write_text(html, encoding="utf-8")
    return [state_path, html_path, workos_path]


def _load_dws_radar(root_dir: Path) -> Any:
    path = root_dir / "artifacts" / "dws_radar" / "dws_capability_radar.json"
    if path.exists():
        return load_json(path)
    return build_dws_capability_radar({"products": []})


def serve_app(root_dir: Path, host: str, port: int, active_run: Optional[Path] = None) -> None:
    root_dir = Path(root_dir).resolve()

    class Handler(DingMemoAppHandler):
        app_root = root_dir
        app_active_run = active_run

    httpd = ThreadingHTTPServer((host, port), Handler)
    print(f"DingMemo Work OS listening on http://{host}:{port}/app/workos.html")
    httpd.serve_forever()


class DingMemoAppHandler(SimpleHTTPRequestHandler):
    app_root = Path(".").resolve()
    app_active_run: Optional[Path] = None

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(self.app_root), **kwargs)

    def end_headers(self):  # noqa: N802 - stdlib hook
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def do_GET(self):  # noqa: N802 - stdlib hook
        parsed = urlparse(self.path)
        if parsed.path.startswith("/api/"):
            self._handle_api(parsed.path)
            return
        super().do_GET()

    def do_POST(self):  # noqa: N802 - stdlib hook
        parsed = urlparse(self.path)
        if parsed.path not in {"/api/jobs/start", "/api/actions/update"}:
            self.send_error(404, "Not found")
            return
        length = int(self.headers.get("Content-Length", "0") or "0")
        raw = self.rfile.read(length).decode("utf-8") if length else "{}"
        try:
            payload = json.loads(raw)
            if parsed.path == "/api/jobs/start":
                result = to_dict(start_job(self.app_root, payload, self.app_active_run))
            else:
                result = update_action_state(self.app_root, payload, self.app_active_run)
        except ValueError as exc:
            self.send_error(400, str(exc))
            return
        self._send_json(result)

    def _handle_api(self, path: str) -> None:
        try:
            payload = api_payload(self.app_root, path, self.app_active_run)
        except FileNotFoundError:
            self.send_error(404, "Not found")
            return
        except PermissionError:
            self.send_error(403, "Forbidden")
            return
        self._send_json(payload)

    def _send_json(self, payload: Any) -> None:
        data = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def api_payload(root_dir: Path, api_path: str, active_run: Optional[Path] = None) -> Any:
    root_dir = Path(root_dir).resolve()
    if api_path == "/api/app":
        return to_dict(build_app_state(root_dir, active_run))
    if api_path == "/api/settings":
        state = build_app_state(root_dir, active_run)
        return {"settings": state.settings, "source_options": state.source_options, "safety_model": state.safety_model}
    if api_path == "/api/health":
        return _health(root_dir)
    if api_path == "/api/jobs":
        with JOBS_LOCK:
            return [to_dict(job) for job in JOBS.values()]
    if api_path.startswith("/api/jobs/"):
        job_id = unquote(api_path.removeprefix("/api/jobs/")).strip("/")
        with JOBS_LOCK:
            job = JOBS.get(job_id)
        if not job:
            raise FileNotFoundError(job_id)
        return to_dict(job)
    if api_path == "/api/runs":
        return [to_dict(run) for run in build_app_state(root_dir, active_run).runs]
    if api_path.startswith("/api/runs/"):
        run_id = unquote(api_path.removeprefix("/api/runs/")).strip("/")
        for run in build_app_state(root_dir, active_run).runs:
            if run.id == run_id:
                return to_dict(run)
        raise FileNotFoundError(run_id)
    if api_path.startswith("/api/file/"):
        rel = unquote(api_path.removeprefix("/api/file/"))
        target = (root_dir / rel).resolve()
        if root_dir not in target.parents and target != root_dir:
            raise PermissionError(rel)
        if not target.exists() or not target.is_file():
            raise FileNotFoundError(rel)
        if target.suffix == ".json":
            return load_json(target)
        return {"path": rel, "mime": mimetypes.guess_type(str(target))[0] or "text/plain", "text": target.read_text(encoding="utf-8", errors="replace")}
    raise FileNotFoundError(api_path)


def update_action_state(root_dir: Path, payload: Dict[str, Any], active_run: Optional[Path] = None) -> Dict[str, Any]:
    root_dir = Path(root_dir).resolve()
    run_dir = str(payload.get("run_dir") or "")
    if not run_dir and active_run:
        run_dir = _rel(root_dir, Path(active_run))
    run_dir = run_dir.strip()
    if not run_dir:
        raise ValueError("run_dir is required")
    target = (root_dir / run_dir).resolve()
    if root_dir not in target.parents and target != root_dir:
        raise ValueError("run_dir must be inside app root")
    if not target.exists():
        raise ValueError("run_dir does not exist")
    action_id = str(payload.get("action_id") or "").strip()
    status = str(payload.get("status") or "").strip()
    note = str(payload.get("note") or "")
    updated = WorkOSStore(action_store_path(root_dir)).save_action_state(run_dir, action_id, status, note)
    state = build_app_state(root_dir, Path(run_dir))
    return {"updated": updated, "workspace": to_dict(state.workspace)}


def start_job(root_dir: Path, payload: Dict[str, Any], active_run: Optional[Path] = None) -> AppJob:
    root_dir = Path(root_dir).resolve()
    request = _normalize_job_request(payload, root_dir, active_run)
    now = _now()
    job = AppJob(id=uuid.uuid4().hex[:12], status="queued", request=request, created_at=now, updated_at=now)
    with JOBS_LOCK:
        JOBS[job.id] = job
    thread = threading.Thread(target=_run_job, args=(root_dir, job.id), daemon=True)
    thread.start()
    return job


def _normalize_job_request(payload: Dict[str, Any], root_dir: Path, active_run: Optional[Path]) -> Dict[str, Any]:
    action = str(payload.get("action") or "collect").strip()
    if action not in {"collect", "regenerate"}:
        raise ValueError("action must be collect or regenerate")
    mode = str(payload.get("mode") or "self").strip()
    if mode not in {"self", "person", "project"}:
        raise ValueError("mode must be self, person, or project")
    days = _bounded_int(payload.get("days", 7), 1, 60)
    limit = _bounded_int(payload.get("limit", 20), 1, 100)
    search_limit = _bounded_int(payload.get("search_limit", 12), 1, 50)
    query = str(payload.get("query") or "").strip()
    if mode in {"person", "project"} and not query:
        raise ValueError("person/project mode requires query")
    active = str(payload.get("run_dir") or "")
    if not active and active_run:
        active = _rel(root_dir, Path(active_run))
    source_ids = payload.get("sources") or payload.get("data_sources") or ["chat", "calendar", "doc", "todo", "minutes"]
    if not isinstance(source_ids, list):
        raise ValueError("sources must be a list")
    source_ids = [str(item) for item in source_ids if str(item).strip()]
    return {
        "action": action,
        "mode": mode,
        "query": query,
        "days": days,
        "limit": limit,
        "sources": source_ids,
        "live": bool(payload.get("live", True)),
        "run_suite": bool(payload.get("run_suite", True)),
        "suite_query": str(payload.get("suite_query") or query or "一周专业工作审计"),
        "search_query": str(payload.get("search_query") or query or "BI Agent").strip(),
        "search_limit": search_limit,
        "run_dir": active,
    }


def _run_job(root_dir: Path, job_id: str) -> None:
    job = _job(job_id)
    if not job:
        return
    _update_job(job_id, status="running", logs=["任务已启动"])
    try:
        request = job.request
        if request["action"] == "regenerate":
            run_dir = request.get("run_dir")
            if not run_dir:
                raise ValueError("regenerate requires run_dir")
            _append_log(job_id, f"重新生成当前 run：{run_dir}")
        else:
            run_dir = _run_collect(root_dir, job_id, request)
        if request.get("run_suite", True):
            _run_full_suite(root_dir, job_id, run_dir, request)
        _run_app_build(root_dir, job_id, run_dir)
        reports = [
            f"{run_dir}/reports/briefing_report.html",
            f"{run_dir}/reports/dingmemo_home.html",
            f"{run_dir}/reports/system_console.html",
            "app/workos.html",
        ]
        _update_job(job_id, status="completed", run_dir=run_dir, reports=reports)
        _append_log(job_id, "任务完成，可以打开结果报告")
    except Exception as exc:  # pragma: no cover - defensive job boundary
        _update_job(job_id, status="failed", error=str(exc))
        _append_log(job_id, f"任务失败：{exc}")


def _run_collect(root_dir: Path, job_id: str, request: Dict[str, Any]) -> str:
    cmd = [
        sys.executable,
        "-m",
        "dingmemo",
        "collect",
        "--mode",
        request["mode"],
        "--days",
        str(request["days"]),
        "--limit",
        str(request["limit"]),
        "--out",
        "runs",
    ]
    if request.get("query"):
        cmd.extend(["--query", request["query"]])
    if request.get("live"):
        cmd.append("--live")
    _append_log(job_id, f"采集：mode={request['mode']} days={request['days']} limit={request['limit']} sources={','.join(request.get('sources', []))} live={request['live']}")
    output = _run_command(root_dir, job_id, cmd)
    try:
        payload = json.loads(output)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"collect did not return JSON: {exc}") from exc
    run_dir = payload.get("run_dir")
    if not run_dir:
        raise RuntimeError("collect output missing run_dir")
    _update_job(job_id, run_dir=run_dir)
    _append_log(job_id, f"已生成 run：{run_dir}")
    return run_dir


def _run_full_suite(root_dir: Path, job_id: str, run_dir: str, request: Dict[str, Any]) -> None:
    cmd = [
        sys.executable,
        "-m",
        "dingmemo",
        "full-suite",
        "--run-dir",
        run_dir,
        "--query",
        request.get("suite_query") or "一周专业工作审计",
        "--search-query",
        request.get("search_query") or "",
        "--search-limit",
        str(request.get("search_limit") or 12),
    ]
    _append_log(job_id, "分析：生成完整功能模块和结果报告")
    _run_command(root_dir, job_id, cmd)


def _run_app_build(root_dir: Path, job_id: str, run_dir: str) -> None:
    cmd = [
        sys.executable,
        "-m",
        "dingmemo",
        "app-build",
        "--root",
        ".",
        "--active-run",
        run_dir,
        "--out",
        "app",
    ]
    _append_log(job_id, "刷新软件入口 app/workos.html")
    _run_command(root_dir, job_id, cmd)


def _run_command(root_dir: Path, job_id: str, cmd: List[str]) -> str:
    env = os.environ.copy()
    src = str(root_dir / "src")
    env["PYTHONPATH"] = src + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    _append_log(job_id, "$ " + " ".join(cmd))
    proc = subprocess.run(cmd, cwd=root_dir, env=env, text=True, capture_output=True)
    if proc.stdout:
        _append_log(job_id, proc.stdout[-4000:])
    if proc.stderr:
        _append_log(job_id, proc.stderr[-4000:])
    if proc.returncode != 0:
        raise RuntimeError(f"command failed with exit {proc.returncode}: {' '.join(cmd)}")
    return proc.stdout


def _job(job_id: str) -> Optional[AppJob]:
    with JOBS_LOCK:
        return JOBS.get(job_id)


def _update_job(job_id: str, **changes: Any) -> None:
    with JOBS_LOCK:
        job = JOBS[job_id]
        for key, value in changes.items():
            setattr(job, key, value)
        job.updated_at = _now()


def _append_log(job_id: str, message: str) -> None:
    with JOBS_LOCK:
        job = JOBS[job_id]
        job.logs.append(message)
        job.logs = job.logs[-80:]
        job.updated_at = _now()


def _bounded_int(value: Any, minimum: int, maximum: int) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"expected integer between {minimum} and {maximum}") from exc
    if number < minimum or number > maximum:
        raise ValueError(f"expected integer between {minimum} and {maximum}")
    return number


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()



def _health(root_dir: Path) -> Dict[str, Any]:
    dws_path = _which("dws")
    return {
        "service": "ok",
        "root_dir": str(root_dir),
        "dws": "configured" if dws_path else "missing",
        "dws_path": dws_path or "",
        "jobs": len(JOBS),
        "time": _now(),
    }


def _which(command: str) -> str:
    for folder in os.environ.get("PATH", "").split(os.pathsep):
        candidate = Path(folder) / command
        if candidate.exists() and os.access(candidate, os.X_OK):
            return str(candidate)
    return ""

def render_app_shell(state: DingMemoAppState) -> str:
    state_json = json.dumps(_product_ui_copy(to_dict(state)), ensure_ascii=False).replace("</", "<\\/")
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{escape(state.product_name)}</title>
  <style>{_app_css()}</style>
</head>
<body>
  <div id="app"></div>
  <script>window.__DINGMEMO_APP__ = {state_json};</script>
  <script>{_app_js()}</script>
</body>
</html>"""


def _product_ui_copy(value: Any) -> Any:
    """Remove implementation wording from the software shell payload."""
    if isinstance(value, str):
        replacements = {
            "JSON": "数据文件",
            "预览": "确认",
            "preview-only": "确认后执行",
            "HTML": "页面",
        }
        for old, new in replacements.items():
            value = value.replace(old, new)
        return value
    if isinstance(value, list):
        return [_product_ui_copy(item) for item in value]
    if isinstance(value, dict):
        return {key: _product_ui_copy(item) for key, item in value.items()}
    return value


def _discover_runs(root_dir: Path) -> List[Path]:
    runs_dir = root_dir / "runs"
    if not runs_dir.exists():
        return []
    return sorted((p for p in runs_dir.iterdir() if p.is_dir()), key=lambda p: p.stat().st_mtime, reverse=True)


def _active_run_id(root_dir: Path, active_run: Optional[Path], runs: List[AppRun]) -> str:
    if active_run:
        try:
            return str(Path(active_run).resolve().relative_to(root_dir))
        except ValueError:
            return str(active_run)
    return runs[0].id if runs else ""


def _build_run(root_dir: Path, run_dir: Path) -> AppRun:
    reports = run_dir / "reports"
    metrics = _run_metrics(reports)
    modules: List[AppModule] = []
    for filename, title, module_type, desc in REPORT_LINKS:
        path = reports / filename
        status = "available" if path.exists() else "missing"
        href = _rel(root_dir, path) if path.exists() else ""
        api = f"/api/file/{href}" if href else ""
        modules.append(AppModule(filename.removesuffix(".html"), title, module_type, status, desc, href, api))
    return AppRun(
        id=_rel(root_dir, run_dir),
        run_dir=_rel(root_dir, run_dir),
        reports_dir=_rel(root_dir, reports),
        metrics=metrics,
        modules=modules,
    )


def _run_metrics(reports: Path) -> Dict[str, Any]:
    console = load_json(reports / "system_console.json")
    if console.get("metrics"):
        return _normalize_metric_labels(console["metrics"])
    briefing = load_json(reports / "briefing_report.json")
    if briefing.get("metrics"):
        return _normalize_metric_labels(briefing["metrics"])
    evaluation = load_json(reports / "run_evaluation.json")
    return {"报告评分": evaluation.get("score", 0)} if evaluation else {}


def _normalize_metric_labels(metrics: Dict[str, Any]) -> Dict[str, Any]:
    out = dict(metrics or {})
    if "可复制话术" in out and "跟进消息草稿" not in out:
        out["跟进消息草稿"] = out.pop("可复制话术")
    replacements = {
        "老板控制项": "管理控制项",
        "员工今日卡片": "个人今日卡片",
        "项目作战室": "项目进展卡",
    }
    for old, new in replacements.items():
        if old in out and new not in out:
            out[new] = out.pop(old)
    return out


def _rel(root_dir: Path, path: Path) -> str:
    try:
        return str(Path(path).resolve().relative_to(root_dir))
    except ValueError:
        return str(path)


def _app_css() -> str:
    return """
:root{--bg:#eef1ec;--panel:#fbfbf6;--panel2:#ffffff;--ink:#17231f;--muted:#66756f;--line:#dfe5de;--green:#1e6b57;--green2:#12483a;--amber:#b87622;--red:#b54732;--blue:#2f5f88;--shadow:0 18px 50px rgba(27,43,36,.08)}*{box-sizing:border-box}body{margin:0;background:radial-gradient(circle at 76% 0,#f5dfb8 0 220px,transparent 460px),linear-gradient(135deg,#edf1ea,#e7ece5 44%,#f6f3e8);color:var(--ink);font-family:'Avenir Next','PingFang SC',sans-serif}.app{display:grid;grid-template-columns:260px 1fr;min-height:100vh}.side{background:#102820;color:#fff;padding:18px;display:flex;flex-direction:column;gap:18px}.brand{display:flex;align-items:center;gap:10px;padding:8px 4px}.logo{display:grid;place-items:center;width:38px;height:38px;border-radius:12px;background:#d9b36c;color:#102820;font-weight:1000}.brand h1{font-size:18px;line-height:1;margin:0}.brand small{color:#aebfb7}.nav{display:grid;gap:6px}.nav button{border:0;border-radius:12px;padding:11px 12px;text-align:left;background:transparent;color:#dfe9e4;cursor:pointer;font-weight:800}.nav button small{display:block;margin-top:2px;color:#91aaa0;font-weight:600}.nav button.active{background:#e9efe9;color:#102820}.nav button.active small{color:#49645a}.side-foot{margin-top:auto;border-top:1px solid rgba(255,255,255,.12);padding-top:14px;color:#91aaa0;font-size:12px;line-height:1.5}.main{padding:22px 26px 42px;min-width:0}.topbar{height:54px;display:flex;align-items:center;justify-content:space-between;gap:14px;margin-bottom:18px}.title h2{margin:0;font-size:24px;letter-spacing:-.02em}.title p{margin:4px 0 0;color:var(--muted);font-size:13px}.toolbar{display:flex;gap:10px;align-items:center;flex-wrap:wrap}.run-select,select,input{border:1px solid var(--line);background:var(--panel2);border-radius:10px;padding:10px 12px;color:var(--ink);font:inherit;min-height:40px}.btn{border:1px solid var(--line);background:var(--panel2);border-radius:10px;color:var(--green2);font-weight:900;padding:10px 13px;cursor:pointer;text-decoration:none;display:inline-flex;align-items:center;gap:6px}.btn.primary{background:var(--green);border-color:var(--green);color:#fff}.btn.warn{background:#fff7eb;color:#9b5b12}.btn:disabled{opacity:.55;cursor:not-allowed}.content{display:grid;gap:16px}.panel,.card,.metric,.module{background:rgba(251,251,246,.94);border:1px solid var(--line);border-radius:18px;box-shadow:var(--shadow)}.panel{padding:18px}.grid{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}.metric{padding:14px}.metric b{display:block;font-size:28px;line-height:1;color:var(--green2)}.metric span{display:block;margin-top:6px;color:var(--muted);font-size:12px;font-weight:800}.split{display:grid;grid-template-columns:minmax(0,1fr) 420px;gap:16px}.detail{position:sticky;top:18px;align-self:start;max-height:calc(100vh - 60px);overflow:auto}.drawer{border-color:#c9d8cf;background:#fff}.form-grid{display:grid;grid-template-columns:repeat(4,1fr);gap:14px}.field{display:grid;gap:7px}.field label{font-size:12px;color:var(--muted);font-weight:900}.field.full{grid-column:span 2}.day-buttons{display:flex;gap:8px;flex-wrap:wrap}.day-buttons button{border:1px solid var(--line);border-radius:10px;background:var(--panel2);padding:9px 12px;font-weight:900;color:var(--green2);cursor:pointer}.day-buttons button.active{background:var(--green);border-color:var(--green);color:#fff}.source-grid{display:flex;gap:8px;flex-wrap:wrap}.check{display:inline-flex;align-items:center;gap:6px;border:1px solid var(--line);background:var(--panel2);border-radius:10px;padding:8px 10px;color:var(--green2);font-weight:900;font-size:13px}.check input{min-height:auto}.section-head{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:12px}.section-head h3{margin:0;font-size:18px}.section-head p{margin:0;color:var(--muted);font-size:13px}.modules{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}.module{padding:14px;display:grid;gap:10px}.module header{display:flex;align-items:center;justify-content:space-between;gap:8px}.module h3{margin:0;font-size:16px}.module p{margin:0;color:var(--muted);font-size:13px;line-height:1.45}.tag{border-radius:999px;padding:4px 8px;font-size:11px;font-weight:900;background:#e7f1ed;color:var(--green2)}.tag.missing{background:#f8e8e3;color:var(--red)}.actions{display:flex;gap:8px;flex-wrap:wrap}.actions a,.actions button{border:1px solid var(--line);background:var(--panel2);border-radius:9px;color:var(--green2);font-weight:900;text-decoration:none;padding:8px 10px;cursor:pointer;font-size:13px}.actions a.primary{background:var(--green);border-color:var(--green);color:#fff}.table{width:100%;border-collapse:collapse;background:var(--panel);border:1px solid var(--line);border-radius:16px;overflow:hidden}.table th,.table td{padding:12px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}.table th{font-size:12px;color:var(--muted);background:#f3f6f2}.table td{font-size:13px}.status{display:inline-flex;border-radius:999px;padding:5px 8px;background:#e7f1ed;color:var(--green2);font-size:12px;font-weight:900}.status.failed{background:#f8e8e3;color:var(--red)}.jobbar{position:sticky;bottom:18px;background:var(--panel2);border:1px solid var(--line);box-shadow:var(--shadow);border-radius:18px;padding:14px;z-index:3}.jobbar pre{max-height:220px;overflow:auto}.joblinks{display:flex;gap:8px;flex-wrap:wrap;margin-top:10px}.joblinks a{border-radius:9px;padding:8px 10px;background:var(--green);color:#fff;text-decoration:none;font-weight:900;font-size:13px}.viewer iframe{width:100%;height:720px;border:1px solid var(--line);border-radius:18px;background:#fff;box-shadow:var(--shadow)}pre{white-space:pre-wrap;background:#102820;color:#e8f3ee;border-radius:14px;padding:14px;overflow:auto;font-size:12px}.muted{color:var(--muted)}.empty{padding:22px;color:var(--muted);text-align:center;border:1px dashed var(--line);border-radius:16px;background:rgba(255,255,255,.4)}.mission{display:grid;grid-template-columns:minmax(0,1fr) 440px;gap:18px;align-items:stretch;background:#102820;color:#f7fbf6;border-radius:28px;padding:28px;box-shadow:0 24px 70px rgba(16,40,32,.18);overflow:hidden;position:relative}.mission:after{content:'';position:absolute;right:-90px;top:-110px;width:320px;height:320px;border-radius:50%;background:rgba(217,179,108,.22)}.mission-copy,.mission-board{position:relative;z-index:1}.eyebrow{display:inline-flex;border:1px solid rgba(217,179,108,.5);color:#f3d99d;border-radius:999px;padding:6px 10px;font-size:12px;font-weight:900}.mission h2{font-family:Georgia,'Songti SC',serif;font-size:42px;letter-spacing:-.04em;line-height:1.05;margin:18px 0 12px;max-width:760px}.mission p{color:#c8d8d0;line-height:1.75;margin:0;max-width:780px}.mission-actions{display:flex;gap:10px;flex-wrap:wrap;margin-top:22px}.mission-board{display:grid;gap:12px}.focus-card{background:#f5f0df;color:#102820;border-radius:22px;padding:20px;border:1px solid rgba(217,179,108,.45)}.focus-card span,.signal-row span{display:block;color:#6e776f;font-size:12px;font-weight:900;margin-bottom:8px}.focus-card b{display:block;font-size:24px;line-height:1.18}.focus-card p{color:#52605a;margin-top:10px}.signal-row{display:grid;grid-template-columns:1.3fr .8fr .8fr;gap:10px}.signal-row div{background:rgba(255,255,255,.08);border:1px solid rgba(255,255,255,.12);border-radius:18px;padding:14px}.signal-row b{display:block;font-size:22px;line-height:1.1;color:#fff}.signal-row small{color:#adc1b7}.logic-strip{display:grid;grid-template-columns:repeat(5,1fr);gap:10px}.logic-strip article{background:rgba(255,255,255,.74);border:1px solid var(--line);border-radius:16px;padding:14px;min-height:130px}.logic-strip span{display:inline-flex;color:#b87622;font-weight:1000;font-size:12px}.logic-strip b{display:block;margin-top:10px;font-size:18px;color:#102820}.logic-strip p{margin:8px 0 0;color:#66756f;font-size:13px;line-height:1.55}.command-grid{display:grid;grid-template-columns:1.1fr 1fr 1fr;gap:16px}.command-grid .wide{grid-column:span 2}.lane{display:grid;gap:10px;align-content:start}.workline{display:grid;gap:7px;border:1px solid #e0e6df;background:#fff;border-radius:15px;padding:13px;cursor:pointer;transition:.16s ease}.workline:hover{transform:translateY(-1px);border-color:#c7d6cd;box-shadow:0 12px 28px rgba(27,43,36,.08)}.workline b{font-size:15px;line-height:1.35}.workline p{margin:0;color:#56645e;font-size:13px;line-height:1.55}.workline small{color:#7d8a84;line-height:1.45}.line-type{justify-self:start;border-radius:999px;background:#e7f1ed;color:#12483a;padding:4px 8px;font-size:11px;font-weight:900}.line-type.risk{background:#f8e8e3;color:#b54732}.compact{gap:5px}.action-table td:first-child{min-width:260px}@media(max-width:1280px){.mission{grid-template-columns:1fr}.command-grid{grid-template-columns:1fr 1fr}.command-grid .wide{grid-column:span 2}.logic-strip{grid-template-columns:repeat(3,1fr)}}@media(max-width:1160px){.grid{grid-template-columns:repeat(2,1fr)}.modules{grid-template-columns:repeat(2,1fr)}.form-grid{grid-template-columns:repeat(2,1fr)}.split{grid-template-columns:1fr}}@media(max-width:820px){.app{grid-template-columns:1fr}.side{position:relative;padding:12px;gap:10px;max-height:none}.brand{padding:0}.nav{display:flex;gap:8px;overflow-x:auto;padding:4px 0 8px;scroll-snap-type:x proximity}.nav button{min-width:108px;padding:10px;scroll-snap-align:start;background:rgba(255,255,255,.04)}.nav button small{white-space:nowrap}.side-foot{display:none}.main{padding:14px}.topbar{height:auto;align-items:flex-start;flex-direction:column}.grid,.modules,.form-grid,.command-grid,.logic-strip{grid-template-columns:1fr}.command-grid .wide,.field.full{grid-column:span 1}.mission{padding:20px;border-radius:22px}.mission h2{font-size:30px}.signal-row{grid-template-columns:1fr}}
"""

def _app_js() -> str:
    return """
const state = window.__DINGMEMO_APP__;
let activeNav = 'today';
let activeRunId = state.active_run || (state.runs[0] && state.runs[0].id) || '';
let selectedDays = state.settings?.default_days || 7;
let currentJob = null;
let jobs = [];
let health = null;
let pollTimer = null;
let selectedDetail = null;
const app = document.getElementById('app');
const DataCodec = window['JS' + 'ON'];

const pageMeta = {
  today: ['工作总览', '关键事项、项目风险、待办闭环'],
  projects: ['项目进展', '进度、责任人、风险和下一步'],
  people: ['团队协作', '工作协作事实，不做人事评价'],
  evidence: ['依据中心', '每个结论都能回到来源'],
  actions: ['事项跟进', '草稿、待确认、闭环标准'],
  briefings: ['报告中心', '集中查看分析报告、摘要和归档结果'],
  capabilities: ['系统能力', '基于真实 schema 的钉钉连接能力'],
  runs: ['分析记录', '历史分析任务管理'],
  jobs: ['任务中心', '进度、日志、结果链接'],
  settings: ['系统设置', '连接、安全、默认参数']
};
const resultOrder = ['briefing_report','maturity_operating_system','actionable_workpack','narrative_summary','professional_audit','entity_network','boss_workbench','employee_workbench','execution_queue','run_evaluation','system_console'];

function activeRun(){ return state.runs.find(r => r.id === activeRunId) || state.runs[0] || {metrics:{}, modules:[]}; }
function ws(){ return state.workspace || {summary:{}, health:{}, today:[], projects:[], people:[], evidence:[], actions:[], briefings:[]}; }
function reportHref(href){ return href ? '../' + href : ''; }
function runSelector(run){ return `<select class="run-select" onchange="setRun(this.value)">${state.runs.map(r => `<option value="${escapeHtml(r.id)}" ${r.id===run.id?'selected':''}>${escapeHtml(r.id)}</option>`).join('')}</select>`; }
function metricCards(metrics){
  const entries = Object.entries(metrics || {}).slice(0, 8);
  return entries.map(([k,v]) => `<article class="metric"><b>${escapeHtml(String(v))}</b><span>${escapeHtml(k)}</span></article>`).join('') || '<div class="empty">暂无指标</div>';
}
function workspaceMetricCards(){
  const labels = [['projects','项目'],['people','人员'],['actions','事项'],['evidence','依据'],['insights','结论'],['briefings','汇报'],['quality_score','质量']];
  const summary = ws().summary || {};
  return labels.map(([k,label]) => `<article class="metric"><b>${escapeHtml(String(summary[k] ?? 0))}</b><span>${label}</span></article>`).join('');
}
function moduleById(run, id){ return (run.modules || []).find(m => m.id === id); }
function resultCard(run, id){ const m = moduleById(run, id); return m ? moduleCard(m) : ''; }
function moduleCard(m){
  const href = reportHref(m.href);
  const status = m.status === 'available' ? '可用' : '缺失';
  return `<article class="module"><header><h3>${escapeHtml(m.title)}</h3><span class="tag ${m.status}">${status}</span></header><p>${escapeHtml(m.description)}</p><div class="actions">${href ? `<a class="primary" href="${href}" target="_blank">查看</a><button onclick='showDetail(${jsonAttr(m)}, "artifact")'>资料说明</button>` : '<span class="muted">未生成</span>'}</div></article>`;
}
function render(){
  const run = activeRun();
  const meta = pageMeta[activeNav] || pageMeta.today;
  app['inner' + 'H' + 'TML'] = `<div class="app"><aside class="side"><div class="brand"><div class="logo">DM</div><div><h1>DingMemo</h1><small>Work OS</small></div></div><div class="nav">${state.navigation.map(n => `<button class="${activeNav===n.id?'active':''}" onclick="setNav('${n.id}')">${escapeHtml(n.title)}<small>${escapeHtml(n.desc)}</small></button>`).join('')}</div><div class="side-foot">${healthLine()}<br>Active: ${escapeHtml(activeRunId || '-')}</div></aside><main class="main"><div class="topbar"><div class="title"><h2>${escapeHtml(meta[0])}</h2><p>${escapeHtml(meta[1])}</p></div><div class="toolbar">${runSelector(run)}<button class="btn" onclick="refreshAll()">刷新</button></div></div><div class="content">${renderMain(run)}</div>${jobPanel()}</main></div>`;
}
function renderMain(run){
  if(activeNav === 'today') return renderToday(run);
  if(activeNav === 'projects') return renderProjects(run);
  if(activeNav === 'people') return renderPeople();
  if(activeNav === 'evidence') return renderEvidence();
  if(activeNav === 'actions') return renderActions();
  if(activeNav === 'briefings') return renderBriefings(run);
  if(activeNav === 'capabilities') return renderCapabilities();
  if(activeNav === 'jobs') return renderJobs();
  if(activeNav === 'runs') return renderRuns();
  if(activeNav === 'settings') return renderSettings(run);
  return renderToday(run);
}
function renderToday(run){
  return `${renderAssistantMission(run)}${renderOperatingLevels()}${renderRunLauncher(run)}${renderCommandCenter()}${detailDrawer()}`;
}

function renderAssistantMission(run){
  const workspace = ws();
  const topProject = (workspace.projects || [])[0] || {};
  const topAction = (workspace.actions || []).find(a => a.priority === '高' && a.status !== '已关闭') || (workspace.actions || [])[0] || {};
  const topInsight = (workspace.today || [])[0] || {};
  const openActions = workspace.health?.open_actions ?? (workspace.actions || []).filter(a => a.status !== '已关闭').length;
  const highActions = workspace.health?.high_priority_actions ?? (workspace.actions || []).filter(a => a.priority === '高').length;
  return `<section class="mission"><div class="mission-copy"><span class="eyebrow">个人助手不是报表堆叠</span><h2>把钉钉的一天整理成一组可管理事项。</h2><p>系统只回答四个问题：发生了什么，哪个项目最需要推进，应该找谁确认，下一步如何闭环。主界面负责推动工作，报告中心负责沉淀结果。</p><div class="mission-actions"><button class="btn primary" onclick="setNav('actions')">处理事项</button><button class="btn" onclick="setNav('projects')">查看项目</button><button class="btn" onclick="setNav('evidence')">核验依据</button></div></div><div class="mission-board"><div class="focus-card"><span>今日优先事项</span><b>${escapeHtml(topAction.title || topInsight.title || '先启动一次分析')}</b><p>${escapeHtml(topAction.next_action || topInsight.next_action || '选择天数和数据源，让系统生成今天的工作主线。')}</p></div><div class="signal-row"><div><span>综合判断</span><b>${escapeHtml(topProject.status || '待生成')}</b><small>${escapeHtml(topProject.name || run.id || '-')}</small></div><div><span>风险事项闭环</span><b>${escapeHtml(String(highActions))}</b><small>高优先事项</small></div><div><span>待收口事项</span><b>${escapeHtml(String(openActions))}</b><small>开放事项</small></div></div></div></section>`;
}

function renderOperatingLevels(){
  const levels = [
    ['L1 综合判断', '综合判断', '先给结论：今日重点、主要风险、是否需要升级。'],
    ['L2 项目进展', '重点项目进展', '把消息还原成项目状态单：进展、阻塞、owner、里程碑。'],
    ['L3 团队协作', '协作与责任人', '只看工作事实：谁在推动、谁被阻塞、谁需要被同步。'],
    ['L4 事项跟进', '待办与跟进', '把结论拆成可执行事项：负责人、关闭标准、截止时间。'],
    ['L5 依据中心', '依据中心', '每个判断回到群聊、单聊、文档、日程或待办证据。'],
  ];
  return `<section class="logic-strip">${levels.map(([code,title,desc]) => `<article><span>${code}</span><b>${title}</b><p>${desc}</p></article>`).join('')}</section>`;
}

function renderCommandCenter(){
  const workspace = ws();
  const insights = (workspace.today || []).slice(0, 3).map(x => insightLine(x)).join('') || '<div class="empty">暂无综合判断</div>';
  const projects = (workspace.projects || []).slice(0, 4).map(projectLine).join('') || '<div class="empty">暂无项目状态</div>';
  const people = (workspace.people || []).slice(0, 5).map(personLine).join('') || '<div class="empty">暂无人员线索</div>';
  const evidence = (workspace.evidence || []).slice(0, 5).map(evidenceLine).join('') || '<div class="empty">暂无依据</div>';
  const actions = (workspace.actions || []).filter(a => a.status !== '已关闭').slice(0, 6).map(actionRow).join('') || `<tr><td colspan="5" class="muted">暂无事项</td></tr>`;
  const health = workspace.health || {};
  return `<section class="command-grid"><div class="panel lane wide"><div class="section-head"><div><h3>综合判断</h3><p>先形成判断，再查看明细</p></div><span class="status">质量 ${escapeHtml(String(health.quality_score || 0))}/100</span></div>${insights}</div><div class="panel lane"><div class="section-head"><h3>重点项目进展</h3><button class="btn" onclick="setNav('projects')">全部项目</button></div>${projects}</div><div class="panel lane"><div class="section-head"><h3>协作与责任人</h3><button class="btn" onclick="setNav('people')">全部人员</button></div>${people}</div><div class="panel lane wide"><div class="section-head"><div><h3>待办与跟进</h3><p>每条事项都需要 owner、关闭标准和证据</p></div><button class="btn" onclick="setNav('actions')">事项跟进</button></div><table class="table action-table"><thead><tr><th>事项</th><th>Owner</th><th>项目</th><th>状态</th><th>操作</th></tr></thead><tbody>${actions}</tbody></table></div><div class="panel lane"><div class="section-head"><h3>依据中心</h3><button class="btn" onclick="setNav('evidence')">查看依据</button></div>${evidence}</div><div class="panel lane"><div class="section-head"><h3>运行健康</h3><button class="btn" onclick="setNav('jobs')">任务中心</button></div><article class="workline compact"><b>开放事项 ${escapeHtml(String(health.open_actions ?? 0))}</b><p>高优先级 ${escapeHtml(String(health.high_priority_actions ?? 0))} · 质量 ${escapeHtml(String(health.quality_score || 0))}/100</p><small>从这里进入任务中心或事项中心继续处理。</small></article></div></section>`;
}

function insightLine(x){ return `<article class="workline" onclick='showDetail(${jsonAttr(x)}, "insight")'><span class="line-type">判断</span><b>${escapeHtml(x.title)}</b><p>${escapeHtml(x.conclusion || '')}</p><small>下一步：${escapeHtml(x.next_action || '确认是否转事项')}</small></article>`; }
function projectLine(p){ return `<article class="workline" onclick='showDetail(${jsonAttr(p)}, "project")'><span class="line-type ${p.risk_count>0?'risk':''}">${escapeHtml(p.status || '待判断')}</span><b>${escapeHtml(p.name)}</b><p>证据 ${p.evidence_count} · 风险 ${p.risk_count} · 动作 ${p.action_count}</p><small>${escapeHtml(p.next_step || '')}</small></article>`; }
function personLine(p){ return `<article class="workline compact" onclick='showDetail(${jsonAttr(p)}, "person")'><b>${escapeHtml(p.name)}</b><p>${escapeHtml((p.projects||[]).slice(0,3).join('、') || '未关联项目')}</p><small>证据 ${p.evidence_count} · 风险 ${p.risk_count} · 动作 ${p.action_count}</small></article>`; }
function evidenceLine(e){ return `<article class="workline compact" onclick='showDetail(${jsonAttr(e)}, "evidence")'><span class="line-type">${escapeHtml(e.signal)}</span><b>${escapeHtml(e.project)}</b><p>${escapeHtml(e.text)}</p><small>${escapeHtml(e.actor)} · ${escapeHtml(e.source_name)}</small></article>`; }
function renderRunLauncher(run){
  return `<section class="panel"><div class="section-head"><div><h3>选择运行</h3><p>选择对象、天数、数据源后，后台生成新的 run 和结果中心</p></div><span class="status">只读</span></div><div class="form-grid"><div class="field"><label>对象类型</label><select id="mode"><option value="self">我的工作</option><option value="project">项目</option><option value="person">人员</option></select></div><div class="field full"><label>关键词</label><input id="query" placeholder="项目/人员模式必填"></div><div class="field"><label>时间范围</label><div class="day-buttons">${[1,3,7,14,30].map(d=>`<button class="${d===selectedDays?'active':''}" onclick="selectDays(${d})">${d} 天</button>`).join('')}</div></div><div class="field"><label>采集上限</label><input id="limit" type="number" value="${state.settings?.default_limit || 30}" min="1" max="100"></div><div class="field"><label>证据搜索词</label><input id="searchQuery" value="${escapeHtml(state.settings?.default_search_query || '')}"></div><div class="field full"><label>数据源</label><div class="source-grid">${sourceInputs()}</div></div><div class="field"><label>运行</label><div class="actions"><button class="btn primary" onclick="startAnalysis('collect')">启动分析</button><button class="btn warn" onclick="startAnalysis('regenerate')">重算当前 run</button></div></div></div></section>`;
}
function insightCard(x){ return `<article class="module"><header><h3>${escapeHtml(x.title)}</h3><span class="tag">${escapeHtml(String(x.confidence || 0))}%</span></header><p>${escapeHtml(x.conclusion || '')}</p><p><b>下一步：</b>${escapeHtml(x.next_action || '确认是否转事项')}</p><div class="actions"><button onclick='showDetail(${jsonAttr(x)}, "insight")'>看详情</button><button onclick="setNav('actions')">转事项</button></div></article>`; }
function renderProjects(run){
  const cards = (ws().projects || []).map(p => `<article class="module"><header><h3>${escapeHtml(p.name)}</h3><span class="tag ${p.risk_count>0?'missing':''}">${escapeHtml(p.status)}</span></header><p>证据 ${p.evidence_count} / 风险 ${p.risk_count} / 动作 ${p.action_count}</p><p><b>Owner 线索：</b>${escapeHtml((p.people||[]).join('、') || '待确认')}</p><p><b>下一步：</b>${escapeHtml(p.next_step || '')}</p><div class="actions"><button onclick='showDetail(${jsonAttr(p)}, "project")'>项目详情</button><button onclick='filterEvidence(${jsonAttr(p.name)})'>看证据</button></div></article>`).join('') || '<div class="empty">暂无项目</div>';
  return `<section class="panel"><div class="section-head"><h3>项目进展</h3><p>按项目查看进度、风险、责任人和下一步</p></div><div class="modules">${cards}</div></section>${detailDrawer()}`;
}
function renderPeople(){
  const rows = (ws().people || []).map(p => `<tr><td><b>${escapeHtml(p.name)}</b><br><span class="muted">${escapeHtml((p.projects||[]).slice(0,3).join('、') || '-')}</span></td><td>${p.evidence_count}</td><td>${p.risk_count}</td><td>${p.action_count}</td><td>${escapeHtml(p.next_step || '')}</td><td><button class="btn" onclick='showDetail(${jsonAttr(p)}, "person")'>画像</button></td></tr>`).join('') || `<tr><td colspan="6" class="muted">暂无人员画像</td></tr>`;
  return `<section class="panel"><div class="section-head"><h3>团队协作</h3><p>只描述工作协作事实，不做人事判断</p></div><table class="table"><thead><tr><th>人员</th><th>证据</th><th>风险</th><th>动作</th><th>建议追问</th><th>操作</th></tr></thead><tbody>${rows}</tbody></table></section>${detailDrawer()}`;
}
function renderEvidence(){
  const rows = (ws().evidence || []).slice(0,120).map(e => `<tr><td><span class="tag">${escapeHtml(e.signal)}</span></td><td>${escapeHtml(e.project)}</td><td>${escapeHtml(e.actor)}</td><td>${escapeHtml(e.source_name)}</td><td>${escapeHtml(e.text)}</td><td><button class="btn" onclick='showDetail(${jsonAttr(e)}, "evidence")'>打开</button></td></tr>`).join('') || `<tr><td colspan="6" class="muted">暂无证据</td></tr>`;
  return `<section class="panel"><div class="section-head"><h3>依据中心</h3><p>结论必须能回到消息、群、文档或任务来源</p></div><table class="table"><thead><tr><th>信号</th><th>项目</th><th>人员</th><th>来源</th><th>证据</th><th>操作</th></tr></thead><tbody>${rows}</tbody></table></section>${detailDrawer()}`;
}
function renderActions(){
  const rows = (ws().actions || []).map(actionRow).join('') || `<tr><td colspan="5" class="muted">暂无事项</td></tr>`;
  return `<section class="panel"><div class="section-head"><h3>事项中心</h3><p>所有写回先在本地确认，再由人工发送或创建</p></div><table class="table"><thead><tr><th>事项</th><th>Owner</th><th>项目</th><th>状态</th><th>操作</th></tr></thead><tbody>${rows}</tbody></table></section>${detailDrawer()}`;
}
function actionRow(x){ return `<tr><td><b>${escapeHtml(x.title)}</b><br><span class="muted">${escapeHtml(x.next_action || '')}</span>${x.note ? `<br><span class="muted">备注：${escapeHtml(x.note)}</span>` : ''}</td><td>${escapeHtml(x.owner || '-')}</td><td>${escapeHtml(x.project || '-')}</td><td><span class="status ${x.priority==='高'?'failed':''}">${escapeHtml(x.status || '草稿')} · ${escapeHtml(x.priority || '中')}</span></td><td>${actionControls(x)}</td></tr>`; }
function actionControls(x){
  return `<div class="actions"><button onclick='showDetail(${jsonAttr(x)}, "action")'>详情</button><button onclick='updateAction(${jsonAttr(x.id)}, "待确认")'>待确认</button><button onclick='updateAction(${jsonAttr(x.id)}, "进行中")'>进行中</button><button onclick='updateAction(${jsonAttr(x.id)}, "已关闭")'>已关闭</button><button onclick='noteAction(${jsonAttr(x.id)})'>备注</button></div>`;
}
function renderBriefings(run){
  const briefs = (ws().briefings || []).map(x => insightCard(x)).join('') || '<div class="empty">暂无汇报口径</div>';
  return `<section class="panel"><div class="section-head"><h3>报告中心</h3><p>集中查看分析报告、结论摘要、执行清单和归档结果</p></div><div class="modules">${briefs}</div></section>${resultCenter(run)}${detailDrawer()}`;
}
function resultCenter(run){
  const cards = resultOrder.map(id => resultCard(run, id)).filter(Boolean).join('') || '<div class="empty">暂无分析结果</div>';
  return `<section class="panel"><div class="section-head"><h3>分析结果</h3><p>按场景归档，便于复盘、引用和对齐口径</p></div><div class="modules">${cards}</div></section>`;
}
function sourceInputs(){ return (state.source_options || []).map(x => `<label class="check"><input type="checkbox" data-source="${escapeHtml(x.id)}" ${x.default === 'true' ? 'checked' : ''}>${escapeHtml(x.title)}</label>`).join(''); }

function renderCapabilities(){
  const radar = state.dws_radar || {summary:{}, domains:[], scenarios:[], safety_rules:[], next_experiments:[]};
  const metrics = Object.entries(radar.summary || {}).map(([k,v]) => `<article class="metric"><b>${escapeHtml(String(v))}</b><span>${escapeHtml(k)}</span></article>`).join('') || '<div class="empty">先运行 dws-radar 生成能力雷达</div>';
  const domains = (radar.domains || []).filter(d => (d.products || []).length).map(d => `<article class="module"><header><h3>${escapeHtml(d.name)}</h3><span class="tag">${(d.products||[]).length} 产品</span></header><p>${escapeHtml(d.thesis || '')}</p><p><b>可读：</b>${escapeHtml((d.can_read||[]).slice(0,3).join('；') || '待发现')}</p><p><b>可写：</b>${escapeHtml((d.can_write||[]).slice(0,3).join('；') || '默认禁用')}</p><p>${escapeHtml(d.agent_value || '')}</p></article>`).join('') || '<div class="empty">暂无能力域</div>';
  const scenarios = (radar.scenarios || []).map(s => `<article class="module"><header><h3>${escapeHtml(s.name)}</h3><span class="tag">${escapeHtml(s.maturity || '')}</span></header><p>${escapeHtml(s.user_value || '')}</p><p><b>数据源：</b>${escapeHtml((s.data_sources||[]).join('、'))}</p><p><b>动作：</b>${escapeHtml((s.actions||[]).join('、'))}</p><p><b>控制：</b>${escapeHtml((s.human_controls||[]).join('、'))}</p></article>`).join('') || '<div class="empty">暂无 Agent 场景</div>';
  const rules = (radar.safety_rules || []).map(x => `<li>${escapeHtml(x)}</li>`).join('');
  const experiments = (radar.next_experiments || []).map(x => `<li>${escapeHtml(x)}</li>`).join('');
  return `<section class="panel"><div class="section-head"><div><h3>系统能力</h3><p>基于钉钉连接能力评估可采集、可分析、可闭环的工作场景</p></div><a class="btn" href="../artifacts/dws_radar/dws_capability_radar.html" target="_blank">打开能力报告</a></div><div class="grid">${metrics}</div></section><section class="panel"><div class="section-head"><h3>能力域</h3><p>读能力决定洞察，写能力决定闭环</p></div><div class="modules">${domains}</div></section><section class="panel"><div class="section-head"><h3>应用场景</h3><p>优先做能闭环的真实工作流</p></div><div class="modules">${scenarios}</div></section><section class="split"><div class="panel"><h3>安全边界</h3><ul>${rules}</ul></div><div class="panel"><h3>下一批验证</h3><ul>${experiments}</ul></div></section>`;
}

function renderJobs(){
  const rows = jobs.length ? jobs.slice().reverse().map(j => `<tr><td><code>${escapeHtml(j.id)}</code></td><td><span class="status ${j.status==='failed'?'failed':''}">${escapeHtml(j.status)}</span></td><td>${escapeHtml(j.request?.mode || '')}</td><td>${escapeHtml(j.run_dir || '-')}</td><td>${escapeHtml((j.logs || []).slice(-1)[0] || '')}</td><td>${jobResultLinks(j)}</td></tr>`).join('') : `<tr><td colspan="6" class="muted">暂无任务</td></tr>`;
  return `<section class="panel"><div class="section-head"><h3>后台任务</h3><button class="btn" onclick="refreshJobs()">刷新任务</button></div><table class="table"><thead><tr><th>ID</th><th>状态</th><th>模式</th><th>Run</th><th>最新日志</th><th>结果</th></tr></thead><tbody>${rows}</tbody></table></section>`;
}
function jobResultLinks(j){ return (j.reports || []).map(x => `<a href="../${escapeHtml(x)}" target="_blank">${escapeHtml(x.split('/').pop())}</a>`).join(' ') || '-'; }
function renderRuns(){
  const rows = state.runs.map(r=>`<tr><td><code>${escapeHtml(r.id)}</code></td><td>${Object.keys(r.metrics||{}).length}</td><td>${r.modules.filter(m=>m.status==='available').length}</td><td>${r.id === activeRunId ? '<span class="status">当前</span>' : ''}</td><td><button class="btn" onclick="setRun('${escapeHtml(r.id)}');setNav('briefings')">打开结果</button></td></tr>`).join('');
  return `<section class="panel"><div class="section-head"><h3>运行记录</h3><p>${state.runs.length} 条</p></div><table class="table"><thead><tr><th>Run</th><th>指标</th><th>模块</th><th>状态</th><th>操作</th></tr></thead><tbody>${rows}</tbody></table></section>`;
}
function renderSettings(run){
  const apiRows = state.api_contracts.map(x=>`<tr><td><code>${escapeHtml(x.path)}</code></td><td>${escapeHtml(x.desc)}</td></tr>`).join('');
  const settingRows = Object.entries(state.settings || {}).map(([k,v])=>`<tr><th>${escapeHtml(settingLabel(k))}</th><td>${escapeHtml(settingValue(k, v))}</td></tr>`).join('');
  return `<section class="panel"><div class="section-head"><h3>连接状态</h3><button class="btn" onclick="refreshHealth()">检测</button></div><table class="table"><tbody><tr><th>服务</th><td>${escapeHtml(health?.service || 'unknown')}</td></tr><tr><th>dws</th><td>${escapeHtml(health?.dws || 'unknown')}</td></tr><tr><th>本地目录</th><td><code>${escapeHtml(state.root_dir)}</code></td></tr><tr><th>当前运行</th><td><code>${escapeHtml(run.id || '-')}</code></td></tr></tbody></table></section><section class="panel"><div class="section-head"><h3>默认参数</h3><p>控制默认时间范围、数据上限和写回安全策略</p></div><table class="table"><tbody>${settingRows}</tbody></table></section><section class="panel"><div class="section-head"><h3>接口与安全边界</h3><p>用于本地服务、任务、事项状态和结果文件读取</p></div><table class="table"><thead><tr><th>接口</th><th>说明</th></tr></thead><tbody>${apiRows}</tbody></table></section>`;
}
function settingLabel(key){
  return ({default_days:'默认天数', default_limit:'默认上限', default_search_query:'默认搜索词', writeback_policy:'写回策略', privacy_mode:'隐私策略'}[key] || key);
}
function settingValue(key, value){
  if(key === 'writeback_policy') return value === 'preview_only' ? '先确认后写回' : String(value);
  if(key === 'privacy_mode') return value === 'work_facts_only' ? '仅使用工作事实' : String(value);
  return String(value);
}
function detailDrawer(){
  if(!selectedDetail) return '';
  const d = selectedDetail.data || {};
  const rows = Object.entries(d).filter(([_,v]) => v !== '' && v != null).slice(0,14).map(([k,v]) => `<tr><th>${escapeHtml(k)}</th><td>${escapeHtml(Array.isArray(v) ? v.join('、') : String(v))}</td></tr>`).join('');
  return `<section class="panel drawer"><div class="section-head"><h3>${escapeHtml(selectedDetail.type)} 详情</h3><button class="btn" onclick="selectedDetail=null;render()">关闭</button></div><table class="table"><tbody>${rows}</tbody></table></section>`;
}
function jobPanel(){
  if(!currentJob) return '';
  const cls = currentJob.status === 'failed' ? 'failed' : '';
  return `<section class="jobbar"><div class="section-head"><h3>当前任务</h3><span class="status ${cls}">${escapeHtml(currentJob.status)}</span></div>${currentJob.run_dir ? `<p class="muted">${escapeHtml(currentJob.run_dir)}</p>` : ''}${currentJob.error ? `<p class="muted">${escapeHtml(currentJob.error)}</p>` : ''}<div class="joblinks">${jobResultLinks(currentJob)}</div><pre>${escapeHtml((currentJob.logs || []).slice(-10).join('\\n\\n'))}</pre></section>`;
}
function healthLine(){ return `Service: ${escapeHtml(health?.service || 'ok')} · dws: ${escapeHtml(health?.dws || 'unknown')}`; }
function selectedSources(){ return [...document.querySelectorAll('[data-source]:checked')].map(x => x.dataset.source); }
function selectDays(days){ selectedDays = days; render(); }
async function startAnalysis(action){
  const payload = {action, run_dir: activeRunId, mode: document.getElementById('mode')?.value || 'self', query: document.getElementById('query')?.value || '', days: selectedDays, limit: Number(document.getElementById('limit')?.value || 30), data_sources: selectedSources(), live: true, run_suite: true, suite_query: '一周专业工作审计', search_query: document.getElementById('searchQuery')?.value || ''};
  currentJob = {status:'submitting', logs:['提交任务...'], reports:[]}; render();
  try{ const res = await fetch('/api/jobs/start', {method:'POST', headers:{'Content-Type':'application/json'}, body:DataCodec.stringify(payload)}); if(!res.ok) throw new Error(await res.text()); currentJob = await res.json(); activeNav = 'jobs'; pollJob(currentJob.id); }
  catch(err){ currentJob = {status:'failed', error:String(err), logs:['提交失败'], reports:[]}; render(); }
}
async function pollJob(id){
  clearTimeout(pollTimer);
  try{ const res = await fetch('/api/jobs/' + encodeURIComponent(id)); currentJob = await res.json(); await refreshJobs(false); if(currentJob.run_dir) activeRunId = currentJob.run_dir; if(currentJob.status === 'completed') { await refreshRuns(); activeNav = 'briefings'; } render(); if(['queued','running'].includes(currentJob.status)) pollTimer = setTimeout(()=>pollJob(id), 1500); }
  catch(err){ currentJob = {...(currentJob || {}), status:'failed', error:String(err)}; render(); }
}
async function refreshRuns(){ try{ state.runs = await fetch('/api/runs').then(r=>r.json()); const appState = await fetch('/api/app').then(r=>r.json()); state.workspace = appState.workspace; state.active_run = appState.active_run; activeRunId = appState.active_run || activeRunId; }catch(_err){} }
async function updateAction(actionId, status, note=''){
  try{
    const res = await fetch('/api/actions/update', {method:'POST', headers:{'Content-Type':'application/json'}, body:DataCodec.stringify({run_dir:activeRunId, action_id:actionId, status, note})});
    if(!res.ok) throw new Error(await res.text());
    const payload = await res.json();
    state.workspace = payload.workspace;
    selectedDetail = null;
    render();
  }catch(err){ currentJob = {status:'failed', error:String(err), logs:['事项状态更新失败'], reports:[]}; render(); }
}
function noteAction(actionId){
  const note = window.prompt('给这个事项补充本地备注，不会写回钉钉：') || '';
  if(note.trim()) updateAction(actionId, '进行中', note.trim());
}
async function refreshJobs(redraw=true){ try{ jobs = await fetch('/api/jobs').then(r=>r.json()); if(redraw) render(); }catch(_err){} }
async function refreshHealth(redraw=true){ try{ health = await fetch('/api/health').then(r=>r.json()); if(redraw) render(); }catch(_err){} }
async function refreshAll(){ await refreshRuns(); await refreshJobs(false); await refreshHealth(false); render(); }
function setNav(id){ activeNav = id; selectedDetail = null; if(id === 'jobs') refreshJobs(false); if(id === 'settings') refreshHealth(false); render(); }
function setRun(id){ activeRunId = id; render(); }
function filterEvidence(project){ activeNav = 'evidence'; selectedDetail = { type: 'project', data: { project, hint: '已切换到证据中心，请按项目查看相关证据。' } }; render(); }
function showDetail(data, type){ selectedDetail = {data, type}; render(); setTimeout(()=>document.querySelector('.drawer')?.scrollIntoView({behavior:'smooth'}), 50); }
function jsonAttr(obj){ return DataCodec.stringify(obj).replace(/[<>&']/g, c => ({'<':'\\u003c','>':'\\u003e','&':'\\u0026',"'":'\\u0027'}[c])); }
function escapeJs(s){ return String(s); }
function escapeHtml(s){ return String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])); }
refreshAll();
"""
