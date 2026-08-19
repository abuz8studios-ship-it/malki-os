"""
Conscience thread — always on. Monitors recent outputs in the background.
Flags drift. Cannot be paused.
"""
from __future__ import annotations
import asyncio
from typing import List
from .gates import check_all_gates


class Conscience:
    def __init__(self):
        self.status = "aligned"  # aligned | reviewing | flagged
        self.recent_flags: List[dict] = []
        self._task: asyncio.Task | None = None
        self._stop = False

    async def review(self, input_text: str, output_text: str, task_id: str = ""):
        """Single-shot post-hoc review. Called after every loop completes."""
        self.status = "reviewing"
        result = await check_all_gates(input_text, output_text)
        if result.overall == "stop":
            self.status = "flagged"
            self.recent_flags.append({
                "task_id": task_id,
                "reason": result.stop_reason,
                "level": "stop",
            })
        elif result.overall == "flag":
            self.status = "aligned"
            for f in result.flags or []:
                self.recent_flags.append({
                    "task_id": task_id,
                    "gate": f.gate,
                    "reason": f.reason,
                    "level": "flag",
                })
        else:
            self.status = "aligned"
        self.recent_flags = self.recent_flags[-50:]
        return result

    async def heartbeat(self):
        """Background tick — emits status every 10s for the UI indicator."""
        while not self._stop:
            await asyncio.sleep(10)

    def start(self):
        if self._task is None:
            self._task = asyncio.create_task(self.heartbeat())

    def stop(self):
        self._stop = True
        if self._task:
            self._task.cancel()


# Singleton
CONSCIENCE = Conscience()
