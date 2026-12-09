# Free Trial Links

A small Windows app that makes a **free trial link** for every creator in
[Infloww](https://infloww.com) and keeps them all in one list, so you can hand
the right link to a chatter with one click.

It drives the real Infloww desktop app through Windows UI Automation, the same
interface screen readers use. It uses no API keys, and nothing is sent
anywhere. Your links stay in a file next to the app.

## Download

Get **`FreeTrialLinks.exe`** from the [latest release](../../releases/latest).
There's no installer: put it in its own folder and double-click it. It needs
Windows 10 or 11 (it uses Microsoft Edge WebView2, which Windows 11 already
has).

Windows SmartScreen may warn about an unrecognised app the first time. Click
**More info → Run anyway**.

## What it does

Press **Get links**. For every creator, in Infloww Home → Growth → **Free trial
links**, it:

1. picks the creator in the creator box at the top left,
2. uses their **"30 days free trial"** link if they already have one that is
   less than 30 days old, or otherwise presses **+ Create free trial link** and
   sets **Offer limit: No limits**, **Offer expiration: 30 days**, **Free trial
   duration: 1 month**, then saves it,
3. presses **Copy link** and saves the link next to the creator's name.

**Free accounts** (where Infloww greys out *+ Create free trial link*) are
skipped and remembered, so they aren't checked again. They're hidden from the
list unless you switch **Free accounts** on.

Leave the mouse and keyboard alone while it runs. The app minimizes itself and
comes back when it's done. Most creators take about 3–10 seconds.

## Using the list

- **Click a creator**, or **Copy**, to copy their link.
- **Copy all** copies every link:
  - **Table**: pastes into Google Docs as a table, and into Google Sheets as
    columns,
  - **Text list**: `NAME: link` on each line, for Discord,
  - **JSON**: for other tools.
- **Days left** counts down to the day the offer expires (30 days after the
  link was made). Links with 3 or fewer days left turn orange, and expired ones
  turn red. **Get links** replaces expired links.
- **Just one creator, or a few**: tick their boxes and press **Get links for N
  selected**, or press **↻** on a row to do only that creator. Free accounts
  have no box, so they're never included.
- **Fresh link**: a link with only a few days left can be swapped for a
  brand-new 30-day one. Press **↻** on the row → **Make a fresh link**, or tick
  several and press **Fresh links**. The old link isn't deleted in Infloww, so
  anyone already using it isn't cut off. It's just no longer listed.

## Sharing with someone else

Press **Share** to copy one code (it starts with `FTL1-`) holding your whole
list. The other person opens the app, presses **Import** and pastes it, and
their list now looks exactly like yours. They don't need Infloww for this.
Import replaces their list.

The code is about 3,500 characters. Discord sends text that long as a
`message.txt` file: open the file and copy it from there.

## Updates

From v1.3.0 the app updates itself. When a newer release is out, a banner
shows up at the top: press **Update now** and it downloads the new version,
swaps it in and restarts. Your links and settings stay as they are. It looks
for updates when it starts and every 4 hours, and never updates during a
**Get links** run. The only request it makes is to GitHub's public "latest
release" page for this repository.

Versions before 1.3.0 can't update themselves: download v1.3.0 once from
[the releases page](../../releases/latest).

## Files next to the app

| File | What's in it |
|---|---|
| `links.json` | every creator's link, when it was made, and the free accounts |
| `creators.json` | the creator list, read from Infloww |
| `settings.json` | display choices (hide free accounts) |

These are your own data and aren't part of this repository.

## Building it yourself

You need Python 3.12 and Node.js.

```
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
build.bat
```

`build.bat` builds the React page (`ui/`) and packs it with the Python side
into one `FREE TRIAL LINKS.exe`.

- `app.py`: the window (pywebview), the clipboard, sharing, and the bridge
  to the page.
- `free_trial_links.py`: the Infloww automation. It can also run on its own:
  `python free_trial_links.py`, `--only NAME`, or `--list`.
- `infloww_uia.py`: UI Automation helpers.
- `ui/`: the React interface (Vite).
