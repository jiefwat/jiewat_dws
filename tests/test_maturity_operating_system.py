import json

from dingmemo.cli import main
from dingmemo.maturity_operating_system import build_maturity_operating_system, render_maturity_operating_system_html


def _write(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def test_maturity_operating_system_models_a_mature_product_architecture(tmp_path):
    reports = tmp_path / "reports"
    _write(reports / "professional_audit.json", {"evidence_table": [1] * 120, "projects": [{"name": "WMS 告警"}], "data_gaps": ["缺日志"]})
    _write(reports / "entity_network.json", {"nodes": [1] * 20, "edges": [1] * 35})
    _write(reports / "identity_layer.json", {"identities": [1] * 10})
    _write(reports / "action_ledger.json", {"items": [1] * 25, "open_count": 18, "risk_count": 7})
    _write(reports / "boss_workbench.json", {"execution_controls": [1] * 6, "portfolio": [1] * 3})
    _write(reports / "employee_workbench.json", {"today_cards": [1] * 5, "focus_inbox": [1] * 9})
    _write(reports / "actionable_workpack.json", {"top_actions": [1] * 8, "todo_drafts": [1] * 6, "message_drafts": [1] * 4})
    _write(reports / "run_evaluation.json", {"score": 86, "module_status": {"audit": {"status": "ok"}}})

    report = build_maturity_operating_system(tmp_path)
    html = render_maturity_operating_system_html(report)

    assert report.maturity_score >= 70
    assert len(report.domains) == 8
    assert {d.name for d in report.domains} >= {"证据湖", "分析引擎", "角色工作台", "治理安全"}
    assert report.quality_gates
    assert report.refactor_backlog
    for text in ["项目治理", "能力域", "质量门禁", "分层架构", "演进路线"]:
        assert text in html
    for banned in ["花架子", "空话", "建议汇报话术"]:
        assert banned not in html


def test_cli_help_exposes_maturity_operating_system(capsys):
    try:
        main(["--help"])
    except SystemExit as exc:
        assert exc.code == 0
    assert "maturity-operating-system" in capsys.readouterr().out
