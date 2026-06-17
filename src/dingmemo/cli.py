import argparse
import json
from pathlib import Path

from .analyze import analyze_events
from .capabilities import write_capability_outputs
from .collectors import apply_person_identity, build_collection_plan, execute_plan, resolve_person_identity
from .dws_client import DwsClient
from .normalize import normalize_artifacts
from .graph import build_knowledge_graph, write_graph_outputs
from .inspector import inspect_run, write_inspection_outputs
from .multi_angle import build_multi_angle_report, write_multi_angle_outputs
from .enrichment import build_enrichment_plan, execute_enrichment_plan
from .day_portrait import build_day_portrait, write_day_portrait_outputs
from .assistant_blueprint import build_assistant_blueprint, write_blueprint_outputs
from .project_entities import build_project_entity_report, write_project_entity_outputs
from .person_graph import build_person_graph_report, write_person_graph_outputs
from .action_ledger import build_action_ledger_report, write_action_ledger_outputs
from .executive_dashboard import build_executive_dashboard, write_executive_dashboard_outputs
from .identity_layer import build_identity_report, write_identity_outputs
from .meeting_brief import build_meeting_brief_report, write_meeting_brief_outputs
from .execution_queue import build_execution_queue, write_execution_queue_outputs
from .long_memory import build_long_memory_report, write_long_memory_outputs
from .search_index import build_search_index, search_index, write_search_outputs
from .run_evaluation import evaluate_run, write_evaluation_outputs
from .suite import build_full_suite
from .entity_network import build_entity_network_report, write_entity_network_outputs
from .professional_analysis import build_professional_analysis, write_professional_analysis_outputs
from .professional_audit import build_professional_audit, write_professional_audit_outputs
from .github_assistant_benchmark import build_assistant_benchmark, write_assistant_benchmark_outputs
from .briefing_report import build_briefing_report, write_briefing_report_outputs
from .comprehensive_assistant import build_comprehensive_assistant, write_comprehensive_assistant_outputs
from .employee_workbench import build_employee_workbench, write_employee_workbench_outputs
from .boss_workbench import build_boss_workbench, write_boss_workbench_outputs
from .narrative_summary import build_narrative_summary, write_narrative_summary_outputs
from .actionable_workpack import build_actionable_workpack, write_actionable_workpack_outputs
from .maturity_operating_system import build_maturity_operating_system, write_maturity_operating_system_outputs
from .system_console import build_system_console, write_system_console_outputs
from .weekly_report import build_weekly_report, write_weekly_report_outputs
from .software_app import build_app_state, serve_app, write_app_outputs
from .dws_capability_radar import build_dws_capability_radar, write_dws_capability_radar_outputs
from .report import write_reports
from .smoke import run_smoke_checks
from .workspace import make_run_dir


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="dingmemo")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("doctor")

    cap = sub.add_parser("capability-matrix")
    cap.add_argument("--out", default="artifacts/capabilities")

    collect = sub.add_parser("collect")
    collect.add_argument("--mode", choices=["self", "person", "project"], required=True)
    collect.add_argument("--query")
    collect.add_argument("--days", type=int, default=14)
    collect.add_argument("--limit", type=int, default=20)
    collect.add_argument("--out", default="runs")
    collect.add_argument("--live", action="store_true")

    analyze = sub.add_parser("analyze")
    analyze.add_argument("--run-dir", required=True)
    analyze.add_argument("--query", default="")

    inspect = sub.add_parser("inspect-run")
    inspect.add_argument("--run-dir", required=True)

    multi = sub.add_parser("multi-angle")
    multi.add_argument("--run-dir", required=True)
    multi.add_argument("--query", default="")

    enrich = sub.add_parser("enrich-day")
    enrich.add_argument("--run-dir", required=True)
    enrich.add_argument("--max-groups", type=int, default=5)
    enrich.add_argument("--max-people", type=int, default=5)
    enrich.add_argument("--group-limit", type=int, default=30)
    enrich.add_argument("--direct-limit", type=int, default=30)

    portrait = sub.add_parser("day-portrait")
    portrait.add_argument("--run-dir", required=True)

    project_entities = sub.add_parser("project-entities")
    project_entities.add_argument("--run-dir", required=True)

    person_graph = sub.add_parser("person-graph")
    person_graph.add_argument("--run-dir", required=True)

    action_ledger = sub.add_parser("action-ledger")
    action_ledger.add_argument("--run-dir", required=True)

    identity_layer = sub.add_parser("identity-layer")
    identity_layer.add_argument("--run-dir", required=True)

    meeting_brief = sub.add_parser("meeting-brief")
    meeting_brief.add_argument("--run-dir", required=True)

    execution_queue = sub.add_parser("execution-queue")
    execution_queue.add_argument("--run-dir", required=True)

    entity_network = sub.add_parser("entity-network")
    entity_network.add_argument("--run-dir", required=True)

    professional = sub.add_parser("professional-analysis")
    professional.add_argument("--run-dir", required=True)

    audit = sub.add_parser("professional-audit")
    audit.add_argument("--run-dir", required=True)

    index = sub.add_parser("index-run")
    index.add_argument("--run-dir", required=True)
    index.add_argument("--query", default="")
    index.add_argument("--limit", type=int, default=10)

    long_memory = sub.add_parser("long-memory")
    long_memory.add_argument("--runs-root", default="runs")
    long_memory.add_argument("--out", default="artifacts/memory")

    evaluation = sub.add_parser("evaluate-run")
    evaluation.add_argument("--run-dir", required=True)

    full_suite = sub.add_parser("full-suite")
    full_suite.add_argument("--run-dir", required=True)
    full_suite.add_argument("--query", default="我的一天")
    full_suite.add_argument("--search-query", default="")
    full_suite.add_argument("--search-limit", type=int, default=10)

    dashboard = sub.add_parser("executive-dashboard")
    dashboard.add_argument("--run-dir", required=True)
    dashboard.add_argument("--query", default="我的一天")

    blueprint = sub.add_parser("blueprint")
    blueprint.add_argument("--out", default="artifacts/blueprint")

    benchmark = sub.add_parser("assistant-benchmark")
    benchmark.add_argument("--run-dir")
    benchmark.add_argument("--out", default="artifacts/assistant_benchmark")

    briefing = sub.add_parser("briefing-report")
    briefing.add_argument("--run-dir", required=True)

    comprehensive = sub.add_parser("comprehensive-assistant")
    comprehensive.add_argument("--run-dir", required=True)

    employee = sub.add_parser("employee-workbench")
    employee.add_argument("--run-dir", required=True)

    boss = sub.add_parser("boss-workbench")
    boss.add_argument("--run-dir", required=True)

    narrative = sub.add_parser("narrative-summary")
    narrative.add_argument("--run-dir", required=True)

    workpack = sub.add_parser("actionable-workpack")
    workpack.add_argument("--run-dir", required=True)

    maturity_os = sub.add_parser("maturity-operating-system")
    maturity_os.add_argument("--run-dir", required=True)

    system_console = sub.add_parser("system-console")
    system_console.add_argument("--run-dir", required=True)

    weekly = sub.add_parser("weekly-report")
    weekly.add_argument("--run-dir", required=True)
    weekly.add_argument("--days", type=int, default=7)

    app_build = sub.add_parser("app-build")
    app_build.add_argument("--root", default=".")
    app_build.add_argument("--active-run")
    app_build.add_argument("--out", default="app")

    dws_radar = sub.add_parser("dws-radar")
    dws_radar.add_argument("--schema")
    dws_radar.add_argument("--out", default="artifacts/dws_radar")

    serve = sub.add_parser("serve")
    serve.add_argument("--root", default=".")
    serve.add_argument("--active-run")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8765)

    demo = sub.add_parser("demo")
    demo.add_argument("--out", default="runs/demo")

    smoke = sub.add_parser("smoke")
    smoke.add_argument("--out", default="artifacts/smoke")

    args = parser.parse_args(argv)
    client = DwsClient(audit_dir=Path("artifacts/audit"))

    if args.command == "doctor":
        auth = client.run_json(["auth", "status"])
        schema = client.run_json(["schema"])
        print(json.dumps({"auth": auth, "products": len(schema.get("products", []))}, ensure_ascii=False, indent=2))
        return 0

    if args.command == "capability-matrix":
        schema = client.run_json(["schema"])
        paths = write_capability_outputs(schema, Path(args.out))
        print(json.dumps({"written": [str(p) for p in paths]}, ensure_ascii=False, indent=2))
        return 0

    if args.command == "collect":
        plan = build_collection_plan(args.mode, args.query, args.days, args.limit)
        run_dir = make_run_dir(Path(args.out), args.mode, args.query or "self")
        if args.live and args.mode == "person" and args.query:
            identity = resolve_person_identity(client, args.query, run_dir)
            plan = apply_person_identity(plan, identity)
            (run_dir / "identity.json").write_text(json.dumps(identity, ensure_ascii=False, indent=2), encoding="utf-8")
        (run_dir / "plan.json").write_text(json.dumps(_plan_to_dict(plan), ensure_ascii=False, indent=2), encoding="utf-8")
        outputs = execute_plan(plan, client, run_dir, live=args.live)
        print(json.dumps({"run_dir": str(run_dir), "artifacts": [str(p) for p in outputs], "live": args.live}, ensure_ascii=False, indent=2))
        return 0

    if args.command == "analyze":
        run_dir = Path(args.run_dir)
        events = normalize_artifacts(sorted((run_dir / "raw").glob("*.json")))
        summary = analyze_events(events, query=args.query)
        graph = build_knowledge_graph(events, query=args.query)
        paths = write_reports(summary, run_dir / "reports")
        graph_paths = write_graph_outputs(graph, run_dir / "reports")
        print(json.dumps({"events": len(events), "reports": [str(p) for p in [*paths, *graph_paths]]}, ensure_ascii=False, indent=2))
        return 0

    if args.command == "inspect-run":
        run_dir = Path(args.run_dir)
        inspection = inspect_run(run_dir)
        paths = write_inspection_outputs(inspection, run_dir / "reports")
        print(json.dumps({"coverage_ratio": inspection.coverage_ratio, "issues": len(inspection.issues), "reports": [str(p) for p in paths]}, ensure_ascii=False, indent=2))
        return 0 if inspection.error_artifacts == 0 else 1

    if args.command == "multi-angle":
        run_dir = Path(args.run_dir)
        report = build_multi_angle_report(run_dir, query=args.query or None)
        paths = write_multi_angle_outputs(report, run_dir / "reports")
        print(json.dumps({"people": len(report.people), "projects": len(report.projects), "reports": [str(p) for p in paths]}, ensure_ascii=False, indent=2))
        return 0

    if args.command == "enrich-day":
        run_dir = Path(args.run_dir)
        plan = build_enrichment_plan(run_dir, max_groups=args.max_groups, max_people=args.max_people, group_limit=args.group_limit, direct_limit=args.direct_limit)
        outputs = execute_enrichment_plan(plan, client, run_dir)
        print(json.dumps({"groups": len(plan.group_commands), "people": len(plan.direct_commands), "artifacts": [str(p) for p in outputs]}, ensure_ascii=False, indent=2))
        return 0

    if args.command == "day-portrait":
        run_dir = Path(args.run_dir)
        portrait = build_day_portrait(run_dir)
        paths = write_day_portrait_outputs(portrait, run_dir / "reports")
        print(json.dumps({"messages": portrait.message_count, "collaborators": len(portrait.collaborators), "topics": len(portrait.topics), "reports": [str(p) for p in paths]}, ensure_ascii=False, indent=2))
        return 0

    if args.command == "project-entities":
        run_dir = Path(args.run_dir)
        report = build_project_entity_report(run_dir)
        paths = write_project_entity_outputs(report, run_dir / "reports")
        print(json.dumps({"projects": len(report.projects), "reports": [str(p) for p in paths]}, ensure_ascii=False, indent=2))
        return 0

    if args.command == "person-graph":
        run_dir = Path(args.run_dir)
        report = build_person_graph_report(run_dir)
        paths = write_person_graph_outputs(report, run_dir / "reports")
        print(json.dumps({"people": len(report.people), "edges": len(report.edges), "reports": [str(p) for p in paths]}, ensure_ascii=False, indent=2))
        return 0

    if args.command == "action-ledger":
        run_dir = Path(args.run_dir)
        report = build_action_ledger_report(run_dir)
        paths = write_action_ledger_outputs(report, run_dir / "reports")
        print(json.dumps({"items": len(report.items), "open": report.open_count, "risks": report.risk_count, "reports": [str(p) for p in paths]}, ensure_ascii=False, indent=2))
        return 0

    if args.command == "identity-layer":
        run_dir = Path(args.run_dir)
        report = build_identity_report(run_dir)
        paths = write_identity_outputs(report, run_dir / "reports")
        print(json.dumps({"identities": len(report.identities), "resolved": report.quality["resolved_with_user_id"], "reports": [str(p) for p in paths]}, ensure_ascii=False, indent=2))
        return 0

    if args.command == "meeting-brief":
        run_dir = Path(args.run_dir)
        report = build_meeting_brief_report(run_dir)
        paths = write_meeting_brief_outputs(report, run_dir / "reports")
        print(json.dumps({"meetings": len(report.meetings), "matched_minutes": sum(1 for m in report.meetings if m.matched_minutes), "reports": [str(p) for p in paths]}, ensure_ascii=False, indent=2))
        return 0

    if args.command == "execution-queue":
        run_dir = Path(args.run_dir)
        report = build_execution_queue(run_dir)
        paths = write_execution_queue_outputs(report, run_dir / "reports")
        print(json.dumps({"items": len(report.items), "policy": report.policy, "reports": [str(p) for p in paths]}, ensure_ascii=False, indent=2))
        return 0

    if args.command == "entity-network":
        run_dir = Path(args.run_dir)
        report = build_entity_network_report(run_dir)
        paths = write_entity_network_outputs(report, run_dir / "reports")
        print(json.dumps({"nodes": len(report.nodes), "edges": len(report.edges), "risk_hotspots": len(report.risk_hotspots), "reports": [str(p) for p in paths]}, ensure_ascii=False, indent=2))
        return 0

    if args.command == "professional-analysis":
        run_dir = Path(args.run_dir)
        report = build_professional_analysis(run_dir)
        paths = write_professional_analysis_outputs(report, run_dir / "reports")
        print(json.dumps({"insights": len(report.insights), "quality_gaps": len(report.quality_gaps), "reports": [str(p) for p in paths]}, ensure_ascii=False, indent=2))
        return 0

    if args.command == "professional-audit":
        run_dir = Path(args.run_dir)
        report = build_professional_audit(run_dir)
        paths = write_professional_audit_outputs(report, run_dir / "reports")
        print(json.dumps({"projects": len(report.projects), "evidence": len(report.evidence_table), "data_gaps": len(report.data_gaps), "reports": [str(p) for p in paths]}, ensure_ascii=False, indent=2))
        return 0

    if args.command == "index-run":
        run_dir = Path(args.run_dir)
        db_path = run_dir / "reports" / "search_index.sqlite"
        stats = build_search_index(run_dir, db_path)
        results = search_index(db_path, args.query, limit=args.limit) if args.query else []
        paths = write_search_outputs(stats, results, run_dir / "reports")
        print(json.dumps({"documents": stats["documents"], "results": len(results), "db": str(db_path), "reports": [str(p) for p in paths]}, ensure_ascii=False, indent=2))
        return 0

    if args.command == "long-memory":
        report = build_long_memory_report(Path(args.runs_root))
        paths = write_long_memory_outputs(report, Path(args.out))
        print(json.dumps({"projects": len(report.projects), "reports": [str(p) for p in paths]}, ensure_ascii=False, indent=2))
        return 0

    if args.command == "evaluate-run":
        run_dir = Path(args.run_dir)
        report = evaluate_run(run_dir)
        paths = write_evaluation_outputs(report, run_dir / "reports")
        print(json.dumps({"score": report.score, "reports": [str(p) for p in paths]}, ensure_ascii=False, indent=2))
        return 0

    if args.command == "full-suite":
        result = build_full_suite(Path(args.run_dir), query=args.query, search_query=args.search_query, search_limit=args.search_limit)
        print(json.dumps({"run_dir": result.run_dir, "stats": result.stats, "reports": [str(p) for p in result.paths]}, ensure_ascii=False, indent=2))
        return 0

    if args.command == "executive-dashboard":
        run_dir = Path(args.run_dir)
        report = build_executive_dashboard(run_dir, query=args.query)
        paths = write_executive_dashboard_outputs(report, run_dir / "reports")
        print(json.dumps({"projects": len(report.projects.projects), "people": len(report.people.people), "ledger_items": len(report.ledger.items), "quality_score": report.quality_score, "reports": [str(p) for p in paths]}, ensure_ascii=False, indent=2))
        return 0

    if args.command == "blueprint":
        blueprint = build_assistant_blueprint()
        paths = write_blueprint_outputs(blueprint, Path(args.out))
        print(json.dumps({"pillars": len(blueprint.pillars), "patterns": blueprint.total_market_patterns, "reports": [str(p) for p in paths]}, ensure_ascii=False, indent=2))
        return 0

    if args.command == "assistant-benchmark":
        report = build_assistant_benchmark(Path(args.run_dir) if args.run_dir else None)
        paths = write_assistant_benchmark_outputs(report, Path(args.out))
        print(json.dumps({"reference_projects": len(report.reference_projects), "capabilities": len(report.capabilities), "score": report.maturity_score, "reports": [str(p) for p in paths]}, ensure_ascii=False, indent=2))
        return 0

    if args.command == "briefing-report":
        run_dir = Path(args.run_dir)
        report = build_briefing_report(run_dir)
        paths = write_briefing_report_outputs(report, run_dir / "reports")
        print(json.dumps({"tabs": 14, "metrics": len(report.metrics), "reports": [str(p) for p in paths]}, ensure_ascii=False, indent=2))
        return 0

    if args.command == "comprehensive-assistant":
        run_dir = Path(args.run_dir)
        report = build_comprehensive_assistant(run_dir)
        paths = write_comprehensive_assistant_outputs(report, run_dir / "reports")
        print(json.dumps({"colleagues": len(report.colleague_profiles), "projects": len(report.project_rooms), "logs": len(report.work_logs), "follow_ups": len(report.follow_ups), "retrospectives": len(report.retrospectives), "reports": [str(p) for p in paths]}, ensure_ascii=False, indent=2))
        return 0

    if args.command == "employee-workbench":
        run_dir = Path(args.run_dir)
        report = build_employee_workbench(run_dir)
        paths = write_employee_workbench_outputs(report, run_dir / "reports")
        print(json.dumps({"today_cards": len(report.today_cards), "focus_items": len(report.focus_inbox), "people": len(report.people_briefs), "project_packs": len(report.project_context_packs), "reports": [str(p) for p in paths]}, ensure_ascii=False, indent=2))
        return 0

    if args.command == "boss-workbench":
        run_dir = Path(args.run_dir)
        report = build_boss_workbench(run_dir)
        paths = write_boss_workbench_outputs(report, run_dir / "reports")
        print(json.dumps({"questions": len(report.boss_questions), "portfolio": len(report.portfolio), "org_pulse": len(report.org_pulse), "controls": len(report.execution_controls), "reports": [str(p) for p in paths]}, ensure_ascii=False, indent=2))
        return 0

    if args.command == "narrative-summary":
        run_dir = Path(args.run_dir)
        report = build_narrative_summary(run_dir)
        paths = write_narrative_summary_outputs(report, run_dir / "reports")
        print(json.dumps({"conclusions": len(report.top_conclusions), "storyline": len(report.storyline), "progress": len(report.progress), "decisions": len(report.decision_points), "reports": [str(p) for p in paths]}, ensure_ascii=False, indent=2))
        return 0

    if args.command == "actionable-workpack":
        run_dir = Path(args.run_dir)
        pack = build_actionable_workpack(run_dir)
        paths = write_actionable_workpack_outputs(pack, run_dir / "reports")
        print(json.dumps({"actions": len(pack.top_actions), "todos": len(pack.todo_drafts), "messages": len(pack.message_drafts), "projects": len(pack.project_status), "files": [str(p) for p in paths]}, ensure_ascii=False, indent=2))
        return 0

    if args.command == "maturity-operating-system":
        run_dir = Path(args.run_dir)
        report = build_maturity_operating_system(run_dir)
        paths = write_maturity_operating_system_outputs(report, run_dir / "reports")
        print(json.dumps({"score": report.maturity_score, "domains": len(report.domains), "quality_gates": len(report.quality_gates), "reports": [str(p) for p in paths]}, ensure_ascii=False, indent=2))
        return 0

    if args.command == "system-console":
        run_dir = Path(args.run_dir)
        console = build_system_console(run_dir)
        paths = write_system_console_outputs(console, run_dir / "reports")
        print(json.dumps({"capabilities": len(console.capabilities), "workflows": len(console.workflows), "metrics": console.metrics, "reports": [str(p) for p in paths]}, ensure_ascii=False, indent=2))
        return 0

    if args.command == "weekly-report":
        run_dir = Path(args.run_dir)
        report = build_weekly_report(run_dir, days=args.days)
        paths = write_weekly_report_outputs(report, run_dir / "reports")
        print(json.dumps({"themes": len(report.themes), "risks": len(report.risks), "plans": len(report.next_week_plan), "reports": [str(p) for p in paths]}, ensure_ascii=False, indent=2))
        return 0

    if args.command == "app-build":
        state = build_app_state(Path(args.root), Path(args.active_run) if args.active_run else None)
        paths = write_app_outputs(state, Path(args.out))
        print(json.dumps({"active_run": state.active_run, "runs": len(state.runs), "reports": [str(p) for p in paths]}, ensure_ascii=False, indent=2))
        return 0

    if args.command == "dws-radar":
        if args.schema:
            schema = json.loads(Path(args.schema).read_text(encoding="utf-8"))
        else:
            schema = client.run_json(["schema"])
        radar = build_dws_capability_radar(schema)
        paths = write_dws_capability_radar_outputs(radar, Path(args.out))
        print(json.dumps({"products": radar.summary["products"], "tools": radar.summary["tools"], "scenarios": len(radar.scenarios), "reports": [str(p) for p in paths]}, ensure_ascii=False, indent=2))
        return 0

    if args.command == "serve":
        serve_app(Path(args.root), args.host, args.port, Path(args.active_run) if args.active_run else None)
        return 0

    if args.command == "smoke":
        report = run_smoke_checks(client, Path(args.out))
        print(json.dumps({"passed": report.passed, "failed": report.failed, "report": str(Path(args.out) / "smoke_report.md")}, ensure_ascii=False, indent=2))
        return 0 if report.failed == 0 else 1

    if args.command == "demo":
        run_dir = Path(args.out)
        raw = run_dir / "raw"
        raw.mkdir(parents=True, exist_ok=True)
        demo_payloads = {
            "chat_keyword.json": {"items": [{"title": "DingMemo 项目启动", "content": "需要本周完成 dws 能力矩阵和项目驾驶舱，接口阻塞要及时升级", "senderName": "项目负责人", "sendTime": "2026-06-12T10:00:00+08:00"}]},
            "doc_search.json": {"items": [{"name": "DingMemo 方案文档", "summary": "覆盖个人助手、员工画像、项目进展还原", "creatorName": "产品"}]},
            "todo_open.json": {"items": [{"subject": "补齐安全审计测试", "creatorName": "工程", "dueTime": "2026-06-13"}]},
        }
        for name, payload in demo_payloads.items():
            (raw / name).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        events = normalize_artifacts(sorted(raw.glob("*.json")))
        paths = write_reports(analyze_events(events, query="DingMemo Demo"), run_dir / "reports")
        print(json.dumps({"run_dir": str(run_dir), "reports": [str(p) for p in paths]}, ensure_ascii=False, indent=2))
        return 0

    return 2


def _plan_to_dict(plan):
    return {
        "mode": plan.mode,
        "query": plan.query,
        "days": plan.days,
        "limit": plan.limit,
        "commands": [spec.__dict__ for spec in plan.commands],
    }
