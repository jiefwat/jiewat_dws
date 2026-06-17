from dingmemo.workos_store import WorkOSStore


def test_store_persists_action_status(tmp_path):
    store = WorkOSStore(tmp_path / "workos.sqlite")

    state = store.save_action_state("runs/demo", "act-1", "进行中", "已确认 owner")
    loaded = store.action_states("runs/demo")

    assert state["status"] == "进行中"
    assert loaded["act-1"]["note"] == "已确认 owner"
    assert loaded["act-1"]["updated_at"]


def test_store_rejects_unknown_action_status(tmp_path):
    store = WorkOSStore(tmp_path / "workos.sqlite")

    try:
        store.save_action_state("runs/demo", "act-1", "乱填", "")
    except ValueError as exc:
        assert "unsupported action status" in str(exc)
    else:
        raise AssertionError("expected ValueError")
