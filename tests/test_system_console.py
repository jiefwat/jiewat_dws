import json

from dingmemo.cli import main
from dingmemo.system_console import build_system_console, render_home_html, render_system_console_html, write_system_console_outputs


def _write(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def test_system_console_separates_product_from_result(tmp_path):
    reports = tmp_path / "reports"
    _write(reports / "briefing_report.json", {"title": "本次结果"})
    _write(reports / "narrative_summary.json", {"top_conclusions": ["风险需要闭环"]})
    _write(reports / "actionable_workpack.json", {"top_actions": [1, 2], "todo_drafts": [1], "message_drafts": [1, 2, 3]})
    _write(reports / "professional_audit.json", {"evidence_table": [1, 2, 3], "projects": [1]})
    _write(reports / "boss_workbench.json", {"execution_controls": [1, 2]})
    _write(reports / "employee_workbench.json", {"today_cards": [1]})
    _write(reports / "comprehensive_assistant.json", {"colleague_profiles": [1, 2]})
    _write(reports / "run_evaluation.json", {"score": 86})
    _write(reports / "briefing_report.html", "<html></html>")

    console = build_system_console(tmp_path)
    home = render_home_html(console)
    html = render_system_console_html(console)

    assert console.metrics["审计证据"] == 3
    assert len(console.capabilities) >= 8
    assert "系统能力" in home
    assert "分析报告" in home
    assert "系统能力地图" in html
    assert "运行流程" in html
    assert "安全边界" in html


def test_system_console_writes_all_entry_files(tmp_path):
    reports = tmp_path / "reports"
    _write(reports / "briefing_report.json", {"title": "本次结果"})
    console = build_system_console(tmp_path)
    paths = write_system_console_outputs(console, reports)

    names = {p.name for p in paths}
    assert {"system_console.json", "system_console.html", "dingmemo_home.html"}.issubset(names)
    assert "system-console" in (reports / "system_console.html").read_text(encoding="utf-8")


def test_cli_help_exposes_system_console(capsys):
    try:
        main(["--help"])
    except SystemExit as exc:
        assert exc.code == 0
    assert "system-console" in capsys.readouterr().out
