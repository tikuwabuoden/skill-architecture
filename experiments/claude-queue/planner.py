"""Select eligible issues without mutating GitHub or starting sessions."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Task:
    state: str
    blocked_by: tuple[int, ...] = ()


def ready(tasks: dict[int, Task], limit: int = 2) -> list[int]:
    """Select a batch from one snapshot. Unknown dependencies stay blocked."""
    busy = sum(task.state in {"go", "running"} for task in tasks.values())
    available = max(0, limit - busy)
    candidates = [
        number for number, task in tasks.items()
        if task.state == "queue" and all(
            dep in tasks and tasks[dep].state == "completed"
            for dep in task.blocked_by
        )
    ]
    return sorted(candidates)[:available]
