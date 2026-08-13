"""Early, process-wide suppression for modal Windows native-error dialogs."""
from __future__ import annotations

import os


def suppress_windows_crash_dialogs() -> None:
    """Disable modal fault UI without changing native process exit codes."""
    if os.name != "nt":
        return
    try:
        import ctypes

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.GetErrorMode.restype = ctypes.c_uint
        kernel32.SetErrorMode.argtypes = (ctypes.c_uint,)
        kernel32.SetErrorMode.restype = ctypes.c_uint
        flags = kernel32.GetErrorMode() | 0x0001 | 0x0002 | 0x8000
        kernel32.SetErrorMode(flags)

        try:
            set_thread_error_mode = kernel32.SetThreadErrorMode
        except AttributeError:
            set_thread_error_mode = None
        if set_thread_error_mode is not None:
            set_thread_error_mode.argtypes = (
                ctypes.c_uint,
                ctypes.POINTER(ctypes.c_uint),
            )
            set_thread_error_mode.restype = ctypes.c_bool
            previous = ctypes.c_uint()
            set_thread_error_mode(flags, ctypes.byref(previous))

        try:
            wer_set_flags = kernel32.WerSetFlags
        except AttributeError:
            return
        wer_set_flags.argtypes = (ctypes.c_uint,)
        wer_set_flags.restype = ctypes.c_long
        wer_set_flags(0x0020)  # WER_FAULT_REPORTING_NO_UI
    except (AttributeError, OSError):
        # Error-dialog suppression must never prevent Python from starting.
        return
