import pytest
from PyQt6.QtWidgets import QApplication

from app.auth.errors import AuthRequiredError
from app.ui.windows.completed_log_window import CompletedLogWindow


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


def test_auth_error_is_shown_instead_of_raised(qapp):
    window = CompletedLogWindow(lambda: "@default")

    def fail(**_):
        raise AuthRequiredError()

    window._usecase.execute = fail
    window.refresh_logs()
    assert "再認証" in window.status_label.text()


def test_fetch_failure_is_not_reported_as_empty(qapp):
    window = CompletedLogWindow(lambda: "@default")
    window._usecase.execute = lambda **_: None
    window.refresh_logs()
    assert "取得できませんでした" in window.status_label.text()
