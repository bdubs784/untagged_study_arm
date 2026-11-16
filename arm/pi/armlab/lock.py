"""
One program drives the arm at a time: arm.py, the study's lab mode and answer_spot.py each take this lock before
they talk to the ESP32, and refuse to start while another holds it. Two of them at once could send moves the other
never checked, and they share one cable whose messages would collide.

    from armlab import lock
    lock.acquire("grasp")          ArmError if another program holds it; released when this process ends

It's an OS file lock (flock on the Pi), so a program that crashes or is killed lets go of it by itself: there is no
stale lock to clear by hand. The file just says who has it, for the refusal message.
"""
import os
import time

from .errors import ArmError

LOCK_PATH = os.path.expanduser("~/.untagged_study_arm.lock")
_HELD = {}


def _try_lock(f):
    try:
        import fcntl
        fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        return True
    except ImportError:                                   # Windows (tests on the laptop)
        import msvcrt
        try:
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            return True
        except OSError:
            return False
    except OSError:
        return False


def acquire(who, path=None):
    """Take the arm for this process. ArmError naming the holder if another program has it."""
    path = path or LOCK_PATH
    if path in _HELD:
        return
    f = open(path, "a+")
    if not _try_lock(f):
        try:
            with open(path) as g:
                holder = g.read().strip() or "another program"
        except OSError:
            holder = "another program"
        f.close()
        raise ArmError(f"The arm is in use by {holder}. Only one program may drive it at a time "
                       f"(lock: {path}). Wait for it to finish, or stop it first.")
    try:
        f.seek(0)
        f.truncate()
        f.write(f"{who} (pid {os.getpid()}, since {time.strftime('%H:%M:%S')})\n")
        f.flush()
    except OSError:
        pass                                              # the lock holds even if the note can't be written
    _HELD[path] = f                                       # kept open for the life of the process


def release(path=None):
    """Give the arm back early (normally the process ending does this)."""
    f = _HELD.pop(path or LOCK_PATH, None)
    if f is not None:
        f.close()
