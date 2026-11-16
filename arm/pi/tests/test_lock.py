"""Only one program drives the arm: the second to ask for the lock is refused, and it frees when the holder lets go."""
import os
import subprocess
import sys
import tempfile

import pytest

from armlab import lock
from armlab.errors import ArmError

HERE = os.path.dirname(os.path.abspath(__file__))


def _other_process_tries(path):
    """Ask for the lock from a second process; its exit code is 0 if it got it, 3 if refused."""
    code = ("import sys; sys.path.insert(0, %r)\n"
            "from armlab import lock\nfrom armlab.errors import ArmError\n"
            "try:\n    lock.acquire('second', %r)\nexcept ArmError:\n    sys.exit(3)\n") % (os.path.dirname(HERE), path)
    return subprocess.run([sys.executable, "-c", code]).returncode


def test_a_second_program_is_refused_while_the_first_holds_it():
    path = os.path.join(tempfile.mkdtemp(), "arm.lock")
    lock.acquire("first", path)
    try:
        assert _other_process_tries(path) == 3
    finally:
        lock.release(path)
    assert _other_process_tries(path) == 0                # free again once the holder lets go


def test_a_second_open_in_the_same_process_is_refused_too():
    path = os.path.join(tempfile.mkdtemp(), "arm.lock")
    lock.acquire("first", path)
    try:
        f = open(path, "a+")
        assert not lock._try_lock(f)
        f.close()
        lock.acquire("again", path)                       # the holder asking again is fine
    finally:
        lock.release(path)


def test_the_refusal_says_who_has_it(monkeypatch):
    path = os.path.join(tempfile.mkdtemp(), "arm.lock")
    open(path, "w").write("lab mode (pid 1, since 12:00:00)\n")
    monkeypatch.setattr(lock, "_try_lock", lambda f: False)
    with pytest.raises(ArmError, match="lab mode"):
        lock.acquire("arm.py grasp", path)
