import json

from dingmemo.workos_core import build_workos_workspace


def _write(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def test_workspace_extracts_projects_people_evidence_actions(tmp_path):
    reports = tmp_path / "reports"
    _write(reports / "professional_audit.json", {
        "executive_findings": ["风险已经成片出现"],
        "evidence_table": [{"source_type": "group", "source_name": "项目群", "actor": "张三", "text": "生产报错，需要回归", "project": "项目A", "signal": "risk", "raw_ref": "raw/a.json"}],
        "projects": [{"name": "项目A", "status": "风险处理中", "evidence_count": 8, "people": ["张三"], "risks": [], "actions": []}],
        "people_load": [{"name": "张三", "evidence": 6, "risks": 1, "actions": 2, "projects": ["项目A"]}],
    })
    _write(reports / "actionable_workpack.json", {
        "top_actions": [{"priority": "高", "project": "项目A", "owner": "张三", "title": "确认生产报错影响", "next_action": "给出修复时间", "due_hint": "今天", "evidence": "项目群：生产报错", "source": "boss"}],
        "message_drafts": [],
        "todo_drafts": [],
    })
    _write(reports / "narrative_summary.json", {"top_conclusions": [{"title": "结论 1", "conclusion": "项目A 有风险", "next_action": "收敛 owner", "evidence": ["risk_count=1"]}]})
    _write(reports / "run_evaluation.json", {"score": 86, "data_quality_score": 80})

    workspace = build_workos_workspace(tmp_path)

    assert workspace.summary["projects"] == 1
    assert workspace.summary["people"] == 1
    assert workspace.summary["actions"] == 1
    assert workspace.projects[0].name == "项目A"
    assert workspace.people[0].name == "张三"
    assert workspace.actions[0].status == "草稿"
    assert workspace.evidence[0].text == "生产报错，需要回归"


def test_workspace_filters_noisy_attachment_ids(tmp_path):
    reports = tmp_path / "reports"
    _write(reports / "professional_audit.json", {
        "evidence_table": [
            {"source_type": "group", "source_name": "项目群", "actor": "张三", "text": "[图片消息](mediaId=abc) prod 生产报错", "project": "项目A", "signal": "risk"},
            {"source_type": "group", "source_name": "闲聊群", "actor": "李四", "text": "有问题吗", "project": "项目B", "signal": "context"},
        ],
        "projects": [],
        "people_load": [],
    })

    workspace = build_workos_workspace(tmp_path)

    assert len(workspace.evidence) == 1
    assert "mediaId" not in workspace.evidence[0].text
    assert workspace.evidence[0].text == "图片证据prod 生产报错"


def test_workspace_applies_persisted_action_status(tmp_path):
    reports = tmp_path / "reports"
    _write(reports / "professional_audit.json", {"evidence_table": [], "projects": [], "people_load": []})
    _write(reports / "actionable_workpack.json", {
        "top_actions": [{"priority": "高", "project": "项目A", "owner": "张三", "title": "确认生产报错影响", "next_action": "给出修复时间"}],
    })

    workspace = build_workos_workspace(tmp_path, {"act-1": {"status": "进行中", "note": "已确认", "updated_at": "2026-06-13T00:00:00+00:00"}})

    assert workspace.actions[0].status == "进行中"
    assert workspace.actions[0].note == "已确认"
    assert workspace.health["open_actions"] == 1
