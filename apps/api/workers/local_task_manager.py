from __future__ import annotations

import threading
import traceback
import uuid
from typing import Any, Callable

from loguru import logger


class TaskStatus:
    PENDING = "PENDING"
    STARTED = "STARTED"
    PROGRESS = "PROGRESS"
    SUCCESS = "SUCCESS"
    FAILURE = "FAILURE"


_task_store: dict[str, dict[str, Any]] = {}
_lock = threading.Lock()


def _worker(target: Callable, task_id: str, args: tuple, kwargs: dict) -> None:
    """Run the task in a background thread and store the result."""
    try:
        with _lock:
            _task_store[task_id]["status"] = TaskStatus.STARTED

        result = target(*args, **kwargs)

        with _lock:
            _task_store[task_id]["status"] = TaskStatus.SUCCESS
            _task_store[task_id]["result"] = result
            _task_store[task_id]["progress"] = 100
            _task_store[task_id]["stage"] = "done"
            logger.info("Task {} completed successfully.", task_id)
    except Exception as exc:
        tb = traceback.format_exc()
        with _lock:
            _task_store[task_id]["status"] = TaskStatus.FAILURE
            _task_store[task_id]["error"] = f"{exc}\n{tb}"
            _task_store[task_id]["stage"] = "failed"
        logger.error("Task {} failed: {}\n{}", task_id, exc, tb)


def _make_progress_callback(task_id: str) -> Callable[[int, str], None]:
    """Create a progress callback that updates the task store."""
    def _cb(percent: int, stage: str) -> None:
        with _lock:
            entry = _task_store.get(task_id)
            if entry:
                entry["progress"] = max(0, min(100, int(percent)))
                entry["stage"] = stage
                entry["status"] = TaskStatus.PROGRESS
    return _cb


def submit_task(target: Callable, *args: Any, **kwargs: Any) -> str:
    """Submit a function to run in a background thread.

    Returns a task_id that can be polled via get_task_status().
    """
    task_id = uuid.uuid4().hex[:12]

    with _lock:
        _task_store[task_id] = {
            "task_id": task_id,
            "status": TaskStatus.PENDING,
            "progress": 0,
            "stage": "queued",
            "result": None,
            "error": None,
        }

    # Inject progress callback into kwargs
    kwargs_with_progress = dict(kwargs)
    kwargs_with_progress["progress_callback"] = _make_progress_callback(task_id)

    thread = threading.Thread(
        target=_worker,
        args=(target, task_id, args, kwargs_with_progress),
        daemon=True,
    )
    thread.start()

    return task_id


def get_task_status(task_id: str) -> dict[str, Any]:
    """Return the current status and (if ready) result of a task."""
    with _lock:
        entry = _task_store.get(task_id)

    if entry is None:
        return {
            "task_id": task_id,
            "status": "NOT_FOUND",
            "ready": False,
            "progress": 0,
            "stage": "not_found",
            "error": f"Task {task_id} not found.",
        }

    response: dict[str, Any] = {
        "task_id": entry["task_id"],
        "status": entry["status"],
        "progress": entry.get("progress", 0),
        "stage": entry.get("stage", ""),
        "ready": entry["status"] in (TaskStatus.SUCCESS, TaskStatus.FAILURE),
    }

    if response["ready"]:
        if entry["status"] == TaskStatus.SUCCESS:
            response["result"] = entry["result"]
        else:
            response["error"] = entry["error"]

    return response
