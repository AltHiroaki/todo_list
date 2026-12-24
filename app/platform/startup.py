"""
SlideTasks — Windows スタートアップ登録
レジストリの Run キーに登録/解除する。
"""

import os
import sys

from app.core.utils import get_base_path

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
VALUE_NAME = "SlideTasks"


def _startup_command() -> str:
    """ログイン時に実行するコマンドを返す"""
    if getattr(sys, "frozen", False):
        # exe 版は main.py を同梱しないため、exe だけを起動する
        return f'"{sys.executable}"'
    script = os.path.abspath(os.path.join(get_base_path(), "main.py"))
    return f'"{sys.executable}" "{script}"'


def is_registered() -> bool:
    """スタートアップに登録済みか"""
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            winreg.QueryValueEx(key, VALUE_NAME)
        return True
    except (ImportError, OSError):
        return False


def register() -> bool:
    """スタートアップに登録する。登録済みなら現在のパスで更新する"""
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
            winreg.SetValueEx(key, VALUE_NAME, 0, winreg.REG_SZ, _startup_command())
        return True
    except (ImportError, OSError):
        return False


def unregister() -> bool:
    """スタートアップ登録を解除する"""
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
            winreg.DeleteValue(key, VALUE_NAME)
        return True
    except (ImportError, OSError):
        return False
