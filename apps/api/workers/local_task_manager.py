from __future__ import annotations

import threading
import uuid
from typing import Any, Callable

from loguru import logger


class TaskStatus:
    PENDING = "PENDING"
    STARTED = "STARTED"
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
            logger.info("Task {} completed successfully.", task_id)
    except Exception as exc:
        with _lock:
            _task_store[task_id]["status"] = TaskStatus.FAILURE
            _task_store[task_id]["error"] = str(exc)
        logger.error("Task {} failed: {}", task_id, exc)


def submit_task(target: Callable, *args: Any, **kwargs: Any) -> str:
    """Submit a function to run in a background thread.

    Returns a task_id that can be polled via get_task_status().
    """
    task_id = uuid.uuid4().hex[:12]

    with _lock:
        _task_store[task_id] = {
            "task_id": task_id,
            "status": TaskStatus.PENDING,
            "result": None,
            "error": None,
        }

    thread = threading.Thread(target=_worker, args=(target, task_id, args, kwargs), daemon=True)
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
            "error": f"Task {task_id} not found.",
        }

    response: dict[str, Any] = {
        "task_id": entry["task_id"],
        "status": entry["status"],
        "ready": entry["status"] in (TaskStatus.SUCCESS, TaskStatus.FAILURE),
    }

    if response["ready"]:
        if entry["status"] == TaskStatus.SUCCESS:
            response["result"] = entry["result"]
        else:
            response["error"] = entry["error"]

    return response



