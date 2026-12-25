"""Atomic single-file publication with cleanup on error (R6).

POSIX: write-to-same-directory tempfile, `fsync`, `os.replace`,
parent-directory `fsync`. Windows: use `MoveFileExW` with the
`MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH` flags plus
`FlushFileBuffers` on the source handle before the move.

Any exception during staging or replacement guarantees that the tempfile is
removed before we re-raise.
"""

from __future__ import annotations

import os
import secrets
import sys
import tempfile
from contextlib import suppress
from pathlib import Path
from stat import S_IMODE

_IS_WINDOWS = sys.platform == "win32"


def _fsync_parent_dir(path: Path) -> None:
    if _IS_WINDOWS:
        return
    fd = os.open(str(path.parent), os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _write_replace_posix(target: Path, data: bytes) -> None:
    parent = target.parent
    parent.mkdir(parents=True, exist_ok=True)
    # Not `mkstemp`: it always creates 0600, which the rename would publish.
    # A replaced file keeps its permissions, a new one follows the umask.
    existing_mode = S_IMODE(target.stat().st_mode) if target.exists() else None
    tmp = target.with_name(f"{target.name}.{secrets.token_hex(8)}.tmp")
    fd = os.open(
        tmp,
        os.O_WRONLY | os.O_CREAT | os.O_EXCL,
        0o666 if existing_mode is None else 0o600,
    )
    try:
        with os.fdopen(fd, "wb") as fh:
            if existing_mode is not None:
                os.chmod(tmp, existing_mode)
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(str(tmp), str(target))
    except BaseException:
        with suppress(FileNotFoundError):
            tmp.unlink()
        raise
    _fsync_parent_dir(target)


def _write_replace_windows(target: Path, data: bytes) -> None:
    """Atomically replace a file on Windows with write-through semantics."""
    import ctypes
    import msvcrt
    from ctypes import wintypes
    from typing import Any, cast

    ctypes_api = cast(Any, ctypes)
    msvcrt_api = cast(Any, msvcrt)

    parent = target.parent
    parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(
        prefix=target.name + ".",
        suffix=".tmp",
        dir=str(parent),
    )
    tmp = Path(tmp_path)
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
            fh.flush()
            # Python's msvcrt wrapper calls the CRT selected for this Python
            # build and returns the pointer-sized native handle as an int.
            handle = msvcrt_api.get_osfhandle(fh.fileno())

            flush_file_buffers = ctypes_api.windll.kernel32.FlushFileBuffers
            flush_file_buffers.argtypes = [wintypes.HANDLE]
            flush_file_buffers.restype = wintypes.BOOL
            try:
                native_handle = wintypes.HANDLE(handle)
            except (OverflowError, TypeError, ValueError):
                raise ctypes_api.WinError() from None
            if not flush_file_buffers(native_handle):
                raise ctypes_api.WinError()
        MOVEFILE_REPLACE_EXISTING = 0x1
        MOVEFILE_WRITE_THROUGH = 0x8
        move_file_ex = ctypes_api.windll.kernel32.MoveFileExW
        move_file_ex.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD]
        move_file_ex.restype = wintypes.BOOL
        result = move_file_ex(
            ctypes.c_wchar_p(str(tmp)),
            ctypes.c_wchar_p(str(target)),
            MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH,
        )
        if not result:
            raise ctypes_api.WinError()
    except BaseException:
        with suppress(FileNotFoundError):
            tmp.unlink()
        raise


def write_replace(target: Path, data: bytes) -> None:
    """Publish `data` to `target` atomically."""
    if _IS_WINDOWS:
        _write_replace_windows(target, data)
    else:
        _write_replace_posix(target, data)
