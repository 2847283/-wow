# conftest.py（项目根）
import sys, os
from pathlib import Path
import shutil
import uuid

import pytest
sys.path.insert(0, os.path.dirname(__file__))


def _suppress_windows_crash_dialogs() -> None:
    if os.name != "nt":
        return
    import ctypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.GetErrorMode.restype = ctypes.c_uint
    kernel32.SetErrorMode.argtypes = (ctypes.c_uint,)
    kernel32.SetErrorMode.restype = ctypes.c_uint
    kernel32.SetErrorMode(kernel32.GetErrorMode() | 0x0001 | 0x0002 | 0x8000)


_suppress_windows_crash_dialogs()


@pytest.fixture
def tmp_path():
    """Workspace-local temp paths without pytest's Windows ACL mode issue."""
    root = Path(__file__).resolve().parent / ".test-artifacts"
    root.mkdir(exist_ok=True)
    path = root / uuid.uuid4().hex
    path.mkdir()
    try:
        yield path
    finally:
        shutil.rmtree(path, ignore_errors=True)
