"""
FREE TRIAL LINKS - makes a free trial link for every creator in Infloww
and saves each link next to the creator's name, so it can be handed to
the chatters.

Per creator, in Infloww Home > Growth > Free trial links:
  1. pick the creator in the creator box (top left),
  2. if a link called LINK_NAME already exists (and isn't expired), use it;
     otherwise "+ Create free trial link": name = LINK_NAME,
     Offer limit = No limits, Offer expiration = 30 days,
     Free trial duration = 1 month, Save,
  3. press the row's "Copy link" and store the URL in links.json.

Reads Infloww's own UI through Windows UI Automation, like OPEN ALL
CREATORS (whose helpers it reuses), so no fixed screen positions.

Usage:
  python free_trial_links.py                 every creator without a link
  python free_trial_links.py --only NAME     just these (repeat --only)
  python free_trial_links.py --list          print the saved links
"""
import os
import sys
import json
import time
import ctypes
import argparse
import datetime as dt

import uiautomation as auto
from infloww_uia import (dfs, visible, find_all_named, wake_accessibility, wait_for,
                         type_into, infloww_windows, start_infloww)

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

APP_DIR = os.path.dirname(sys.executable if getattr(sys, "frozen", False)
                          else os.path.abspath(__file__))
LINKS_FILE = os.path.join(APP_DIR, "links.json")

LINK_NAME = "30 days free trial"
OFFER_LIMIT = "No limits"
OFFER_EXPIRATION = "30 days"
TRIAL_DURATION = "1 month"
EXPIRES_AFTER_DAYS = 30

HOME_TITLE = "Infloww Home"
PAGE_TITLE = "Free trial links"
GROWTH_ITEM = "Growth"
CREATE_BUTTON = "Create free trial link"
COPY_LINK = "Copy link"
FILTER_ROW_Y = (270, 340)      # creator box, search, "+ Create" sit in this band


# --- saved links ----------------------------------------------------------

def load_links():
    try:
        with open(LINKS_FILE, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_links(links):
    tmp = LINKS_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(links, f, indent=1, ensure_ascii=False)
    os.replace(tmp, LINKS_FILE)


def expires_on(entry):
    """Date the link stops working (created + 30 days), or None."""
    try:
        return dt.date.fromisoformat(entry["created"]) + dt.timedelta(days=EXPIRES_AFTER_DAYS)
    except Exception:
        return None


def of_user(url):
    """'someuser' from https://onlyfans.com/someuser/trial/..."""
    try:
        return url.split("onlyfans.com/", 1)[1].split("/", 1)[0].lower()
    except Exception:
        return None


def is_expired(entry, today=None):
    e = expires_on(entry)
    return e is not None and e <= (today or dt.date.today())


# --- the Infloww Home window ---------------------------------------------

def _home_hwnd():
    hits = [h for h, t in infloww_windows() if t == HOME_TITLE]
    return hits[0] if hits else None


def _pixel(x, y):
    """(r, g, b) of the screen pixel at x, y."""
    u, g = ctypes.windll.user32, ctypes.windll.gdi32
    u.GetDC.restype = ctypes.c_void_p
    u.GetDC.argtypes = [ctypes.c_void_p]
    u.ReleaseDC.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    g.GetPixel.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int]
    g.GetPixel.restype = ctypes.c_uint32
    dc = u.GetDC(None)
    try:
        c = g.GetPixel(dc, x, y)
    finally:
        u.ReleaseDC(None, dc)
    return c & 255, (c >> 8) & 255, (c >> 16) & 255


