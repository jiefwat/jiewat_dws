from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List

from .signals import clean_business_text, concrete_next_step, is_weak_business_signal, load_json


@dataclass
class EvidenceRecord:
    id: str
    source_type: str
    source_name: str
    actor: str
    text: str
    project: str
    signal: str
    raw_ref: str = ""


@dataclass
class EntityRecord:
    id: str
    kind: str
    name: str
    status: str
    score: int = 0
    evidence_count: int = 0
    risk_count: int = 0
    action_count: int = 0
    people: List[str] = field(default_factory=list)
    projects: List[str] = field(default_factory=list)
    next_step: str = ""


@dataclass
class InsightRecord:
    id: str
    title: str
    conclusion: str
    next_action: str
    evidence: List[str] = field(default_factory=list)
    confidence: int = 0


@dataclass
class ActionRecord:
    id: str
    title: str
    owner: str
    project: str
    priority: str
    status: str
    next_action: str
    due_hint: str
    evidence: str
    source: str = ""
    note: str = ""
    updated_at: str = ""


@dataclass
class WorkOSWorkspace:
    run_dir: str
    summary: Dict[str, int]
    health: Dict[str, int]
    today: List[InsightRecord]
    projects: List[EntityRecord]
    people: List[EntityRecord]
    evidence: List[EvidenceRecord]
    actions: List[ActionRecord]
    briefings: List[InsightRecord]


def build_workos_workspace(run_dir: Path, action_states: Dict[str, Dict[str, Any]] = None) -> WorkOSWorkspace:
    run_dir = Path(run_dir)
    reports = run_dir / "reports"
    audit = load_json(reports / "professional_audit.json")
    project_entities = load_json(reports / "project_entities.json")
    person_graph = load_json(reports / "person_graph.json")
    narrative = load_json(reports / "narrative_summary.json")
    workpack = load_json(reports / "actionable_workpack.json")
    boss = load_json(reports / "boss_workbench.json")
    employee = load_json(reports / "employee_workbench.json")
    evaluation = load_json(reports / "run_evaluation.json")

    evidence = _build_evidence(audit.get("evidence_table", []))
    projects = _build_projects(audit, project_entities, workpack, boss)
    people = _build_people(audit, person_graph)
    actions = _apply_action_states(_build_actions(workpack, boss), action_states or {})
    today = _build_today(narrative, employee, boss, actions)
    briefings = _build_briefings(narrative, boss, evaluation)
    health = {
        "quality_score": int(evaluation.get("score") or 0),
        "data_quality_score": int(evaluation.get("data_quality_score") or 0),
        "evidence_count": len(evidence),
        "open_actions": len([a for a in actions if a.status != "已关闭"]),
        "high_priority_actions": len([a for a in actions if a.priority == "高"]),
    }
    summary = {
        "projects": len(projects),
        "people": len(people),
        "evidence": len(evidence),
        "actions": len(actions),
        "insights": len(today),
        "briefings": len(briefings),
        "quality_score": health["quality_score"],
    }
    return WorkOSWorkspace(
        run_dir=str(run_dir),
        summary=summary,
        health=health,
        today=today[:12],
        projects=projects[:30],
        people=people[:40],
        evidence=evidence[:200],
        actions=actions[:80],
        briefings=briefings[:20],
    )


def _build_evidence(rows: List[Dict[str, Any]]) -> List[EvidenceRecord]:
    records: List[EvidenceRecord] = []
    for idx, row in enumerate(rows[:300], start=1):
        text = _ui_text(row.get("text"), 220)
        if is_weak_business_signal(text):
            continue
        records.append(EvidenceRecord(
            id=f"ev-{idx}",
            source_type=str(row.get("source_type") or row.get("source") or "unknown"),
            source_name=clean_business_text(row.get("source_name") or "未知来源", 80),
            actor=clean_business_text(row.get("actor") or "未知", 60),
            text=text,
            project=clean_business_text(row.get("project") or "日常协作", 80),
            signal=str(row.get("signal") or "context"),
            raw_ref=str(row.get("raw_ref") or ""),
        ))
    return records


def _ui_text(value: Any, limit: int) -> str:
    text = clean_business_text(value, limit)
    return text.replace("图片证据 prod", "图片证据prod").replace("图片证据 PROD", "图片证据PROD")


