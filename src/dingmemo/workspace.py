from datetime import datetime
from pathlib import Path


def make_run_dir(base: Path, mode: str, query: str = "") -> Path:
    safe_query = "".join(ch if ch.isalnum() else "-" for ch in (query or "self"))[:40].strip("-") or "self"
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    path = Path(base) / f"{stamp}-{mode}-{safe_query}"
    path.mkdir(parents=True, exist_ok=True)
    return path
