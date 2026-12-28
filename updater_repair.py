"""One-time bridge for Cutroom 2.7.x installations whose updater has the old package allowlist."""
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from datetime import datetime
from pathlib import Path

REPO = "alihisham91-hub/Cutroom"
COMMIT = "db919ff58e9655bc2f02770085d9227a420b0e73"
SOURCE = f"https://raw.githubusercontent.com/{REPO}/{COMMIT}/cutroom/maintenance.py"
EXPECTED_GIT_BLOB = "3240e32a74835c74f4a7ed83eeb37c62f89e638e"
LIMIT = 2 * 1024 * 1024


def git_blob_sha(data):
    header = b"blob " + str(len(data)).encode("ascii") + b"\\0"
    return hashlib.sha1(header + data).hexdigest()


def safe_file(path):
    path = Path(path)
    for item in [*reversed(path.parents), path]:
        if not item.exists():
            continue
        if item.is_symlink():
            raise RuntimeError("Refusing a linked path: " + str(item))
        if item.is_file() and getattr(item.stat(), "st_nlink", 1) != 1:
            raise RuntimeError("Refusing a hard-linked file: " + str(item))


def atomic_write(path, data):
    safe_file(path)
    fd, name = tempfile.mkstemp(prefix=".cutroom-repair-", dir=str(path.parent))
    tmp = Path(name)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(str(tmp), str(path))
    finally:
        try:
            tmp.unlink()
        except FileNotFoundError:
            pass


def main():
    if os.name != "nt" or sys.maxsize <= 2**32:
        raise RuntimeError("Run this repair on 64-bit Windows.")
    local = os.environ.get("LOCALAPPDATA")
    if not local:
        raise RuntimeError("Windows LOCALAPPDATA is unavailable.")
    root = Path(local) / "Cutroom"
    safe_file(root)
    if not root.is_dir():
        raise RuntimeError("Cutroom installation not found at " + str(root))
    if not (root / "Premiere" / "manifest.json").is_file():
        raise RuntimeError("Cutroom installation is incomplete.")
    if not (root / ".runtime" / "Scripts" / "python.exe").is_file():
        raise RuntimeError("Cutroom's bundled Python runtime is missing.")
    if not (root / "port.txt").is_file() or not (root / "pairing.key").is_file():
        raise RuntimeError("Cutroom connection files are missing. Nothing was changed.")

    import socket
    try:
        port = int((root / "port.txt").read_text(encoding="ascii").strip())
        if not 1024 <= port <= 65535:
            raise ValueError()
    except Exception:
        raise RuntimeError("Cutroom port configuration is invalid. Nothing was changed.")
    with socket.socket() as probe:
        probe.settimeout(1)
        if probe.connect_ex(("127.0.0.1", port)) == 0:
            raise RuntimeError("Close the Cutroom background engine before running this repair.")