def _build_projects(audit: Dict[str, Any], project_entities: Dict[str, Any], workpack: Dict[str, Any], boss: Dict[str, Any]) -> List[EntityRecord]:
    by_name: Dict[str, EntityRecord] = {}
    for item in audit.get("projects", []) or []:
        name = clean_business_text(item.get("name"), 80)
        if not name:
            continue
        by_name[name] = EntityRecord(
            id=_stable_id("project", name),
            kind="project",
            name=name,
            status=clean_business_text(item.get("status") or "待判断", 80),
            evidence_count=int(item.get("evidence_count") or 0),
            risk_count=len(item.get("risks", []) or []),
            action_count=len(item.get("actions", []) or []),
            people=[clean_business_text(x, 40) for x in (item.get("people", []) or [])[:8]],
            next_step=concrete_next_step(name),
        )
    for item in project_entities.get("projects", []) or []:
        name = clean_business_text(item.get("name"), 80)
        if not name:
            continue
        record = by_name.get(name) or EntityRecord(id=_stable_id("project", name), kind="project", name=name, status="待判断")
        record.status = clean_business_text(item.get("status") or record.status, 80)
        record.score = int(item.get("confidence") or record.score or 0)
        record.evidence_count = max(record.evidence_count, int(item.get("evidence_count") or 0))
        record.risk_count = max(record.risk_count, len(item.get("risks", []) or []))
        record.action_count = max(record.action_count, len(item.get("actions", []) or []))
        if not record.people:
            record.people = [clean_business_text(x, 40) for x in (item.get("people", []) or [])[:8]]
        record.next_step = concrete_next_step(name, (item.get("actions") or [""])[0])
        by_name[name] = record
    for status in workpack.get("project_status", []) or []:
        name = clean_business_text(status.get("project"), 80)
        if name and name in by_name:
            by_name[name].next_step = clean_business_text(status.get("next_action") or by_name[name].next_step, 160)
    for item in boss.get("portfolio", []) or []:
        name = clean_business_text(item.get("name"), 80)
        if name and name in by_name:
            by_name[name].status = clean_business_text(item.get("management_signal") or by_name[name].status, 100)
    return sorted(by_name.values(), key=lambda x: (x.risk_count, x.evidence_count, x.action_count), reverse=True)


def _build_people(audit: Dict[str, Any], person_graph: Dict[str, Any]) -> List[EntityRecord]:
    by_name: Dict[str, EntityRecord] = {}
    for item in audit.get("people_load", []) or []:
        name = clean_business_text(item.get("name"), 60)
        if not name:
            continue
        by_name[name] = EntityRecord(
            id=_stable_id("person", name),
            kind="person",
            name=name,
            status="工作协作画像",
            evidence_count=int(item.get("evidence") or 0),
            risk_count=int(item.get("risks") or 0),
            action_count=int(item.get("actions") or 0),
            projects=[clean_business_text(x, 50) for x in (item.get("projects", []) or [])[:6]],
            next_step=concrete_next_step((item.get("projects") or ["相关事项"])[0]),
        )
    for item in person_graph.get("people", []) or []:
        name = clean_business_text(item.get("name"), 60)
        if not name:
            continue
        record = by_name.get(name) or EntityRecord(id=_stable_id("person", name), kind="person", name=name, status="工作协作画像")
        record.score = int(item.get("score") or record.score or 0)
        record.evidence_count = max(record.evidence_count, len(item.get("evidence", []) or []))
        if not record.projects:
            record.projects = [clean_business_text(x, 50) for x in (item.get("projects", []) or [])[:6]]
        by_name[name] = record
    return sorted(by_name.values(), key=lambda x: (x.risk_count, x.evidence_count, x.score), reverse=True)


def _build_actions(workpack: Dict[str, Any], boss: Dict[str, Any]) -> List[ActionRecord]:
    actions: List[ActionRecord] = []
    for idx, item in enumerate(workpack.get("top_actions", []) or [], start=1):
        title = clean_business_text(item.get("title"), 100)
        if not title or is_weak_business_signal(title):
            continue
        actions.append(ActionRecord(
            id=f"act-{idx}",
            title=title,
            owner=clean_business_text(item.get("owner") or "待指定", 60),
            project=clean_business_text(item.get("project") or "相关事项", 80),
            priority=clean_business_text(item.get("priority") or "中", 20),
            status="草稿",
            next_action=clean_business_text(item.get("next_action") or concrete_next_step(item.get("project") or "相关事项"), 160),
            due_hint=clean_business_text(item.get("due_hint") or "待确认", 40),
            evidence=clean_business_text(item.get("evidence") or "", 160),
            source=clean_business_text(item.get("source") or "workpack", 40),
        ))
    offset = len(actions)
    for idx, item in enumerate(boss.get("execution_controls", []) or [], start=1):
        title = clean_business_text(item.get("issue"), 100)
        if not title or is_weak_business_signal(title):
            continue
        actions.append(ActionRecord(
            id=f"ctrl-{idx + offset}",
            title=title,
            owner=clean_business_text(item.get("owner") or "待指定", 60),
            project=clean_business_text(item.get("project") or "相关事项", 80),
            priority=clean_business_text(item.get("priority") or "高", 20),
            status="待确认",
            next_action=clean_business_text(item.get("closure_standard") or concrete_next_step(item.get("project") or "相关事项"), 160),
            due_hint="今天",
            evidence=clean_business_text(item.get("escalation_path") or "", 160),
            source="boss_control",
        ))
    return actions


