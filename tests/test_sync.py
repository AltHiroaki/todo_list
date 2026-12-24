from datetime import date, datetime, timezone

from app.application.usecases.load_completed_log import LoadCompletedLogUseCase
from app.application.usecases.refresh_on_show import RefreshOnShowUseCase
from app.domain.models import AppSyncState, TaskItem, TaskListItem, TaskStatus
from app.infrastructure.cache.json_cache import JsonCache
from app.infrastructure.google.tasks_gateway import GoogleTasksGateway
from app.services import daily_reset
from app.services.sync_worker import SyncWorker


class FakeRequest:
    def __init__(self, response):
        self.response = response

    def execute(self):
        if isinstance(self.response, Exception):
            raise self.response
        return self.response


class FakeService:
    """実際の API と同じく、maxResults を省略すると20件ずつ返す"""

    def __init__(self, items, fail_on_page=None):
        self.items = items
        self.fail_on_page = fail_on_page

    def tasks(self):
        return self

    def list(self, maxResults=20, pageToken=None, **_):
        start = int(pageToken or 0)
        if self.fail_on_page == start // maxResults:
            return FakeRequest(RuntimeError("network"))
        response = {"items": self.items[start:start + maxResults]}
        if start + maxResults < len(self.items):
            response["nextPageToken"] = str(start + maxResults)
        return FakeRequest(response)


class FakeAuth:
    def __init__(self, service):
        self.service = service

    def get_service(self):
        return self.service


class StubGateway:
    def __init__(self, tasklists, tasks):
        self.tasklists = tasklists
        self.tasks = tasks

    def is_available(self):
        return True

    def list_tasklists(self):
        return self.tasklists

    def list_tasks(self, **_):
        return self.tasks

    def list_completed(self, **_):
        return self.tasks


def raw_items(count):
    return [{"id": f"t{i}", "title": f"task {i}"} for i in range(count)]


def task(task_id="t1", completed=None):
    status = TaskStatus.COMPLETED if completed is not None else TaskStatus.NEEDS_ACTION
    return TaskItem(id=task_id, title=task_id, status=status, tasklist_id="@default", completed=completed)


def test_list_tasks_reads_every_page():
    gateway = GoogleTasksGateway(FakeAuth(FakeService(raw_items(250))))
    assert len(gateway.list_tasks()) == 250


def test_list_tasks_returns_none_when_a_later_page_fails():
    gateway = GoogleTasksGateway(FakeAuth(FakeService(raw_items(250), fail_on_page=1)))
    assert gateway.list_tasks() is None


def test_refresh_uses_cache_when_only_tasks_fail(tmp_path):
    cache = JsonCache(str(tmp_path))
    lists = [TaskListItem(id="@default", title="ToDo")]
    RefreshOnShowUseCase(StubGateway(lists, [task()]), cache).execute()

    result = RefreshOnShowUseCase(StubGateway(lists, None), cache).execute()

    assert result.state == AppSyncState.OFFLINE_READONLY
    assert [t.id for t in result.tasks] == ["t1"]


def test_refresh_accepts_an_empty_list(tmp_path):
    result = RefreshOnShowUseCase(StubGateway([], []), JsonCache(str(tmp_path))).execute()
    assert result.state == AppSyncState.IDLE


def test_completed_at_is_stored_in_local_time_for_new_tasks(temp_db):
    completed = "2026-01-01T23:30:00.000Z"
    SyncWorker()._apply_remote_tasks([task(completed=completed)], AppSyncState.IDLE, "@default")

    expected = datetime(2026, 1, 1, 23, 30, tzinfo=timezone.utc).astimezone().replace(tzinfo=None)
    assert temp_db.get_all_tasks()[0]["completed_at"] == expected.isoformat()


def test_daily_reset_keeps_the_previous_days_done_count(temp_db):
    temp_db.add_task("done", completed_at="2026-01-01T21:00:00", is_done=1)
    temp_db.add_task("open")

    daily_reset._perform_reset(date(2026, 1, 1))

    log = temp_db.get_logs_in_range(date(2026, 1, 1), date(2026, 1, 1))[0]
    assert (log["total_count"], log["done_count"]) == (2, 1)


def test_completed_log_sorts_tasks_without_a_date():
    tasks = [task("no-date", completed=""), task("dated", completed="2026-01-01T00:00:00.000Z")]
    entries = LoadCompletedLogUseCase(StubGateway([], tasks)).execute("@default", 30)
    assert [e.task_id for e in entries] == ["dated", "no-date"]
