from dingmemo.github_assistant_benchmark import build_assistant_benchmark, render_assistant_benchmark_html
from dingmemo.cli import main


def test_benchmark_covers_more_than_five_github_projects_and_core_capabilities():
    report = build_assistant_benchmark()
    assert len(report.reference_projects) >= 6
    names = {item.name for item in report.reference_projects}
    assert {"Khoj", "Open Interpreter", "AnythingLLM", "Open WebUI", "Dify", "mem0"} <= names

    capability_keys = {item.key for item in report.capabilities}
    assert {
        "unified_context",
        "evidence_first_analysis",
        "long_term_memory",
        "agentic_execution",
        "workflow_observability",
        "multi_role_agents",
        "workspace_ux",
        "proactive_briefing",
    } <= capability_keys


def test_benchmark_html_is_actionable_not_just_competitor_list():
    report = build_assistant_benchmark()
    html = render_assistant_benchmark_html(report)
    for text in ["能力雷达", "实施 Backlog", "证据优先", "可控写回", "长期记忆"]:
        assert text in html


def test_benchmark_uses_run_artifacts_to_score_maturity(tmp_path):
    reports = tmp_path / "reports"
    reports.mkdir()
    for name in ["professional_audit.json", "professional_analysis.json", "execution_queue.json", "action_ledger.json"]:
        (reports / name).write_text("{}", encoding="utf-8")

    report = build_assistant_benchmark(tmp_path)
    evidence = {item.key: item.status for item in report.capabilities}
    assert evidence["evidence_first_analysis"] == "已落地但需打磨"
    assert evidence["agentic_execution"] == "已落地但需打磨"
    assert report.maturity_score > 45


def test_cli_help_exposes_assistant_benchmark(capsys):
    try:
        main(["--help"])
    except SystemExit as exc:
        assert exc.code == 0
    assert "assistant-benchmark" in capsys.readouterr().out