def _apply_action_states(actions: List[ActionRecord], states: Dict[str, Dict[str, Any]]) -> List[ActionRecord]:
    for action in actions:
        state = states.get(action.id) or {}
        if state.get("status"):
            action.status = clean_business_text(state.get("status"), 20)
        if state.get("note"):
            action.note = clean_business_text(state.get("note"), 500)
        if state.get("updated_at"):
            action.updated_at = str(state.get("updated_at"))
    return actions


def _build_today(narrative: Dict[str, Any], employee: Dict[str, Any], boss: Dict[str, Any], actions: List[ActionRecord]) -> List[InsightRecord]:
    insights: List[InsightRecord] = []
    for idx, item in enumerate(narrative.get("top_conclusions", []) or [], start=1):
        insights.append(InsightRecord(
            id=f"insight-{idx}",
            title=clean_business_text(item.get("title") or f"结论 {idx}", 80),
            conclusion=clean_business_text(item.get("conclusion") or "", 220),
            next_action=clean_business_text(item.get("next_action") or "", 160),
            evidence=[clean_business_text(x, 80) for x in (item.get("evidence", []) or [])[:4]],
            confidence=80,
        ))
    for idx, item in enumerate(boss.get("boss_questions", []) or [], start=1):
        insights.append(InsightRecord(
            id=f"boss-{idx}",
            title=clean_business_text(item.get("question") or f"老板追问 {idx}", 80),
            conclusion=clean_business_text(item.get("answer") or "", 220),
            next_action=clean_business_text(item.get("next_move") or "", 160),
            evidence=[clean_business_text(x, 80) for x in (item.get("evidence", []) or [])[:3]],
            confidence=78,
        ))
    for idx, action in enumerate(actions[:3], start=1):
        insights.append(InsightRecord(
            id=f"todo-{idx}",
            title=f"今日动作：{action.title}",
            conclusion=f"{action.project} / {action.owner} / {action.priority}",
            next_action=action.next_action,
            evidence=[action.evidence] if action.evidence else [],
            confidence=75,
        ))
    for idx, card in enumerate(employee.get("today_cards", []) or [], start=1):
        if isinstance(card, dict):
            title = clean_business_text(card.get("title") or card.get("name") or "今日卡片", 80)
            text = clean_business_text(card.get("summary") or card.get("text") or card.get("description") or "", 160)
        else:
            title = "今日卡片"
            text = clean_business_text(card, 160)
        if title and text and not is_weak_business_signal(text):
            insights.append(InsightRecord(id=f"card-{idx}", title=title, conclusion=text, next_action="查看证据并确认是否转行动", confidence=70))
    return [x for x in insights if x.conclusion or x.next_action]


def _build_briefings(narrative: Dict[str, Any], boss: Dict[str, Any], evaluation: Dict[str, Any]) -> List[InsightRecord]:
    briefings: List[InsightRecord] = []
    if narrative.get("board_conclusion"):
        briefings.append(InsightRecord(
            id="brief-board",
            title="管理层汇报",
            conclusion=clean_business_text(narrative.get("board_conclusion"), 260),
            next_action="用于早会/周会开场，必要时展开项目状态单。",
            evidence=[f"质量评分 {evaluation.get('score', 0)}/100"],
            confidence=int(evaluation.get("score") or 0),
        ))
    if narrative.get("one_sentence"):
        briefings.append(InsightRecord(
            id="brief-one-sentence",
            title="一句话结论",
            conclusion=clean_business_text(narrative.get("one_sentence"), 240),
            next_action="适合 IM 快速同步。",
            confidence=int(evaluation.get("score") or 0),
        ))
    for idx, line in enumerate(boss.get("board_talk_track", []) or [], start=1):
        text = clean_business_text(line, 220)
        if text:
            briefings.append(InsightRecord(id=f"brief-talk-{idx}", title=f"管理口径 {idx}", conclusion=text, next_action="可加入汇报稿。", confidence=76))
    return briefings


def _stable_id(prefix: str, value: str) -> str:
    safe = "".join(ch if ch.isalnum() else "-" for ch in value.lower()).strip("-")
    return f"{prefix}-{safe[:48] or 'unknown'}"
