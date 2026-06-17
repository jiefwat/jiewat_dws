import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

ALLOWED_ACTION_STATUS = {"草稿", "待确认", "进行中", "已关闭", "已搁置"}


class WorkOSStore:
    def __init__(self, db_path: Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def save_action_state(self, run_id: str, action_id: str, status: str, note: str = "") -> Dict[str, Any]:
        run_id = _required(run_id, "run_id")
        action_id = _required(action_id, "action_id")
        status = _required(status, "status")
        if status not in ALLOWED_ACTION_STATUS:
            raise ValueError(f"unsupported action status: {status}")
        note = str(note or "")[:500]
        updated_at = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                insert into action_state(run_id, action_id, status, note, updated_at)
                values (?, ?, ?, ?, ?)
                on conflict(run_id, action_id) do update set
                    status=excluded.status,
                    note=excluded.note,
                    updated_at=excluded.updated_at
                """,
                (run_id, action_id, status, note, updated_at),
            )
        return {"run_id": run_id, "action_id": action_id, "status": status, "note": note, "updated_at": updated_at}

    def action_states(self, run_id: str) -> Dict[str, Dict[str, Any]]:
        run_id = _required(run_id, "run_id")
        with self._connect() as conn:
            rows = conn.execute(
                "select action_id, status, note, updated_at from action_state where run_id=?",
                (run_id,),
            ).fetchall()
        return {row["action_id"]: dict(row) for row in rows}

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                create table if not exists action_state(
                    run_id text not null,
                    action_id text not null,
                    status text not null,
                    note text not null default '',
                    updated_at text not null,
                    primary key(run_id, action_id)
                )
                """
            )

    def _connect(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn


def action_store_path(root_dir: Path) -> Path:
    return Path(root_dir) / "artifacts" / "workos_state.sqlite"


def _required(value: str, name: str) -> str:
    value = str(value or "").strip()
    if not value:
        raise ValueError(f"{name} is required")
    return value
