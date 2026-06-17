from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List

from .action_ledger import build_action_ledger_report, write_action_ledger_outputs
from .executive_dashboard import build_executive_dashboard, write_executive_dashboard_outputs
from .execution_queue import build_execution_queue, write_execution_queue_outputs
from .identity_layer import build_identity_report, write_identity_outputs
from .meeting_brief import build_meeting_brief_report, write_meeting_brief_outputs
from .person_graph import build_person_graph_report, write_person_graph_outputs
from .entity_network import build_entity_network_report, write_entity_network_outputs
from .professional_analysis import build_professional_analysis, write_professional_analysis_outputs
from .professional_audit import build_professional_audit, write_professional_audit_outputs
from .github_assistant_benchmark import build_assistant_benchmark, write_assistant_benchmark_outputs_for_run
from .briefing_report import build_briefing_report, write_briefing_report_outputs
from .comprehensive_assistant import build_comprehensive_assistant, write_comprehensive_assistant_outputs
from .employee_workbench import build_employee_workbench, write_employee_workbench_outputs
from .boss_workbench import build_boss_workbench, write_boss_workbench_outputs
from .narrative_summary import build_narrative_summary, write_narrative_summary_outputs
from .actionable_workpack import build_actionable_workpack, write_actionable_workpack_outputs
from .maturity_operating_system import build_maturity_operating_system, write_maturity_operating_system_outputs
from .project_entities import build_project_entity_report, write_project_entity_outputs
from .run_evaluation import evaluate_run, write_evaluation_outputs
from .search_index import build_search_index, search_index, write_search_outputs
from .system_console import build_system_console, write_system_console_outputs


@dataclass
class SuiteResult:
    run_dir: str
    paths: List[Path] = field(default_factory=list)
    stats: Dict[str, int] = field(default_factory=dict)


def build_full_suite(run_dir: Path, query: str = "我的一天", search_query: str = "", search_limit: int = 10) -> SuiteResult:
    run_dir = Path(run_dir)
    reports = run_dir / "reports"
    paths: List[Path] = []

    project_report = build_project_entity_report(run_dir)
    paths.extend(write_project_entity_outputs(project_report, reports))

    person_report = build_person_graph_report(run_dir)
    paths.extend(write_person_graph_outputs(person_report, reports))

    ledger_report = build_action_ledger_report(run_dir)
    paths.extend(write_action_ledger_outputs(ledger_report, reports))

    identity_report = build_identity_report(run_dir)
    paths.extend(write_identity_outputs(identity_report, reports))

    meeting_report = build_meeting_brief_report(run_dir)
    paths.extend(write_meeting_brief_outputs(meeting_report, reports))

    queue = build_execution_queue(run_dir)
    paths.extend(write_execution_queue_outputs(queue, reports))

    network = build_entity_network_report(run_dir)
    paths.extend(write_entity_network_outputs(network, reports))

    analysis = build_professional_analysis(run_dir)
    paths.extend(write_professional_analysis_outputs(analysis, reports))

    audit = build_professional_audit(run_dir)
    paths.extend(write_professional_audit_outputs(audit, reports))

    benchmark = build_assistant_benchmark(run_dir)
    paths.extend(write_assistant_benchmark_outputs_for_run(benchmark, run_dir))

    db_path = reports / "search_index.sqlite"
    search_stats = build_search_index(run_dir, db_path)
    results = search_index(db_path, search_query, limit=search_limit) if search_query else []
    paths.extend(write_search_outputs(search_stats, results, reports))

    # Write dashboard first, then evaluation, then dashboard again so the embedded score matches final evaluation.
    dashboard = build_executive_dashboard(run_dir, query=query)
    paths.extend(write_executive_dashboard_outputs(dashboard, reports))

    evaluation = evaluate_run(run_dir)
    paths.extend(write_evaluation_outputs(evaluation, reports))

    dashboard = build_executive_dashboard(run_dir, query=query)
    paths.extend(write_executive_dashboard_outputs(dashboard, reports))

    comprehensive = build_comprehensive_assistant(run_dir)
    paths.extend(write_comprehensive_assistant_outputs(comprehensive, reports))

    employee = build_employee_workbench(run_dir)
    paths.extend(write_employee_workbench_outputs(employee, reports))

    boss = build_boss_workbench(run_dir)
    paths.extend(write_boss_workbench_outputs(boss, reports))

    narrative = build_narrative_summary(run_dir)
    paths.extend(write_narrative_summary_outputs(narrative, reports))

    workpack = build_actionable_workpack(run_dir)
    paths.extend(write_actionable_workpack_outputs(workpack, reports))

    maturity = build_maturity_operating_system(run_dir)
    paths.extend(write_maturity_operating_system_outputs(maturity, reports))

    briefing = build_briefing_report(run_dir)
    paths.extend(write_briefing_report_outputs(briefing, reports))

    console = build_system_console(run_dir)
    paths.extend(write_system_console_outputs(console, reports))

    return SuiteResult(
        run_dir=str(run_dir),
        paths=paths,
        stats={
            "projects": len(project_report.projects),
            "people": len(person_report.people),
            "ledger_items": len(ledger_report.items),
            "identities": len(identity_report.identities),
            "meetings": len(meeting_report.meetings),
            "execution_items": len(queue.items),
            "entity_nodes": len(network.nodes),
            "entity_edges": len(network.edges),
            "professional_insights": len(analysis.insights),
            "audit_projects": len(audit.projects),
            "audit_evidence": len(audit.evidence_table),
            "assistant_benchmark_score": benchmark.maturity_score,
            "comprehensive_colleagues": len(comprehensive.colleague_profiles),
            "comprehensive_follow_ups": len(comprehensive.follow_ups),
            "employee_today_cards": len(employee.today_cards),
            "employee_focus_items": len(employee.focus_inbox),
            "boss_controls": len(boss.execution_controls),
            "boss_portfolio": len(boss.portfolio),
            "narrative_conclusions": len(narrative.top_conclusions),
            "workpack_actions": len(workpack.top_actions),
            "workpack_messages": len(workpack.message_drafts),
            "maturity_score": maturity.maturity_score,
            "maturity_domains": len(maturity.domains),
            "briefing_metrics": len(briefing.metrics),
            "system_capabilities": len(console.capabilities),
            "search_documents": int(search_stats.get("documents", 0)),
            "search_results": len(results),
            "evaluation_score": evaluation.score,
        },
    )
