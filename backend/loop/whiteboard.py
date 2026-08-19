"""Step 2: WHITEBOARD — sync (simple) or async (complex)."""
from __future__ import annotations
import asyncio
import uuid
from dataclasses import dataclass, field
from typing import Dict, Any, Optional


@dataclass
class Task:
    id: str
    title: str
    perception: Any
    status: str = "queued"  # queued | running | done | failed
    progress: int = 0
    result: Any = None
    error: Optional[str] = None


class Whiteboard:
    def __init__(self):
        self.tasks: Dict[str, Task] = {}

    def new_task_id(self) -> str:
        return f"task_{uuid.uuid4().hex[:12]}"

    async def route_async(self, perception, session, user_input: str,
                          executor_fn) -> str:
        """Spawn a long-running task; return task_id immediately."""
        tid = self.new_task_id()
        task = Task(id=tid, title=user_input[:80], perception=perception)
        self.tasks[tid] = task
        asyncio.create_task(self._run(task, executor_fn, session, user_input))
        return tid

    async def _run(self, task: Task, executor_fn, session, user_input):
        task.status = "running"
        try:
            task.result = await executor_fn(user_input, session)
            task.status = "done"
            task.progress = 100
        except Exception as e:
            task.status = "failed"; task.error = str(e)

    def get(self, tid: str) -> Optional[Task]:
        return self.tasks.get(tid)

    def list_all(self):
        return [t.__dict__ for t in self.tasks.values()]


WHITEBOARD = Whiteboard()
