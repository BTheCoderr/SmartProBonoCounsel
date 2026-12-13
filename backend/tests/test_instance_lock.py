"""Test real POSIX locks, including symlinked upload directories."""

import os
import subprocess
import sys

import pytest

from app.utils.instance_lock import instance_lock_path, open_instance_lock

pytestmark = pytest.mark.skipif(os.name != "posix", reason="POSIX file locks")


def test_upload_symlink_uses_configured_parent(tmp_path):
    data = tmp_path / "data"
    data.mkdir()
    other = tmp_path / "other"
    other.mkdir()
    uploads = data / "uploads"
    uploads.symlink_to(other, target_is_directory=True)
    assert instance_lock_path(uploads) == data / ".instance.lock"
    assert instance_lock_path(uploads) != uploads.resolve().parent / ".instance.lock"


@pytest.mark.parametrize("shared", [False, True])
def test_server_lock_blocks_offline_process(tmp_path, shared):
    path = instance_lock_path(tmp_path / "uploads")
    code = (
        "import sys; from pathlib import Path; "
        "from app.utils.instance_lock import open_instance_lock; "
        "open_instance_lock(Path(sys.argv[1])).close()"
    )
    with open_instance_lock(path, shared=shared):
        result = subprocess.run([sys.executable, "-c", code, str(path)],
                                capture_output=True, timeout=10)
        assert result.returncode != 0
        assert b"BlockingIOError" in result.stderr
    result = subprocess.run([sys.executable, "-c", code, str(path)],
                            capture_output=True, timeout=10)
    assert result.returncode == 0, result.stderr


def test_shared_workers_can_coexist(tmp_path):
    path = instance_lock_path(tmp_path / "uploads")
    with open_instance_lock(path, shared=True), open_instance_lock(path, shared=True):
        with pytest.raises(BlockingIOError):
            open_instance_lock(path)


def test_lock_file_symlink_is_refused(tmp_path):
    path = instance_lock_path(tmp_path / "uploads")
    target = tmp_path / "untouched"
    target.write_text("preserve")
    path.symlink_to(target)
    with pytest.raises(OSError):
        open_instance_lock(path)
    assert target.read_text() == "preserve"
