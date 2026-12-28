"""Import this before `nemo_gym`. It lets Gym 0.7.1 load on Windows, which NVIDIA does not support.

Gym imports two Linux-only modules at start-up. It needs `resource` only to raise the
open-file limit, and `fcntl` only for its optional call recording, which we leave off.
It also prints emoji, which crash a normal Windows console unless output is UTF-8.
"""

import sys
import types


def _no_locks(*_):
    raise NotImplementedError("Gym's call recording needs Linux; the gateway already records every call")


if sys.platform == "win32":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    resource = types.ModuleType("resource")
    resource.RLIMIT_NOFILE, resource.RLIM_INFINITY = 7, -1
    resource.getrlimit = lambda _: (8192, 8192)
    resource.setrlimit = lambda *_: None
    fcntl = types.ModuleType("fcntl")
    fcntl.LOCK_SH, fcntl.LOCK_EX, fcntl.LOCK_NB, fcntl.LOCK_UN = 1, 2, 4, 8
    fcntl.flock = fcntl.lockf = fcntl.fcntl = _no_locks
    sys.modules.setdefault("resource", resource)
    sys.modules.setdefault("fcntl", fcntl)
