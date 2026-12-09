"""
FREE TRIAL LINKS - the app. A React page (ui/dist) in a native window
(pywebview / Edge WebView2); this file is the Python side it talks to:
  * window.pywebview.api.<method>()  - the page calling Python
  * window.__ftl(event)              - Python pushing live updates
The Infloww work itself is in free_trial_links.py.
"""
import os
import sys
import json
import time
import threading
import datetime as dt

try:   # match the screen coordinates UI Automation reports
    import ctypes
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    pass

import webview
import uiautomation as auto

import free_trial_links as core
import updater

CREATORS_FILE = os.path.join(core.APP_DIR, "creators.json")
SETTINGS_FILE = os.path.join(core.APP_DIR, "settings.json")
DEFAULT_PREFS = {"hide_free": True}     # free accounts can't have trial links


def ui_dir():
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, "ui", "dist")


def load_creators():
    try:
        with open(CREATORS_FILE, encoding="utf-8") as f:
            return [n for n in json.load(f) if isinstance(n, str) and n.strip()]
    except Exception:
        return []


def load_prefs():
    prefs = dict(DEFAULT_PREFS)
    try:
        with open(SETTINGS_FILE, encoding="utf-8") as f:
            prefs.update({k: v for k, v in json.load(f).items() if k in DEFAULT_PREFS})
    except Exception:
        pass
    return prefs


def save_creators(names):
    with open(CREATORS_FILE, "w", encoding="utf-8") as f:
        json.dump(names, f, indent=1, ensure_ascii=False)


def set_clipboard(text, html=None):
    """Put text (and optionally an HTML version) on the clipboard. With
    HTML, Google Docs / Word paste a real table and Sheets / Excel get one
    cell per value; plain-text places get the text."""
    import ctypes
    from ctypes import wintypes
    u, k = ctypes.windll.user32, ctypes.windll.kernel32
    k.GlobalAlloc.restype = wintypes.HGLOBAL
    k.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
    k.GlobalLock.restype = ctypes.c_void_p
    k.GlobalLock.argtypes = [wintypes.HGLOBAL]
    k.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
    u.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
    u.SetClipboardData.restype = wintypes.HANDLE
    u.RegisterClipboardFormatW.restype = wintypes.UINT

    def put(fmt, data):
        h = k.GlobalAlloc(0x0042, len(data))          # GMEM_MOVEABLE | GMEM_ZEROINIT
        p = k.GlobalLock(h)
        ctypes.memmove(p, data, len(data))
        k.GlobalUnlock(h)
        u.SetClipboardData(fmt, h)

    for _ in range(10):                               # another app may hold it briefly
        if u.OpenClipboard(None):
            break
        time.sleep(0.05)
    else:
        return False
    try:
        u.EmptyClipboard()
        put(13, (text + "\0").encode("utf-16-le"))    # CF_UNICODETEXT
        if html:
            frag = html.encode("utf-8")
            head = ("Version:0.9\r\nStartHTML:{:010d}\r\nEndHTML:{:010d}\r\n"
                    "StartFragment:{:010d}\r\nEndFragment:{:010d}\r\n")
            pre = b"<html><body><!--StartFragment-->"
            post = b"<!--EndFragment--></body></html>"
            n = len(head.format(0, 0, 0, 0).encode())
            data = head.format(n, n + len(pre) + len(frag) + len(post),
                               n + len(pre), n + len(pre) + len(frag)).encode() + pre + frag + post
            put(u.RegisterClipboardFormatW("HTML Format"), data + b"\0")
    finally:
        u.CloseClipboard()
    return True


def entry_view(name, e):
    """One creator as the page shows it."""
    out = {"name": name, "status": "none", "link": None, "created": None, "expires": None}
    if not e:
        return out
    if e.get("free"):
        out["status"] = "free"
        return out
    out["link"] = e.get("link")
    out["created"] = e.get("created")
    exp = core.expires_on(e)
    if exp is not None:
        out["expires"] = exp.isoformat()
        days = (exp - dt.date.today()).days
        out["status"] = "expired" if days <= 0 else ("soon" if days <= 3 else "ok")
    else:
        out["status"] = "ok"
    return out


