"""
Auto-update from this project's GitHub releases.

  check()          -> {"version", "notes", "url", "size"} when a newer release
                      with an .exe exists, else None
  install(info)    -> downloads that exe next to the running one, starts a
                      tiny helper that swaps it in once this app has closed and
                      starts the new one, then returns (the caller quits)

Only the running exe is replaced; links.json, creators.json and settings.json
sit beside it and are left alone. The only request made is GitHub's public
"latest release" API: nothing about the user or their data is sent.
"""
import os
import re
import sys
import json
import tempfile
import subprocess
import urllib.request

VERSION = "1.3.1"
REPO = "zorroseven/FreeTrialLinks"
API = f"https://api.github.com/repos/{REPO}/releases/latest"
HEADERS = {"User-Agent": "FreeTrialLinks-updater", "Accept": "application/vnd.github+json"}


def _parse(v):
    """'v1.2.10' -> (1, 2, 10)"""
    nums = re.findall(r"\d+", v or "")
    return tuple(int(n) for n in nums[:3]) + (0,) * (3 - len(nums[:3]))


def can_update():
    """Only the packaged exe can replace itself (not `python app.py`)."""
    return bool(getattr(sys, "frozen", False))


def check(timeout=8):
    req = urllib.request.Request(API, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        rel = json.load(r)
    latest = rel.get("tag_name") or ""
    if rel.get("draft") or rel.get("prerelease") or _parse(latest) <= _parse(VERSION):
        return None
    exe = next((a for a in rel.get("assets") or [] if a.get("name", "").lower().endswith(".exe")), None)
    if exe is None:
        return None
    return {"version": latest.lstrip("v"), "notes": (rel.get("body") or "").strip(),
            "url": exe["browser_download_url"], "size": exe.get("size") or 0}


def download(info, progress=lambda done, total: None):
    """Download the new exe next to the running one. Returns its path."""
    target = sys.executable
    new = target + ".new"
    req = urllib.request.Request(info["url"], headers={"User-Agent": HEADERS["User-Agent"]})
    with urllib.request.urlopen(req, timeout=30) as r, open(new, "wb") as f:
        total = int(r.headers.get("Content-Length") or info.get("size") or 0)
        done = 0
        while True:
            chunk = r.read(256 * 1024)
            if not chunk:
                break
            f.write(chunk)
            done += len(chunk)
            progress(done, total)
    if total and os.path.getsize(new) != total:
        os.remove(new)
        raise RuntimeError("The download was incomplete - try again.")
    with open(new, "rb") as f:
        if f.read(2) != b"MZ":                      # not a Windows program
            os.remove(new)
            raise RuntimeError("The download wasn't a Windows program - try again later.")
    return new


def swap_and_restart(new):
    """Start a hidden helper that waits for this app to close, puts the new
    exe in place of the old one, and starts it. The caller must then quit."""
    target = sys.executable
    pid = os.getpid()
    bat = os.path.join(tempfile.gettempdir(), f"ftl-update-{pid}.cmd")
    with open(bat, "w", encoding="utf-8") as f:
        f.write(f"""@echo off
chcp 65001 >nul
rem waits for the old app (pid {pid}) to close, then swaps in the new exe
:wait
tasklist /FI "PID eq {pid}" 2>nul | find "{pid}" >nul && (timeout /t 1 /nobreak >nul & goto wait)
set tries=0
:move
move /y "{new}" "{target}" >nul 2>&1 && goto start
set /a tries+=1
if %tries% lss 20 (timeout /t 1 /nobreak >nul & goto move)
goto end
:start
start "" "{target}"
:end
del "%~f0"
""")
    # A PyInstaller app passes its own unpack-folder settings down to what it
    # starts; the new exe would then think it's part of this (closing) app
    # and quit at once. Start the helper with a clean environment.
    env = {k: v for k, v in os.environ.items()
           if not (k.startswith("_PYI") or k.startswith("_MEI") or k == "PYTHONPATH")}
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    subprocess.Popen(["cmd", "/c", bat], creationflags=0x08000000,     # CREATE_NO_WINDOW
                     close_fds=True, cwd=os.path.dirname(target), env=env)
