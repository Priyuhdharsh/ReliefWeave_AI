"""Runs the RAGAS evaluation in the background and tracks its progress.

State is kept in memory, so it belongs to one server process. That is fine for a single
backend; with several workers each would track its own runs, and the saved report on
disk would be the only shared result.
"""

from __future__ import annotations

import logging
import threading
from datetime import datetime, timezone

from src.evaluation.ragas_evaluation import EvaluationSetupError, run_evaluation

logger = logging.getLogger(__name__)

_lock = threading.Lock()
_state = {
    "status": "idle",  # idle | running | completed | failed
    "started_at": None,
    "finished_at": None,
    "error": None,
    "progress": {"done": 0, "total": 0},
}


def get_state() -> dict:
    with _lock:
        return {**_state, "progress": dict(_state["progress"])}


def reset_state() -> None:
    """For tests."""
    with _lock:
        _state.update(
            status="idle", started_at=None, finished_at=None, error=None,
            progress={"done": 0, "total": 0},
        )


def _set_progress(done: int, total: int) -> None:
    with _lock:
        _state["progress"] = {"done": done, "total": total}


def _worker(limit: int | None) -> None:
    try:
        run_evaluation(limit=limit, progress=_set_progress)
        outcome, error = "completed", None
    except EvaluationSetupError as exc:
        outcome, error = "failed", str(exc)
    except Exception:
        logger.exception("RAGAS evaluation failed")
        outcome, error = "failed", "The evaluation failed. Check the server log for details."

    with _lock:
        _state.update(
            status=outcome,
            error=error,
            finished_at=datetime.now(timezone.utc).isoformat(),
        )


def start_run(limit: int | None = None) -> bool:
    """Start a run. Returns False if one is already running."""
    with _lock:
        if _state["status"] == "running":
            return False
        _state.update(
            status="running",
            started_at=datetime.now(timezone.utc).isoformat(),
            finished_at=None,
            error=None,
            progress={"done": 0, "total": 0},
        )
    threading.Thread(target=_worker, args=(limit,), name="ragas-evaluation", daemon=True).start()
    return True