class Api:
    def __init__(self):
        self._window = None
        self._worker = None
        self._stop_flag = threading.Event()
        self._lock = threading.Lock()
        self._links = core.load_links()
        self._creators = load_creators()
        for n in self._links:
            if n not in self._creators:
                self._creators.append(n)

    # --- pushing to the page ---
    def _push(self, kind, **data):
        if self._window is None:
            return
        data["type"] = kind
        try:
            self._window.evaluate_js(f"window.__ftl && window.__ftl({json.dumps(data)})")
        except Exception:
            pass

    def _log(self, text):
        self._push("log", text=text)

    # --- called from the page ---
    def get_state(self):
        with self._lock:
            return {
                "creators": [entry_view(n, self._links.get(n)) for n in self._creators],
                "running": self.busy(),
                "settings": {"name": core.LINK_NAME, "limit": core.OFFER_LIMIT,
                             "expiration": core.OFFER_EXPIRATION,
                             "duration": core.TRIAL_DURATION},
                "prefs": load_prefs(),
                "version": updater.VERSION,
            }

    def set_pref(self, key, value):
        """Remember a display choice (e.g. hide_free) between runs."""
        prefs = load_prefs()
        if key in DEFAULT_PREFS:
            prefs[key] = value
            with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
                json.dump(prefs, f, indent=1)
        return prefs

    def copy(self, text):
        try:
            auto.SetClipboardText(text)
            return True
        except Exception:
            return False

    def _ready(self):
        """[(name, link, expires date)] for every creator with a live link."""
        with self._lock:
            out = []
            for n in self._creators:
                e = self._links.get(n) or {}
                if e.get("link") and not core.is_expired(e):
                    out.append((n, e["link"], core.expires_on(e)))
            return out

    def copy_all(self, fmt="table"):
        """Copy every live link. fmt: 'table' (Google Docs / Sheets),
        'text' ('NAME: link' lines) or 'json'. Returns how many."""
        rows = self._ready()
        if not rows:
            return 0
        if fmt == "json":
            data = [{"creator": n, "link": l, "expires": x.isoformat() if x else None}
                    for n, l, x in rows]
            set_clipboard(json.dumps(data, indent=2, ensure_ascii=False))
        elif fmt == "text":
            set_clipboard("\n".join(f"{n}: {l}" for n, l, x in rows))
        else:
            import html as h
            exp = lambda x: x.strftime("%d %b %Y") if x else ""
            tsv = "Creator\tFree trial link\tExpires\n" + "\n".join(
                f"{n}\t{l}\t{exp(x)}" for n, l, x in rows)
            cell = 'style="border:1px solid #bbb;padding:4px 8px"'
            body = "".join(
                f"<tr><td {cell}><b>{h.escape(n)}</b></td>"
                f'<td {cell}><a href="{h.escape(l)}">{h.escape(l)}</a></td>'
                f"<td {cell}>{exp(x)}</td></tr>" for n, l, x in rows)
            table = (f'<table style="border-collapse:collapse">'
                     f'<tr><th {cell}>Creator</th><th {cell}>Free trial link</th>'
                     f"<th {cell}>Expires</th></tr>{body}</table>")
            set_clipboard(tsv, table)
        return len(rows)

    # --- sharing: the whole list as one code someone else can paste ---
    _SHARE_PREFIX = "FTL1-"

    def share_code(self):
        """Copy a code holding everything shown (creators, links, expiry
        dates, free accounts). Pasted into Import on another PC, that app
        then shows exactly this. Returns the number of creators."""
        import zlib
        import base64
        # Compact rows, in list order: [name] = no link yet, [name, 0] = free
        # account, [name, "user/trial/id", "YYYYMMDD" made]. Kept short so the
        # code fits in one Discord message.
        with self._lock:
            rows = []
            for n in self._creators:
                e = self._links.get(n) or {}
                if e.get("free"):
                    rows.append([n, 0])
                elif e.get("link"):
                    path = e["link"].split("onlyfans.com/", 1)[-1]
                    rows.append([n, path, (e.get("created") or "").replace("-", "")])
                else:
                    rows.append([n])
        raw = json.dumps(rows, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        # Plain base64 (no '_'): Discord would turn _x_ into italics and
        # drop the underscores when the message is copied.
        code = self._SHARE_PREFIX + base64.b64encode(zlib.compress(raw, 9)).decode()
        set_clipboard(code)
        return len(rows)

    def read_clipboard(self):
        try:
            return auto.GetClipboardText() or ""
        except Exception:
            return ""

    def _parse_import(self, text):
        """(creators, links) from a share code - or from the 'Copy all as
        JSON' list. Raises ValueError with a readable reason."""
        import zlib
        import base64
        text = (text or "").strip()
        if not text:
            raise ValueError("Nothing pasted.")
        if text.startswith(self._SHARE_PREFIX):
            try:
                body = "".join(text[len(self._SHARE_PREFIX):].split()).replace("-", "+").replace("_", "/")
                rows = json.loads(zlib.decompress(base64.b64decode(body + "=" * (-len(body) % 4))))
                creators, links = [], {}
                for r in rows:
                    n = r[0]
                    creators.append(n)
                    if len(r) == 2 and r[1] == 0:
                        links[n] = {"free": True}
                    elif len(r) >= 2 and r[1]:
                        d = r[2] if len(r) > 2 else ""
                        links[n] = {"link": "https://onlyfans.com/" + r[1],
                                    "created": f"{d[:4]}-{d[4:6]}-{d[6:8]}" if len(d) == 8 else None}
            except Exception:
                raise ValueError("That share code is broken - copy it again (all of it).")
            return creators, links
        if text[:1] in "[{":
            try:
                data = json.loads(text)
            except Exception:
                raise ValueError("That isn't valid JSON.")
            if isinstance(data, dict):
                data = data.get("links") or data.get("creators") or []
            creators, links = [], {}
            for row in data if isinstance(data, list) else []:
                if not isinstance(row, dict) or not row.get("creator"):
                    continue
                n = row["creator"]
                e = {"link": row.get("link")} if row.get("link") else {"free": True}
                if row.get("expires"):
                    try:
                        exp = dt.date.fromisoformat(row["expires"])
                        e["created"] = (exp - dt.timedelta(days=core.EXPIRES_AFTER_DAYS)).isoformat()
                    except ValueError:
                        pass
                creators.append(n)
                links[n] = e
            if not creators:
                raise ValueError("No creators found in that JSON.")
            return creators, links
        raise ValueError("That isn't a share code. It should start with " + self._SHARE_PREFIX)

    def preview_import(self, text):
        try:
            creators, links = self._parse_import(text)
        except ValueError as e:
            return {"ok": False, "error": str(e)}
        return {"ok": True, "creators": len(creators),
                "links": sum(1 for e in links.values() if e.get("link")),
                "free": sum(1 for e in links.values() if e.get("free"))}

    def apply_import(self, text):
        """Replace this PC's list with the pasted one."""
        if self.busy():
            return {"ok": False, "error": "Wait until Get links has finished."}
        try:
            creators, links = self._parse_import(text)
        except ValueError as e:
            return {"ok": False, "error": str(e)}
        with self._lock:
            self._creators, self._links = creators, links
            core.save_links(links)
            save_creators(creators)
        return {"ok": True, "state": self.get_state()}

    # --- updates (GitHub releases) ---
    def check_update(self):
        """{version, notes} when a newer release is out, else None."""
        if not updater.can_update():
            return None
        try:
            info = updater.check()
        except Exception:
            return None             # offline / GitHub unreachable: just skip
        self._update = info
        return {"version": info["version"], "notes": info["notes"]} if info else None

    def install_update(self):
        """Download the new version, then close; a helper swaps the exe and
        starts the new one. Progress arrives as 'update' events."""
        info = getattr(self, "_update", None)
        if not info:
            return {"ok": False, "error": "No update found."}
        if self.busy():
            return {"ok": False, "error": "Wait until Get links has finished."}

        def job():
            try:
                last = [-1]

                def progress(done, total):
                    pct = int(done * 100 / total) if total else 0
                    if pct != last[0]:
                        last[0] = pct
                        self._push("update", stage="download", pct=pct)

                new = updater.download(info, progress)
                self._push("update", stage="restart")
                updater.swap_and_restart(new)
                time.sleep(0.6)
                self._window.destroy()
            except Exception as e:
                self._push("update", stage="error", error=str(e))

        threading.Thread(target=job, daemon=True).start()
        return {"ok": True}

    def busy(self):
        return self._worker is not None and self._worker.is_alive()

    def stop(self):
        self._stop_flag.set()
        self._log("Stopping after the current creator...")
        return True

    def get_links(self, only=None, redo=False, new=False):
        """only: just these creators. redo: look them up even if a link is
        saved. new: make a brand-new link for them even if theirs is fresh."""
        if self.busy():
            return False
        only = list(only) if only else None
        self._stop_flag.clear()
        self._push("running", running=True)
        self._log("Working in Infloww Home - leave the mouse and keyboard alone until it's done.")

        def on_link(name, entry):
            with self._lock:
                self._links[name] = entry
                if name not in self._creators:
                    self._creators.append(name)
            self._push("creator", creator=entry_view(name, entry))

        def on_creators(names):
            with self._lock:
                extra = [n for n in self._creators if n not in names and n in self._links]
                self._creators = list(names) + extra
                save_creators(self._creators)
            self._push("state", state=self.get_state())

        def on_progress(i, total, name):
            self._push("progress", i=i, total=total, name=name)

        # Out of the way while it works - Infloww has to be in front for
        # its clicks and the colour check. Comes back when done.
        try:
            self._window.minimize()
        except Exception:
            pass

        def job():
            summary = None
            try:
                with auto.UIAutomationInitializerInThread():
                    done, failed = core.get_links(
                        only=only, redo=only if (redo and only) else (),
                        new=only if (new and only) else (), log=self._log,
                        should_stop=self._stop_flag.is_set, on_link=on_link,
                        on_creators=on_creators, on_progress=on_progress)
                summary = {"done": len(done), "failed": failed}
            except (RuntimeError, SystemExit) as e:
                self._log(f"! {e}")
                summary = {"error": str(e)}
            except Exception as e:
                self._log(f"! Unexpected error: {e!r}")
                summary = {"error": repr(e)}
            finally:
                self._push("running", running=False, summary=summary)
                try:
                    self._window.restore()
                    self._window.show()
                except Exception:
                    pass

        self._worker = threading.Thread(target=job, daemon=True)
        self._worker.start()
        return True


def dark_title_bar():
    """Windows 11: paint this window's title bar in the page's colours so
    it blends in (dark mode + caption #0d0d10, light-grey title text)."""
    import ctypes
    from ctypes import wintypes
    u, dwm = ctypes.windll.user32, ctypes.windll.dwmapi
    pid = os.getpid()
    hwnds = []
    proc = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)

    def cb(h, _):
        p = wintypes.DWORD()
        u.GetWindowThreadProcessId(h, ctypes.byref(p))
        if p.value == pid and u.IsWindowVisible(h):
            hwnds.append(h)
        return True

    u.EnumWindows(proc(cb), 0)
    for h in hwnds:
        for attr, val in ((20, 1),              # DWMWA_USE_IMMERSIVE_DARK_MODE
                          (35, 0x00100D0D),     # DWMWA_CAPTION_COLOR  (#0d0d10, BGR)
                          (34, 0x00100D0D),     # DWMWA_BORDER_COLOR
                          (36, 0x00F1ECEC)):    # DWMWA_TEXT_COLOR     (#ececf1)
            v = ctypes.c_int(val)
            dwm.DwmSetWindowAttribute(h, attr, ctypes.byref(v), ctypes.sizeof(v))


