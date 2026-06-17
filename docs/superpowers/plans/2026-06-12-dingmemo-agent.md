# DingMemo Agent Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a local, read-first DingTalk work-memory assistant that discovers `dws` capabilities, safely collects scoped artifacts, normalizes them into events, and generates project/person/self reports.

**Architecture:** A Python stdlib CLI wraps `dws` through a policy-guarded subprocess client. Collectors write raw JSON artifacts and audit logs; analyzers convert artifacts into `MemoryEvent` records and Markdown/JSON/HTML reports.

**Tech Stack:** Python 3.9+, pytest, stdlib `argparse`, `subprocess`, `json`, `dataclasses`, `html`, `pathlib`.

---

## File Structure

- `pyproject.toml`: project metadata and pytest configuration.
- `README.md`: user-facing quick start, safety model, commands.
- `src/dingmemo/__main__.py`: module entrypoint.
- `src/dingmemo/cli.py`: argparse CLI and command dispatch.
- `src/dingmemo/dws_client.py`: dws subprocess wrapper and JSON parsing.
- `src/dingmemo/safety.py`: read-only command policy and sensitive-field redaction.
- `src/dingmemo/capabilities.py`: schema to capability matrix conversion.
- `src/dingmemo/collectors.py`: self/person/project collection plans and live execution.
- `src/dingmemo/models.py`: dataclasses for command specs, artifacts, memory events.
- `src/dingmemo/normalize.py`: raw artifact to memory event normalization.
- `src/dingmemo/analyze.py`: evidence aggregation and insight extraction.
- `src/dingmemo/report.py`: Markdown/JSON/HTML report rendering.
- `src/dingmemo/workspace.py`: run directory and file writing helpers.
- `tests/`: pytest suite with fake dws runner and fixture artifacts.

## Tasks

### Task 1: Safety and dws client

- [ ] Write failing tests for command policy allowing read commands and blocking mutation verbs.
- [ ] Implement `SafetyPolicy.assert_allowed` and `redact_sensitive`.
- [ ] Write failing tests for `DwsClient` command construction with `--format json`.
- [ ] Implement `DwsClient.run_json` with audit record creation.

### Task 2: Capability matrix

- [ ] Write failing test converting a sample `dws schema` response to product/tool rows.
- [ ] Implement `build_capability_matrix` and Markdown rendering.
- [ ] Add CLI command `capability-matrix --out artifacts/capabilities`.

### Task 3: Collection planning

- [ ] Write failing tests for `project`, `person`, and `self` collection plans.
- [ ] Implement read-only command specs for contact, aisearch, chat, doc, calendar, minutes, report, todo, oa, mail, attendance.
- [ ] Add `collect --mode --query --days --limit --dry-plan/--live`.

### Task 4: Normalization and analysis

- [ ] Write failing tests for normalizing chat/doc/calendar/todo/report artifacts.
- [ ] Implement `MemoryEvent` normalization and simple evidence scoring.
- [ ] Add analyzer for timeline, people, sources, risks, action suggestions.

### Task 5: Reports and demo

- [ ] Write failing tests for Markdown and HTML report rendering.
- [ ] Implement `analyze --run-dir` and `demo --out runs/demo`.
- [ ] Add README quick start and safety notes.

### Task 6: Verification

- [ ] Run `python3 -m pytest -q`.
- [ ] Run `python3 -m dingmemo doctor`.
- [ ] Run `python3 -m dingmemo capability-matrix --out artifacts/capabilities`.
- [ ] Run `python3 -m dingmemo demo --out runs/demo`.
- [ ] Inspect generated report paths and summarize gaps.
