"""Project package bootstrap with non-interactive Windows fault handling."""

from src.windows_error_mode import suppress_windows_crash_dialogs


suppress_windows_crash_dialogs()