def focus_on_activate(win):
    """Coming back to the app from another window, Windows activates the
    window frame but not the web page inside it, so the page used the first
    click only to take focus and dropped it (a button needed two clicks).
    Hand focus to the page whenever the window is activated."""
    try:
        from System import EventHandler
        form = win.native
        view = form.browser.webview

        def on_activated(sender, args):
            try:
                view.Focus()
            except Exception:
                pass

        form.Activated += EventHandler(on_activated)
    except Exception:
        pass


def main():
    # an update download that never got swapped in (e.g. PC shut down mid-way)
    try:
        if updater.can_update() and os.path.exists(sys.executable + ".new"):
            os.remove(sys.executable + ".new")
    except Exception:
        pass
    api = Api()
    index = os.path.join(ui_dir(), "index.html")
    if not os.path.exists(index):
        raise SystemExit("ui/dist is missing - run 'npm run build' in the ui folder first.")
    win = webview.create_window("Free Trial Links", index, js_api=api, width=1180, height=900,
                                min_size=(760, 600), background_color="#0e0e11")
    api._window = win
    win.events.shown += dark_title_bar
    win.events.shown += lambda: focus_on_activate(win)
    # http_server: Chromium won't run the page's module scripts from file://
    webview.start(debug="--debug" in sys.argv, http_server=True)


if __name__ == "__main__":
    main()
