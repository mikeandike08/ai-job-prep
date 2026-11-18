"""Exit when the desktop launcher dies, so a force-quit never leaves an orphaned engine.

The launcher passes its PID as JOBPREP_PARENT_PID. Normal quits already shut the backend down
via /api/system/shutdown; this covers crashes, `kill`, and Force Quit, where the launcher gets
no chance to clean up.
"""

from __future__ import annotations

import asyncio
import logging
import os
import sys
from collections.abc import Callable

log = logging.getLogger("jobprep")
POLL_SECONDS = 2.0


def process_alive(pid: int) -> bool:
    if sys.platform == "win32":
        import ctypes

        synchronize, wait_timeout = 0x00100000, 0x00000102
        kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
        handle = kernel32.OpenProcess(synchronize, False, pid)
        if not handle:
            return False
        try:
            return kernel32.WaitForSingleObject(handle, 0) == wait_timeout
        finally:
            kernel32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


async def watch_parent(pid: int, on_exit: Callable[[], None]) -> None:
    while True:
        await asyncio.sleep(POLL_SECONDS)
        if not process_alive(pid):
            log.warning("launcher (pid %s) is gone; shutting down", pid)
            on_exit()
            return
