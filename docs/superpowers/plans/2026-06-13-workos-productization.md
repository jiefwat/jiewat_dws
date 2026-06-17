# DingMemo Work OS Productization Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Upgrade DingMemo from a report portal into an interactive local Work OS with first-class work objects, role workspaces, evidence drilling, and action tracking.

**Architecture:** Add a focused `workos_core` domain layer that converts existing run reports into `EvidenceRecord`, `EntityRecord`, `InsightRecord`, `ActionRecord`, and `WorkOSWorkspace` view models. Keep existing report generators as export artifacts, while `software_app` becomes the primary interactive shell consuming the Work OS model through `app_state.json` and `/api/app`.

**Tech Stack:** Python dataclasses, existing JSON/HTML rendering helpers, stdlib HTTP server, vanilla JavaScript/CSS, pytest.

---

## File Structure

- Create `src/dingmemo/workos_core.py`: domain objects and builders for evidence, entities, insights, actions, project rooms, people rooms, and dashboard summaries.
- Create `tests/test_workos_core.py`: contract tests for object extraction, weak-signal cleanup, and dashboard counts.
- Modify `src/dingmemo/software_app.py`: add `workspace` to app state, expose richer `/api/app`, replace report-portal navigation with Today / Projects / People / Evidence / Actions / Briefings / Runs / Settings.
- Modify `tests/test_software_app.py`: assert the shell exposes interactive product workspaces and workspace data.
- Modify `docs/superpowers/test.md`: record productization verification commands and residual risks.

## Task 1: Work OS Domain Model

**Files:**
- Create: `src/dingmemo/workos_core.py`
- Test: `tests/test_workos_core.py`

- [ ] **Step 1: Write the failing test**

```python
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `PYTHONPATH=src python3 -m pytest tests/test_workos_core.py -q`

Expected: FAIL with `ModuleNotFoundError: No module named 'dingmemo.workos_core'`.

- [ ] **Step 3: Implement `workos_core.py`**

Implement dataclasses and `build_workos_workspace(run_dir: Path)` that loads existing JSON reports, cleans noisy evidence via `clean_business_text`, and returns bounded lists suitable for UI rendering.

- [ ] **Step 4: Run test to verify it passes**

Run: `PYTHONPATH=src python3 -m pytest tests/test_workos_core.py -q`

Expected: PASS.

## Task 2: Interactive App State

**Files:**
- Modify: `src/dingmemo/software_app.py`
- Modify: `tests/test_software_app.py`

- [ ] **Step 1: Add failing shell assertions**

Extend `tests/test_software_app.py` to assert `build_app_state(...).workspace.summary` exists and rendered HTML contains `今日`, `项目`, `人员`, `证据`, `行动`, `汇报`.

- [ ] **Step 2: Run focused test**

Run: `PYTHONPATH=src python3 -m pytest tests/test_software_app.py -q`

Expected: FAIL because `workspace` is not yet part of `DingMemoAppState`.

- [ ] **Step 3: Integrate Work OS workspace**

Modify `DingMemoAppState` to include `workspace`, build it from the active run, and update navigation to role/product workspaces.

- [ ] **Step 4: Run focused test**

Run: `PYTHONPATH=src python3 -m pytest tests/test_software_app.py tests/test_workos_core.py -q`

Expected: PASS.

## Task 3: Product Shell UI

**Files:**
- Modify: `src/dingmemo/software_app.py`

- [ ] **Step 1: Replace report-portal views with workspaces**

Implement Today / Projects / People / Evidence / Actions / Briefings / Runs / Settings render functions in vanilla JS. Each view must have clickable cards, an evidence drawer, and links back to generated reports.

- [ ] **Step 2: Verify no static-report regression**

Run: `PYTHONPATH=src python3 -m pytest tests/test_software_app.py -q`

Expected: PASS and HTML contains both interactive workspaces and result links.

## Task 4: Regenerate and Verify Current Run

**Files:**
- Modify: `docs/superpowers/test.md`
- Generated: `app/workos.html`, `app/app_state.json`

- [ ] **Step 1: Regenerate app**

Run: `PYTHONPATH=src python3 -m dingmemo app-build --active-run runs/20260613-104926-self-self --out app`

Expected: JSON output lists `app_state.json`, `index.html`, and `workos.html`.

- [ ] **Step 2: Run full verification**

Run:

```bash
PYTHONPATH=src python3 -m pytest -q
PYTHONPATH=src python3 -m compileall -q src
node --check /tmp/dingmemo_app.js
```

Expected: all pass.

- [ ] **Step 3: Browser acceptance**

Open `http://127.0.0.1:8766/app/workos.html` and verify Today / Projects / People / Evidence / Actions / Briefings are visible and console has no errors.

