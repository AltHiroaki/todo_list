import sys
from contextlib import nullcontext
from types import SimpleNamespace

import pytest

from app.platform import startup


@pytest.fixture
def registry(monkeypatch):
    values = {}

    def query(_key, name):
        if name not in values:
            raise FileNotFoundError(name)
        return values[name], 1

    fake = SimpleNamespace(
        HKEY_CURRENT_USER=0,
        KEY_SET_VALUE=0,
        REG_SZ=1,
        OpenKey=lambda *args: nullcontext("key"),
        QueryValueEx=query,
        SetValueEx=lambda _key, name, _reserved, _type, value: values.__setitem__(name, value),
        DeleteValue=lambda _key, name: values.pop(name),
    )
    monkeypatch.setitem(sys.modules, "winreg", fake)
    return values


def test_register_and_unregister_are_reflected(registry):
    assert not startup.is_registered()
    assert startup.register()
    assert startup.is_registered()
    assert startup.unregister()
    assert not startup.is_registered()


def test_frozen_app_registers_only_the_exe(registry, monkeypatch):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", r"C:\SlideTasks\SlideTasks.exe")
    startup.register()
    assert registry["SlideTasks"] == r'"C:\SlideTasks\SlideTasks.exe"'
