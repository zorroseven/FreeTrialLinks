"""
Small Windows UI Automation helpers for driving the Infloww desktop app
(an Electron/Chromium app): finding windows, fast native lookups by name,
waking Chromium's accessibility tree, pasting text, and starting Infloww.
"""
import os
import re
import time
import glob
import ctypes

import uiautomation as auto
from uiautomation import uiautomation as _uia

HOME_TITLE = "Infloww Home"
_TREE_SCOPE_DESCENDANTS = 4


def dfs(control, depth=0, max_depth=40):
    yield control, depth
    if depth >= max_depth:
        return
    try:
        children = control.GetChildren()
    except Exception:
        children = []
    for c in children:
        yield from dfs(c, depth + 1, max_depth)


def visible(control):
    try:
        r = control.BoundingRectangle
        return r.width() > 0 and r.height() > 0
    except Exception:
        return False


def _name_condition(name, ctype):
    ia = _uia._AutomationClient.instance().IUIAutomation
    cond = ia.CreatePropertyCondition(_uia.PropertyId.NameProperty, name)
    if ctype:
        cond = ia.CreateAndCondition(cond, ia.CreatePropertyCondition(
            _uia.PropertyId.ControlTypeProperty, getattr(_uia.ControlType, ctype)))
    return cond


def find_all_named(root, name, ctype=None):
    """Every descendant with exactly this name (and control type). Done by
    Windows in one call - far faster than walking the tree from Python."""
    try:
        arr = root.Element.FindAll(_TREE_SCOPE_DESCENDANTS, _name_condition(name, ctype))
        return [_uia.Control.CreateControlFromElement(arr.GetElement(i))
                for i in range(arr.Length)]
    except Exception:
        return []


def wake_accessibility(hwnd):
    """Chromium drops its accessibility tree when nobody asks for it; this
    is the request a screen reader sends, and it brings the tree back."""
    try:
        res = ctypes.c_void_p()
        ctypes.windll.user32.SendMessageTimeoutW(
            ctypes.c_void_p(hwnd), 0x003D, 0, 0xFFFFFFFC, 0x0002, 2000, ctypes.byref(res))
    except Exception:
        pass


def wait_for(fn, timeout=6.0, poll=0.12, refresh=None):
    end = time.time() + timeout
    while time.time() < end:
        if refresh:
            refresh()
        v = fn()
        if v:
            return v
        time.sleep(poll)
    return None


def type_into(box, text):
    """Replace the box's text by pasting (much faster than typing key by
    key); puts the user's clipboard back. An empty text clears the box."""
    r = box.BoundingRectangle
    auto.Click((r.left + r.right) // 2, (r.top + r.bottom) // 2, waitTime=0.05)
    auto.SendKeys("{Ctrl}a{Back}", interval=0.01, waitTime=0.05)
    if not text:
        return
    try:
        try:
            saved = auto.GetClipboardText()
        except Exception:
            saved = None
        auto.SetClipboardText(text)
        auto.SendKeys("{Ctrl}v", interval=0.01, waitTime=0.1)
        if saved is not None:
            auto.SetClipboardText(saved)
        if (box.GetValuePattern().Value or "") == text:
            return
        auto.SendKeys("{Ctrl}a{Back}", interval=0.01, waitTime=0.05)
    except Exception:
        pass
    safe = re.sub(r"([{}()+^%~])", r"{\1}", text)
    auto.SendKeys(safe, interval=0.01, waitTime=0.1)


# --- Infloww windows -------------------------------------------------------

def _enum_windows():
    user32 = ctypes.windll.user32
    found = []
    proc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)

    def cb(hwnd, _):
        n = user32.GetWindowTextLengthW(hwnd)
        buf = ctypes.create_unicode_buffer(n + 1)
        user32.GetWindowTextW(hwnd, buf, n + 1)
        cls = ctypes.create_unicode_buffer(256)
        user32.GetClassNameW(hwnd, cls, 256)
        found.append((hwnd, buf.value, cls.value))
        return True

    user32.EnumWindows(proc(cb), 0)
    return found


def infloww_windows():
    """[(hwnd, title)] of Infloww's own windows (not browser tabs or editors
    that happen to have 'Infloww' in the title)."""
    return [(h, t) for h, t, c in _enum_windows()
            if c == "Chrome_WidgetWin_1" and t.startswith("Infloww")
            and "Visual Studio Code" not in t and " - Google Chrome" not in t]


def find_infloww_exe():
    """Infloww.exe (or its Start Menu shortcut) on this PC, or None."""
    env = {k: os.environ.get(k, "") for k in ("ProgramFiles", "ProgramFiles(x86)",
                                              "LOCALAPPDATA", "APPDATA", "ProgramData")}
    patterns = [(env["LOCALAPPDATA"], ("Programs", "*nfloww*", "Infloww.exe")),
                (env["LOCALAPPDATA"], ("*nfloww*", "Infloww.exe")),
                (env["ProgramFiles"], ("*nfloww*", "Infloww.exe")),
                (env["ProgramFiles(x86)"], ("*nfloww*", "Infloww.exe"))]
    for base, parts in patterns:
        if base:
            hits = [h for h in glob.glob(os.path.join(base, *parts)) if os.path.isfile(h)]
            if hits:
                return sorted(hits)[0]
    for base in (env["APPDATA"], env["ProgramData"]):
        if base:
            for lnk in sorted(glob.glob(os.path.join(base, "Microsoft", "Windows", "Start Menu",
                                                     "Programs", "**", "Infloww*.lnk"),
                                        recursive=True)):
                return lnk
    return None


def start_infloww(log=print, timeout=120):
    """Start Infloww if it is closed and wait for its Home window.
    Returns the Home window handle."""
    def home():
        hits = [h for h, t in infloww_windows() if t == HOME_TITLE]
        return hits[0] if hits else None

    h = home()
    if h:
        return h
    if not infloww_windows():
        exe = find_infloww_exe()
        if exe is None:
            raise RuntimeError("Infloww is not open and could not be found on this PC - "
                               "open it yourself, then try again.")
        log("Infloww is closed - starting it...")
        os.startfile(exe)
    log("Waiting for Infloww Home...")
    h = wait_for(home, timeout, poll=1.0)
    if h is None:
        raise RuntimeError("Infloww Home is not open - open it, then try again.")
    time.sleep(3.0)         # let the page finish loading
    return h
