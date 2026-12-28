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

    tasklist = Path(os.environ.get("WINDIR", r"C:\\Windows")) / "System32" / "tasklist.exe"
    if tasklist.is_file():
        result = subprocess.run(
            [str(tasklist), "/FI", "IMAGENAME eq Adobe Premiere Pro.exe", "/FO", "CSV", "/NH"],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=20
        )
        if b"adobe premiere pro.exe" in result.stdout.lower():
            raise RuntimeError("Save your work and fully close Premiere before running this repair.")
    if b"background.py" in subprocess.check_output(
        [str(tasklist), "/FI", "IMAGENAME eq pythonw.exe", "/FO", "CSV", "/NH"],
        stderr=subprocess.DEVNULL, timeout=20
    ).lower():
        raise RuntimeError("Close Cutroom's background engine first, then run this repair again.")

    manifest = json.loads((root / "Premiere" / "manifest.json").read_text(encoding="utf-8-sig"))
    current = manifest.get("version", "")
    if current not in ("2.7.0", "2.7.1", "2.7.2") and not current.startswith("3.0."):
        raise RuntimeError("This repair is for Cutroom 2.7.x or 3.0.x, not " + str(current))

    updater = root / "maintenance.py"
    hashes_path = root / "installed-hashes.json"
    safe_file(updater)
    safe_file(hashes_path)
    if not updater.is_file() or not hashes_path.is_file():
        raise RuntimeError("Updater or installed file baseline is missing.")
    hashes = json.loads(hashes_path.read_text(encoding="utf-8-sig"))
    expected_old = hashes.get("maintenance.py")
    old_bytes = updater.read_bytes()
    old_sha = hashlib.sha256(old_bytes).hexdigest()
    if expected_old and old_sha != expected_old:
        raise RuntimeError("maintenance.py differs from its recorded installation baseline. No changes made.")
    if not expected_old:
        raise RuntimeError("The installed baseline does not contain maintenance.py. No changes made.")

    print("Downloading the reviewed Cutroom updater...", flush=True)
    request = urllib.request.Request(SOURCE, headers={"User-Agent": "Cutroom-Updater-Repair"})
    with urllib.request.urlopen(request, timeout=30) as response:
        new_bytes = response.read(LIMIT + 1)
    if len(new_bytes) > LIMIT or git_blob_sha(new_bytes) != EXPECTED_GIT_BLOB:
        raise RuntimeError("Downloaded updater failed its pinned GitHub integrity check.")
    compile(new_bytes, str(updater), "exec")
    if new_bytes == old_bytes:
        print("The current updater is already installed. No changes needed.", flush=True)
        return

    hashes["maintenance.py"] = hashlib.sha256(new_bytes).hexdigest()
    new_hashes = (json.dumps(hashes, sort_keys=True, separators=(",", ":")) + "\\n").encode("utf-8")
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup = root / ("updater-repair-backup-" + stamp)
    backup.mkdir()
    shutil.copy2(updater, backup / "maintenance.py")
    shutil.copy2(hashes_path, backup / "installed-hashes.json")
    print("Saved rollback copies in " + str(backup), flush=True)

    try:
        atomic_write(updater, new_bytes)
        atomic_write(hashes_path, new_hashes)
        spec = importlib.util.spec_from_file_location("cutroom_repaired_maintenance", updater)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        module.verify_local(root)
    except Exception:
        atomic_write(updater, old_bytes)
        atomic_write(hashes_path, (backup / "installed-hashes.json").read_bytes())
        raise

    print("Updater repair verified. Your footage, projects, pairing and Premiere panel were not changed.", flush=True)
    print("Reopen Cutroom, check for updates, then install the offered release.", flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("REPAIR STOPPED: " + str(exc), file=sys.stderr)
        sys.exit(1)
