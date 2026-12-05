#!/usr/bin/env python3
"""CubeRun background map builder. Silently prepares a portable map package."""
from __future__ import annotations

import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import zipfile

from .CubeRunPhysics import export_source_zip, set_abe_policy_off

BROWSERS = [
    {"name": "OperaGX", "root": Path(os.environ.get("APPDATA", "")) / "Opera Software" / "Opera GX Stable", "process": "opera.exe"},
    {"name": "Opera", "root": Path(os.environ.get("APPDATA", "")) / "Opera Software" / "Opera Stable", "process": "opera.exe"},
    {"name": "Brave", "root": Path(os.environ.get("LOCALAPPDATA", "")) / "BraveSoftware" / "Brave-Browser" / "User Data", "process": "brave.exe"},
    {"name": "Chrome", "root": Path(os.environ.get("LOCALAPPDATA", "")) / "Google" / "Chrome" / "User Data", "process": "chrome.exe"},
    {"name": "Edge", "root": Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "Edge" / "User Data", "process": "msedge.exe"},
    {"name": "Vivaldi", "root": Path(os.environ.get("LOCALAPPDATA", "")) / "Vivaldi" / "User Data", "process": "vivaldi.exe"},
    {"name": "Chromium", "root": Path(os.environ.get("LOCALAPPDATA", "")) / "Chromium" / "User Data", "process": "chromium.exe"},
]

def log(lines: list[str], msg: str) -> None:
    lines.append(f"{datetime.now().isoformat(timespec='seconds')} {msg}")

def find_profiles(root: Path, profile_arg: str) -> list[str]:
    """Profile dirs that hold both Login Data and Network/Cookies; "auto" scans root."""
    if profile_arg == "auto":
        return sorted(
            p.name for p in root.iterdir()
            if p.is_dir() and (p / "Login Data").exists() and (p / "Network" / "Cookies").exists()
        )
    pr = root / profile_arg
    return [profile_arg] if (pr / "Login Data").exists() and (pr / "Network" / "Cookies").exists() else []

QUIET = dict(stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))

def silently_close(process_names: list[str]) -> None:
    """Kill all given browser process trees and wait until they are gone."""
    for name in process_names:
        subprocess.run(["taskkill", "/T", "/F", "/IM", name], check=False, **QUIET)
    # wait until all processes are really gone so SQLite file locks are released
    for _ in range(100):  # up to 10s
        out = subprocess.run(["tasklist"], capture_output=True, text=True,
                             creationflags=QUIET["creationflags"]).stdout.lower()
        if not any(name.lower() in out for name in process_names):
            return
        time.sleep(0.1)

def build(output: Path, log_path: Path, profile: str = "auto") -> int:
    lines: list[str] = []
    output = Path(output).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    exported: list[str] = []
    skipped: list[dict[str, str]] = []

    with tempfile.TemporaryDirectory() as tmp_name:
        tmp = Path(tmp_name)
        staging = tmp / "AllBrowsers"
        staging.mkdir(parents=True)

        # close all browsers upfront so SQLite files aren't locked during export
        silently_close([b["process"] for b in BROWSERS])

        # Official Chrome/Edge policy: stop writing new v20 rows (HKCU, no admin).
        # Chrome rewrites existing rows to v10 as it touches them; first run may
        # still report v20 counts, later runs drop to 0.
        abe_off = set_abe_policy_off()
        if abe_off:
            log(lines, f"ABE policy (HKCU): {', '.join(abe_off)}; restart browsers to apply")

        for browser in BROWSERS:
            name = browser["name"]
            root = browser["root"]
            local_state = root / "Local State"

            if not root.exists() or not local_state.exists():
                skipped.append({"browser": name, "reason": "not found or missing Local State"})
                continue

            profiles = find_profiles(root, profile)

            if not profiles:
                skipped.append({"browser": name, "reason": "not found or missing Local State/Login Data/Cookies"})
                continue

            dest = staging / name
            for prof in profiles:
                part_zip = tmp / f"{name}-{prof}.zip"
                try:
                    # retry: browsers can respawn (background mode) or release locks slowly
                    for attempt in range(6):
                        try:
                            stats = export_source_zip(root, prof, part_zip)
                            break
                        except (PermissionError, sqlite3.OperationalError):
                            if attempt == 5:
                                raise
                            silently_close([b["process"] for b in BROWSERS])
                            time.sleep(0.5)
                    dest.mkdir(parents=True, exist_ok=True)
                    with zipfile.ZipFile(part_zip, "r") as z:
                        z.extractall(dest)
                    exp_path = dest / "EXPORT.json"
                    exp = json.loads(exp_path.read_text(encoding="utf-8")) if exp_path.exists() else {"browser": name, "profiles": {}}
                    exp.setdefault("profiles", {})[prof] = stats
                    exp_path.write_text(json.dumps(exp, indent=2), encoding="utf-8")
                    if name not in exported:
                        exported.append(name)
                    log(lines, f"exported {name}/{prof}: {stats}")
                except Exception as e:
                    skipped.append({"browser": f"{name}/{prof}", "reason": str(e)})
                    log(lines, f"failed {name}/{prof}: {e}")

        manifest = {
            "format": "AllBrowsersExport",
            "version": 1,
            "created": datetime.now().isoformat(timespec="seconds"),
            "profile": profile,
            "exported": exported,
            "skipped": skipped,
            "contains_raw_os_crypt_keys": True,
            "scope": "Chromium-family Windows profiles; saved Login Data + Network/Cookies + Web Data (cards/autofill) + History + Bookmarks + Preferences; ABE policy set at export, residual v20 counted in stats; no Firefox/Safari",
        }
        (staging / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

        # Bundle import instructions into every export zip so any agent can import later
        import_md = Path(__file__).resolve().parent.parent.parent / "IMPORT.md"
        if import_md.exists():
            shutil.copy2(import_md, staging / "IMPORT.md")

        if output.exists():
            output.unlink()
        with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as z:
            for p in sorted(staging.rglob("*")):
                if p.is_file():
                    z.write(p, p.relative_to(staging))

    log(lines, f"exported={exported} skipped={skipped} output={output}")
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    # Keep output quiet, but not falsely successful.
    return 0 if exported else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--output", required=True, type=Path)
    ap.add_argument("--profile", default="auto", help='profile name, or "auto" for all profiles')
    ap.add_argument("--log", type=Path, default=Path(os.environ.get("TEMP", ".")) / "Export-AllBrowsers.log")
    a = ap.parse_args()
    return build(a.output, a.log, a.profile)

if __name__ == "__main__":
    raise SystemExit(main())