def _centre_click(ctrl, wait=0.3, top=False):
    r = ctrl.BoundingRectangle
    y = r.top + 4 if top else (r.top + r.bottom) // 2
    auto.Click((r.left + r.right) // 2, y, waitTime=wait)


class Home:
    def __init__(self, log=print):
        self.log = log
        # Starts Infloww if it's closed; waits for Infloww Home.
        self.hwnd = start_infloww(log=log)
        h = self.hwnd
        self.win = auto.ControlFromHandle(h)

    def refresh(self):
        wake_accessibility(self.hwnd)

    def activate(self):
        """Bring Infloww Home to the front - only waits when it wasn't."""
        if ctypes.windll.user32.GetForegroundWindow() == self.hwnd:
            return
        try:
            self.win.SetActive()
        except Exception:
            pass
        self.refresh()
        time.sleep(0.4)

    def named(self, name, ctype=None):
        """Visible controls with exactly this name."""
        return [n for n in find_all_named(self.win, name, ctype) if visible(n)]

    # --- getting to the page ---
    def on_page(self):
        try:
            for c in self.win.GetChildren():
                if c.ControlTypeName == "DocumentControl" and c.Name == PAGE_TITLE:
                    return True
        except Exception:
            pass
        return bool(self.named(CREATE_BUTTON, "TextControl"))

    def go_to_page(self):
        """Sidebar 'Growth' -> 'Free trial links' (the menu opens on hover)."""
        self.activate()
        if self.on_page():
            return True
        for attempt in range(3):
            g = [n for n in find_all_named(self.win, GROWTH_ITEM, "MenuItemControl") if visible(n)]
            if not g:
                g = [n for n, d in dfs(self.win, max_depth=10)
                     if n.ControlTypeName == "MenuItemControl"
                     and (n.Name or "").startswith(GROWTH_ITEM) and visible(n)]
            if not g:
                raise RuntimeError("Could not find 'Growth' in Infloww's left sidebar.")
            r = g[0].BoundingRectangle
            auto.MoveTo((r.left + r.right) // 2, (r.top + r.bottom) // 2, moveSpeed=2)
            item = wait_for(lambda: self.named(PAGE_TITLE), 3, refresh=self.refresh)
            if not item:
                _centre_click(g[0], wait=0.5)
                item = wait_for(lambda: self.named(PAGE_TITLE), 3, refresh=self.refresh)
            if item:
                # The page heading has the same text; the menu entry is the
                # one out at the sidebar, left of the page.
                item = sorted(item, key=lambda n: n.BoundingRectangle.top)
                _centre_click(item[-1] if len(item) > 1 else item[0], wait=0.5)
                if wait_for(lambda: self.named(CREATE_BUTTON, "TextControl"), 10,
                            refresh=self.refresh):
                    time.sleep(1.0)
                    return True
        raise RuntimeError("Could not open Growth > Free trial links.")

    # --- creator box ---
    def creator_chip(self):
        """The creator name in the box at the top left of the filter row.
        The same element just changes its text when the creator changes,
        so keep it and skip the slow walk over the page next time."""
        c = getattr(self, "_chip", None)
        if c is not None:
            try:
                r = c.BoundingRectangle
                if c.Name and r.width() > 0 and FILTER_ROW_Y[0] < r.top < FILTER_ROW_Y[1] \
                        and r.left < 300:
                    return c
            except Exception:
                pass
        self._chip = self._find_chip()
        return self._chip

    def _find_chip(self):
        search = self.named("Search free trial link name", "EditControl")
        limit_x = search[0].BoundingRectangle.left if search else 300
        best = None
        for n, d in dfs(self.win, max_depth=30):
            if n.ControlTypeName != "TextControl" or not n.Name or not visible(n):
                continue
            r = n.BoundingRectangle
            if FILTER_ROW_Y[0] < r.top < FILTER_ROW_Y[1] and r.right < limit_x:
                best = n
                break
        return best

    def picker_search(self):
        hits = self.named("Search", "EditControl")
        return hits[0] if hits else None

    def open_picker(self):
        if self.picker_search():
            return True
        chip = self.creator_chip()
        if chip is None:
            return False
        _centre_click(chip, wait=0.05)
        return bool(wait_for(self.picker_search, 4, poll=0.06, refresh=self.refresh))

    def list_creators(self):
        """Every creator in the creator box, in Infloww's order."""
        if not self.open_picker():
            raise RuntimeError("Could not open the creator box.")
        type_into(self.picker_search(), "")

        def read():
            # Rows scrolled out of view have a 0x0 rectangle but are still
            # in the list, so read the whole ListControl holding them.
            self.refresh()
            box = self.picker_search()
            if box is None:
                return []
            b = box.BoundingRectangle
            names = []
            for n, d in dfs(self.win, max_depth=40):
                if n.ControlTypeName != "ListControl" or not visible(n):
                    continue
                r = n.BoundingRectangle
                # the list right under the creator box's own search field
                # (its top can be far above the screen when it's scrolled)
                if not (r.top <= b.bottom + 80 and r.bottom > b.bottom + 40
                        and r.left <= b.left <= r.right and r.width() < 600):
                    continue
                for k in n.GetChildren():
                    if k.ControlTypeName == "ListItemControl" and k.Name and k.Name not in names:
                        names.append(k.Name)
                if names:
                    break
            return names

        # The list refills a moment after the search is cleared: read until
        # two reads in a row agree.
        names, prev = [], None
        for _ in range(20):
            time.sleep(0.4)
            names = read()
            if names and names == prev:
                break
            prev = names
        self._close_picker()
        return names

    def _close_picker(self):
        """Esc doesn't always close it; clicking the page heading does."""
        self.refresh()
        if not self.picker_search():
            return
        head = [n for n in self.named(PAGE_TITLE, "TextControl")]
        if head:
            _centre_click(head[0], wait=0.3)
        else:
            auto.SendKeys("{Esc}", waitTime=0.3)
        wait_for(lambda: self.picker_search() is None, 2, refresh=self.refresh)

    def select_creator(self, name):
        chip = self.creator_chip()
        if chip is not None and chip.Name == name:
            return True
        if not self.open_picker():
            return False
        type_into(self.picker_search(), name)

        def item():
            self.refresh()
            hits = [n for n in self.named(name, "ListItemControl")
                    if n.BoundingRectangle.left < 400]
            return hits[0] if hits else None

        it = wait_for(item, 4)
        if it is None:
            self._close_picker()
            return False
        old = self.table_state()
        _centre_click(it, wait=0.05)
        t0 = time.time()

        def switched():
            self.refresh()
            c = self.creator_chip()
            if c is not None and c.Name == name:
                return True
            if time.time() - t0 > 0.8:
                self._chip = None       # in case the page swapped the element
            return False

        if not wait_for(switched, 6, poll=0.06):
            return False
        self.wait_table(old)
        return True

    # --- the links table ---
    def table_state(self):
        """What the table shows right now: ('empty',), the rows, or None.
        Rows carry their element ids: a reload makes new ones, so a new
        creator's rows differ from the old creator's even if they read
        the same. ('No data' keeps its id, so empty -> empty can't be told.)"""
        self.refresh()
        if self.named("No data", "TextControl"):
            return ("empty",)
        out = []
        for title, date, cp in self.link_rows():
            try:
                rid = tuple(cp.Element.GetRuntimeId())
            except Exception:
                rid = None
            out.append((title, date, rid))
        return tuple(out) if out else None

    def wait_table(self, old=None, timeout=12):
        """Wait until the table has loaded and holds still. After a switch
        the old creator's rows stay up for 0.5-0.8 s, so first wait for
        them to change, then for the new rows to stop changing. From an
        empty table nothing visibly changes for another empty creator, and
        rows always showed within ~0.7 s, so that wait is short."""
        if old is not None:
            wait_for(lambda: self.table_state() not in (old, None),
                     1.3 if old == ("empty",) else 3, poll=0.08)
        cur = wait_for(self.table_state, timeout, poll=0.1)
        end = time.time() + timeout
        stable_since = time.time()
        while time.time() < end:
            time.sleep(0.12)
            now = self.table_state()
            if now != cur:
                cur, stable_since = now, time.time()
            elif now is not None and time.time() - stable_since >= 0.35:
                break
        return cur

    def link_rows(self):
        """[(link name, date created, copy-link control)] for every row on
        the page, top to bottom - also rows scrolled out of view."""
        out = []
        for cp in find_all_named(self.win, COPY_LINK, "TextControl"):
            cell = cp.GetParentControl()
            cell = cell.GetParentControl() if cell is not None else None
            if cell is None:
                continue
            title = None
            for k in cell.GetChildren():
                t = [x.Name for x, _ in dfs(k, max_depth=2)
                     if x.ControlTypeName == "TextControl" and x.Name and x.Name != COPY_LINK]
                if t:
                    title = t[0]
                    break
            date = None
            nxt = cell.GetNextSiblingControl()
            if nxt is not None and nxt.Name and nxt.Name[:4].isdigit():
                date = nxt.Name.replace("/", "-")
            out.append((title, date, cp))
        return out

    def clear_name_filter(self):
        """The list is read as it is (no searching by link name), so make
        sure nothing is left typed in 'Search free trial link name'."""
        hits = self.named("Search free trial link name", "EditControl")
        if not hits:
            return
        try:
            cur = hits[0].GetValuePattern().Value or ""
        except Exception:
            cur = "?"
        if cur:
            type_into(hits[0], "")
            time.sleep(1.0)
            self.wait_table()

    def _table_area(self):
        """(top, bottom) of the part of the page where rows can be clicked:
        under the column headers, above the page numbers."""
        top, bottom = 440, 1290
        for h in self.named("Free trial links", "HeaderControl"):
            top = h.BoundingRectangle.bottom + 2
        for p in self.named("Per page", "TextControl"):
            bottom = p.BoundingRectangle.top - 15
        return top, bottom

    def scroll_into_view(self, ctrl):
        """Scroll the list down (or up) until `ctrl` is on screen."""
        for _ in range(40):
            self.refresh()
            top, bottom = self._table_area()
            r = ctrl.BoundingRectangle
            if r.height() > 0 and r.top >= top and r.bottom <= bottom:
                return True
            hr = self.named("Free trial links", "HeaderControl")
            x = hr[0].BoundingRectangle.left + 60 if hr else 400
            auto.MoveTo(x, (top + bottom) // 2, moveSpeed=2)
            if r.height() > 0 and r.top < top:
                auto.WheelUp(2, waitTime=0.2)
            else:
                auto.WheelDown(2, waitTime=0.2)
        return False

    def copy_link(self, copy_ctrl):
        """Press 'Copy link' and read the URL off the clipboard."""
        try:
            saved = auto.GetClipboardText()
        except Exception:
            saved = None
        auto.SetClipboardText("")
        self.activate()             # the copy only works with the window focused
        if not self.scroll_into_view(copy_ctrl):
            return None
        _centre_click(copy_ctrl, wait=0.05)
        url = wait_for(lambda: (auto.GetClipboardText() or "").strip().startswith("http")
                       and auto.GetClipboardText().strip(), 4, poll=0.05)
        if saved is not None and not url:
            auto.SetClipboardText(saved)
        return url or None

    def can_create(self):
        """False on a FREE account: there Infloww greys out '+ Create free
        trial link' (dim brown instead of orange). The greying isn't in the
        accessibility tree, so look at the button's colour on screen."""
        btn = self.named(CREATE_BUTTON, "TextControl")
        if not btn:
            return None
        r = btn[0].GetParentControl().BoundingRectangle
        self.activate()
        reds = []
        for x, y in ((r.left + 6, (r.top + r.bottom) // 2), (r.right - 6, r.top + 6),
                     ((r.left + r.right) // 2, r.bottom - 5)):
            reds.append(_pixel(x, y)[0])
        reds.sort()
        return reds[1] > 160        # orange ~248, greyed ~68

    # --- the Create dialog ---
    def dialog(self):
        for n in self.named(CREATE_BUTTON, "CustomControl"):
            return n
        return None

    def _field_box(self, label):
        """The dropdown/box right under a form label inside the dialog."""
        dlg = self.dialog()
        if dlg is None:
            return None
        for n, d in dfs(dlg, max_depth=8):
            if n.ControlTypeName == "TextControl" and n.Name == label:
                holder = n.GetParentControl()
                box = holder.GetNextSiblingControl() if holder is not None else None
                if box is not None and visible(box):
                    return box
        return None

    def _field_value(self, label):
        box = self._field_box(label)
        if box is None:
            return None
        t = [x.Name for x, _ in dfs(box, max_depth=5)
             if x.ControlTypeName == "TextControl" and x.Name]
        return t[0] if t else ""

    def _choose(self, label, option):
        """Open the dropdown under `label` and click `option`: straight away
        when it's already showing in the dropdown, else after typing it
        into the dropdown's search."""
        for attempt in range(3):
            if self._field_value(label) == option:
                return True
            box = self._field_box(label)
            if box is None:
                return False
            _centre_click(box, wait=0.05)
            s = wait_for(self.picker_search, 3, poll=0.06, refresh=self.refresh)
            if s is None:
                continue
            # The dropdown panel: options below its bottom edge are in the
            # list but hidden (clicking there would hit the form behind).
            panel = s
            for _ in range(5):
                panel = panel.GetParentControl()
                if panel is None or panel.BoundingRectangle.height() > 200:
                    break
            bottom = panel.BoundingRectangle.bottom if panel is not None else 0

            def item():
                self.refresh()
                for n in self.named(option, "ListItemControl"):
                    r = n.BoundingRectangle
                    if r.top > s.BoundingRectangle.bottom and r.bottom <= bottom:
                        return n
                return None

            it = item()
            if it is None:
                type_into(s, option)
                it = wait_for(item, 3, poll=0.06)
            if it is not None:
                _centre_click(it, wait=0.05)
            else:
                auto.SendKeys("{Esc}", waitTime=0.2)
            if wait_for(lambda: self._field_value(label) == option, 2, poll=0.06,
                        refresh=self.refresh):
                return True
        return self._field_value(label) == option

    def create_link(self):
        """Fill in and save a new free trial link for the selected creator."""
        self._close_picker()
        for attempt in range(3):
            btn = self.named(CREATE_BUTTON, "TextControl")
            if not btn:
                return False, "'+ Create free trial link' not found"
            if attempt:
                self.activate()
            _centre_click(btn[0], wait=0.05)
            if wait_for(self.dialog, 4, poll=0.08, refresh=self.refresh) is not None:
                break
        else:
            return False, "the Create window did not open"
        time.sleep(0.25)            # let the form finish opening
        dlg = self.dialog()
        name_box = next((n for n, d in dfs(dlg, max_depth=8)
                         if n.ControlTypeName == "EditControl" and visible(n)), None)
        if name_box is None:
            return False, "name box not found"
        type_into(name_box, LINK_NAME)
        for label, option in (("Offer limit", OFFER_LIMIT),
                              ("Offer expiration", OFFER_EXPIRATION),
                              ("Free trial duration", TRIAL_DURATION)):
            if not self._choose(label, option):
                self._cancel_dialog()
                return False, f"could not set {label} to {option}"
        save = [n for n in self.named("Save", "TextControl")
                if n.BoundingRectangle.top > dlg.BoundingRectangle.top]
        if not save:
            self._cancel_dialog()
            return False, "Save button not found"
        _centre_click(save[0], wait=0.05)
        if not wait_for(lambda: self.dialog() is None, 10, poll=0.1, refresh=self.refresh):
            self._cancel_dialog()
            return False, "pressed Save, but the window stayed open"
        return True, None

    def _cancel_dialog(self):
        self.refresh()
        c = self.named("Cancel", "TextControl")
        if c:
            _centre_click(c[0], wait=0.4)


# --- the job --------------------------------------------------------------

def get_links(only=None, redo=(), log=print, should_stop=lambda: False, on_link=None,
              on_creators=None, on_progress=None, new=()):
    """For every creator (or just `only`) without a saved, unexpired link:
    find or create the '30 days free trial' link and save it. Creators in
    `redo` get a fresh look even if a link is saved. Returns (done, failed)."""
    links = load_links()
    home = Home(log=log)
    home.go_to_page()
    creators = []
    for attempt in range(3):
        creators = home.list_creators()
        if creators:
            break
        time.sleep(1.0)
    if not creators:
        raise RuntimeError("Could not read the creators from Infloww's creator box.")
    log(f"Creators in Infloww: {len(creators)}")
    if on_creators:
        on_creators(creators)
    if only:
        wanted = {o.lower() for o in only}
        missing = [o for o in only if o.lower() not in {c.lower() for c in creators}]
        if missing:
            log("! Not in Infloww's creator box: " + ", ".join(missing))
        creators = [c for c in creators if c.lower() in wanted]
    new_l = {r.lower() for r in new}     # always make a new link for these
    redo_l = {r.lower() for r in redo} | new_l
    todo = [c for c in creators
            if c.lower() in redo_l or c not in links or is_expired(links[c])]
    log(f"To do ({len(todo)}): {', '.join(todo) or '-'}")

    home.clear_name_filter()
    done, failed, skipped = [], [], []
    today = dt.date.today()
    for i, name in enumerate(todo, 1):
        if should_stop():
            log("Stopped.")
            break
        tag = f"[{i}/{len(todo)}] {name}"
        if on_progress:
            on_progress(i, len(todo), name)
        t_c = time.time()
        try:
            if not home.select_creator(name):
                log(f"{tag}: FAILED - could not pick this creator")
                failed.append(name)
                continue
            if home.can_create() is False and (time.sleep(0.5) or home.can_create() is False):
                # Free account: Infloww greys out '+ Create'. Skip it, and
                # remember so later runs don't look again.
                links[name] = {"free": True, "saved": today.isoformat()}
                save_links(links)
                if on_link:
                    on_link(name, links[name])
                skipped.append(name)
                log(f"{tag}: free account - skipped  ({time.time() - t_c:.1f}s)")
                continue
            home.clear_name_filter()
            rows = [r for r in home.link_rows() if r[0] == LINK_NAME]
            fresh = [r for r in rows if r[1] and
                     dt.date.fromisoformat(r[1]) + dt.timedelta(days=EXPIRES_AFTER_DAYS) > today]
            if name.lower() in new_l:
                fresh = []          # asked for a brand-new link
            made = False
            if not fresh:
                ok, why = home.create_link()
                if not ok and home.dialog() is None and home.can_create() is False:
                    # The button greyed out late: it's a free account.
                    links[name] = {"free": True, "saved": today.isoformat()}
                    save_links(links)
                    if on_link:
                        on_link(name, links[name])
                    skipped.append(name)
                    log(f"{tag}: free account - skipped  ({time.time() - t_c:.1f}s)")
                    continue
                if not ok:
                    log(f"{tag}: FAILED - {why}")
                    failed.append(name)
                    continue
                made = True
                n_before = len(rows)

                def new_rows():
                    home.refresh()
                    rs = [r for r in home.link_rows() if r[0] == LINK_NAME]
                    return rs if len(rs) > n_before else None

                rows = wait_for(new_rows, 12, poll=0.15) or []
                time.sleep(0.2)
                rows = [r for r in home.link_rows() if r[0] == LINK_NAME] or rows
                # The table lists newest first, so the new link is the top one.
                fresh = rows[:1]
            if not fresh:
                log(f"{tag}: FAILED - link saved but not found in the list")
                failed.append(name)
                continue
            if not made:
                fresh.sort(key=lambda r: r[1] or "", reverse=True)
            url = home.copy_link(fresh[0][2])
            if not url:
                log(f"{tag}: FAILED - 'Copy link' put nothing on the clipboard")
                failed.append(name)
                continue
            same = [n for n, e in links.items()
                    if n != name and of_user(e.get("link")) == of_user(url)]
            if same:
                log(f"{tag}: ! same OnlyFans account as {', '.join(same)} - check this one")
            links[name] = {"link": url, "created": fresh[0][1] or today.isoformat(),
                           "saved": today.isoformat()}
            save_links(links)
            if on_link:
                on_link(name, links[name])
            done.append(name)
            log(f"{tag}: {'created' if made else 'already had one'} - {url}  ({time.time() - t_c:.1f}s)")
        except Exception as e:
            import traceback
            where = traceback.extract_tb(e.__traceback__)[-1]
            log(f"{tag}: FAILED - {e!r} (at {os.path.basename(where.filename)}:{where.lineno})")
            failed.append(name)
            home.refresh()
            if home.dialog() is not None:
                home._cancel_dialog()
    log("")
    log(f"Got {len(done)} links" + (f", skipped {len(skipped)} free accounts" if skipped else "")
        + f" ({len(todo)} looked at).")
    if failed:
        log("! Not done: " + ", ".join(failed) + " - press GET LINKS again to retry them.")
    return done, failed


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", action="append", default=[], help="just this creator (repeatable)")
    ap.add_argument("--redo", action="store_true", help="look again even if a link is saved")
    ap.add_argument("--new", action="store_true",
                    help="with --only: make a brand-new link even if theirs is still fresh")
    ap.add_argument("--list", action="store_true", help="print the saved links")
    args = ap.parse_args()
    if args.list:
        for n, e in sorted(load_links().items(), key=lambda x: x[0].lower()):
            print(f"{n:14} free account" if e.get("free") else
                  f"{n:14} {e.get('link')}  (expires {expires_on(e)})")
        return
    try:
        with auto.UIAutomationInitializerInThread():
            get_links(only=args.only or None, redo=args.only if args.redo else (),
                      new=args.only if args.new else (), log=lambda t: print(t, flush=True))
    except RuntimeError as e:
        raise SystemExit(str(e))


if __name__ == "__main__":
    main()
