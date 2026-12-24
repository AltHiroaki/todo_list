from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

from app.infrastructure.google.tasks_gateway import GoogleTasksGateway


@dataclass(slots=True)
class CompletedLogEntry:
    task_id: str
    title: str
    completed_raw: str
    notes: str


# API の日時はタイムゾーン付きなので、比較できるように下限値にも付けておく
_OLDEST = datetime.min.replace(tzinfo=timezone.utc)


def _parse_completed(value: str) -> datetime:
    if not value:
        return _OLDEST
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return _OLDEST
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


class LoadCompletedLogUseCase:
    def __init__(self, gateway: GoogleTasksGateway):
        self.gateway = gateway

    def execute(self, tasklist_id: str, days: int) -> list[CompletedLogEntry] | None:
        """取得に失敗した場合は None を返す。"""
        tasks = self.gateway.list_completed(tasklist_id=tasklist_id, days=days)
        if tasks is None:
            return None
        tasks.sort(key=lambda item: _parse_completed(item.completed or ""), reverse=True)
        return [
            CompletedLogEntry(
                task_id=item.id,
                title=item.title,
                completed_raw=item.completed or "",
                notes=item.notes or "",
            )
            for item in tasks
        ]

