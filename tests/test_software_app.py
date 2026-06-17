import json

import pytest

from dingmemo.cli import main
from dingmemo.software_app import _normalize_job_request, api_payload, build_app_state, render_app_shell, update_action_state, write_app_outputs


def _write(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(payload, str):
        path.write_text(payload, encoding="utf-8")
    else:
        path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def test_build_app_state_models_software_not_just_html(tmp_path):
    run = tmp_path / "runs" / "20260613-demo"
    reports = run / "reports"
    _write(reports / "system_console.json", {"metrics": {"审计证据": 8, "系统评分": 86}})
    _write(reports / "professional_audit.json", {
        "evidence_table": [{"source_type": "group", "source_name": "项目群", "actor": "张三", "text": "生产报错", "project": "项目A", "signal": "risk"}],
        "projects": [{"name": "项目A", "status": "风险处理中", "evidence_count": 1, "people": ["张三"]}],
        "people_load": [{"name": "张三", "evidence": 1, "risks": 1, "actions": 0, "projects": ["项目A"]}],
    })
    _write(reports / "actionable_workpack.json", {"top_actions": [{"priority": "高", "project": "项目A", "owner": "张三", "title": "确认生产报错", "next_action": "给出修复时间"}]})
    _write(reports / "narrative_summary.json", {"top_conclusions": [{"title": "结论 1", "conclusion": "项目A 有风险", "next_action": "确认 owner"}]})
    _write(reports / "briefing_report.html", "<html>result</html>")
    _write(reports / "system_console.html", "<html>system</html>")

    state = build_app_state(tmp_path, run)
    html = render_app_shell(state)
    active = state.runs[0]

    assert state.product_name == "DingMemo Work OS"
    assert state.active_run == "runs/20260613-demo"
    assert active.metrics["审计证据"] == 8
    assert state.workspace.summary["projects"] == 1
    assert state.workspace.summary["actions"] == 1
    assert {m.id for m in active.modules if m.status == "available"} >= {"briefing_report", "system_console"}
    assert "今日" in html
    assert "项目" in html
    assert "人员" in html
    assert "证据" in html
    assert "事项跟进" in html
    assert "汇报" in html
    assert "能力" in html
    assert "系统能力" in html
    assert "选择运行" in html
    assert "启动分析" in html
    assert "/api/actions/update" in html
    assert "进行中" in html
    assert "已关闭" in html
    assert "任务队列" in html
    assert "设置" in html


def test_workos_home_has_a_clear_assistant_operating_logic(tmp_path):
    run = tmp_path / "runs" / "20260613-demo"
    reports = run / "reports"
    _write(reports / "professional_audit.json", {
        "evidence_table": [
            {"source_type": "group", "source_name": "HMS项目群", "actor": "张三", "text": "生产回归还没有完成", "project": "HMS", "signal": "risk"},
            {"source_type": "group", "source_name": "WMS告警群", "actor": "机器人", "text": "线上告警持续出现", "project": "WMS告警", "signal": "risk"},
        ],
        "projects": [
            {"name": "HMS", "status": "黄灯", "evidence_count": 8, "risks": ["回归未完成"], "actions": ["确认发布条件"], "people": ["张三"]},
            {"name": "WMS告警", "status": "红灯", "evidence_count": 5, "risks": ["告警"], "actions": [], "people": ["李四"]},
        ],
        "people_load": [{"name": "张三", "evidence": 5, "risks": 1, "actions": 1, "projects": ["HMS"]}],
    })
    _write(reports / "actionable_workpack.json", {
        "top_actions": [{"priority": "高", "project": "HMS", "owner": "张三", "title": "确认发布条件", "next_action": "今天给出回归结论"}]
    })
    _write(reports / "narrative_summary.json", {
        "top_conclusions": [{"title": "主线判断", "conclusion": "HMS 是今天主线", "next_action": "先关回归风险"}],
        "board_conclusion": "今天围绕 HMS 闭环",
    })

    html = render_app_shell(build_app_state(tmp_path, run))

    assert "个人助手不是报表堆叠" in html
    assert "今日优先事项" in html
    assert "综合判断" in html
    assert "重点项目进展" in html
    assert "风险事项闭环" in html
    assert "协作与责任人" in html
    assert "依据中心" in html
    assert "待办与跟进" in html
    assert "L1 综合判断" in html
    assert "L2 项目进展" in html
    assert "L3 团队协作" in html
    assert "L4 事项跟进" in html


def test_workos_uses_enterprise_project_language(tmp_path):
    run = tmp_path / "runs" / "20260613-demo"
    reports = run / "reports"
    _write(reports / "professional_audit.json", {
        "evidence_table": [{"source_type": "group", "source_name": "项目群", "actor": "张三", "text": "生产回归还没有完成", "project": "项目A", "signal": "risk"}],
        "projects": [{"name": "项目A", "status": "黄灯", "evidence_count": 8, "risks": ["回归未完成"], "actions": ["确认发布条件"], "people": ["张三"]}],
        "people_load": [{"name": "张三", "evidence": 5, "risks": 1, "actions": 1, "projects": ["项目A"]}],
    })
    _write(reports / "actionable_workpack.json", {
        "top_actions": [{"priority": "高", "project": "项目A", "owner": "张三", "title": "确认发布条件", "next_action": "今天给出回归结论"}]
    })

    state = build_app_state(tmp_path, run)
    html = render_app_shell(state)
    module_titles = {m.title for r in state.runs for m in r.modules}
    nav_titles = {n["title"] for n in state.navigation}

    assert {"工作总览", "项目进展", "团队协作", "依据中心", "事项跟进", "报告中心", "系统能力"} <= nav_titles
    assert "管理看板" in module_titles
    assert "个人工作台" in module_titles
    assert "综合分析" in module_titles
    assert "分析报告" in module_titles
    assert "执行清单" in module_titles
    assert "数据审计" in module_titles
    for banned in ["老板驾驶舱", "作战室", "战情判断", "下一步指令", "人和协作", "证据链", "DWS 能力实验室", "管理汇报"]:
        assert banned not in html


def test_workos_is_application_shell_not_report_viewer(tmp_path):
    run = tmp_path / "runs" / "20260613-demo"
    reports = run / "reports"
    _write(reports / "briefing_report.html", "<html>result</html>")
    _write(reports / "system_console.html", "<html>system</html>")
    _write(reports / "professional_audit.json", {
        "evidence_table": [{"source_type": "group", "source_name": "项目群", "actor": "张三", "text": "生产回归还没有完成", "project": "项目A", "signal": "risk"}],
        "projects": [{"name": "项目A", "status": "黄灯", "evidence_count": 8, "risks": ["回归未完成"], "actions": ["确认发布条件"], "people": ["张三"]}],
    })
    _write(reports / "actionable_workpack.json", {
        "top_actions": [{"priority": "高", "project": "项目A", "owner": "张三", "title": "确认发布条件", "next_action": "今天给出回归结论"}]
    })

    html = render_app_shell(build_app_state(tmp_path, run))

    assert "启动分析" in html
    assert "事项中心" in html
    assert "报告中心" in html
    for banned in ["导出报告", "报告是产物", "系统出口", "预览", "JSON", "<iframe", "setPreview"]:
        assert banned not in html


def test_write_app_outputs_and_api_contract(tmp_path):
    run = tmp_path / "runs" / "20260613-demo"
    reports = run / "reports"
    _write(reports / "briefing_report.json", {"metrics": {"关键结论": 2}})
    _write(reports / "briefing_report.html", "<html>result</html>")

    state = build_app_state(tmp_path, run)
    paths = write_app_outputs(state, tmp_path / "app")

    assert {p.name for p in paths} == {"app_state.json", "index.html", "workos.html"}
    assert json.loads((tmp_path / "app" / "app_state.json").read_text(encoding="utf-8"))["active_run"] == "runs/20260613-demo"
    assert api_payload(tmp_path, "/api/runs/" + state.active_run)["id"] == "runs/20260613-demo"
    assert api_payload(tmp_path, "/api/file/runs/20260613-demo/reports/briefing_report.json")["metrics"]["关键结论"] == 2
    with pytest.raises(PermissionError):
        api_payload(tmp_path, "/api/file/../secret.json")


def test_cli_help_exposes_app_commands(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["--help"])
    assert exc.value.code == 0
    out = capsys.readouterr().out
    assert "app-build" in out
    assert "serve" in out


def test_job_request_normalizes_days_and_modes(tmp_path):
    request = _normalize_job_request({
        "action": "collect",
        "mode": "project",
        "query": "BI Agent",
        "days": "7",
        "limit": "30",
        "search_limit": "12",
    }, tmp_path, None)

    assert request["action"] == "collect"
    assert request["mode"] == "project"
    assert request["days"] == 7
    assert request["limit"] == 30
    assert request["query"] == "BI Agent"
    assert request["sources"]


def test_api_exposes_jobs_collection(tmp_path):
    assert api_payload(tmp_path, "/api/jobs") == []


def test_settings_and_health_api(tmp_path):
    settings = api_payload(tmp_path, "/api/settings")
    health = api_payload(tmp_path, "/api/health")

    assert settings["settings"]["writeback_policy"] == "preview_only"
    assert any(x["id"] == "chat" for x in settings["source_options"])
    assert health["service"] == "ok"
    assert "dws" in health


def test_action_update_api_persists_status(tmp_path):
    run = tmp_path / "runs" / "20260613-demo"
    reports = run / "reports"
    _write(reports / "actionable_workpack.json", {
        "top_actions": [{"priority": "高", "project": "项目A", "owner": "张三", "title": "确认生产报错", "next_action": "给出修复时间"}]
    })

    payload = update_action_state(tmp_path, {
        "run_dir": "runs/20260613-demo",
        "action_id": "act-1",
        "status": "进行中",
        "note": "已确认 owner",
    })

    assert payload["updated"]["status"] == "进行中"
    assert payload["workspace"]["actions"][0]["status"] == "进行中"
    assert payload["workspace"]["actions"][0]["note"] == "已确认 owner"
    assert build_app_state(tmp_path, run).workspace.actions[0].status == "进行中"
