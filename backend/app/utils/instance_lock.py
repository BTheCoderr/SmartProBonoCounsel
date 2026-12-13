"""Shared POSIX instance-lock primitives for the server and offline tools."""

import os
import stat
from pathlib import Path
from typing import TextIO


def instance_lock_path(upload_dir: str | os.PathLike[str]) -> Path:
    """Resolve the configured data directory, not the upload symlink target."""
    return Path(upload_dir).parent.resolve() / ".instance.lock"


def open_instance_lock(path: Path, *, shared: bool = False) -> TextIO:
    """Acquire a nonblocking lock without following symlinks or truncating files."""
    import fcntl

    fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise OSError("Instance lock must be a regular file")
        mode = fcntl.LOCK_SH if shared else fcntl.LOCK_EX
        fcntl.flock(fd, mode | fcntl.LOCK_NB)
        return os.fdopen(fd, "r+")
    except BaseException:
        os.close(fd)
        raise
