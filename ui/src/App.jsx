import { useCallback, useEffect, useMemo, useRef, useState } from 'react'

// ---------------------------------------------------------------------------
// Bridge to the Python side (pywebview). In a normal browser (npm run dev)
// there is no Python, so a small fake backend keeps the page usable.
// ---------------------------------------------------------------------------
const today = new Date()
const iso = (d) => d.toISOString().slice(0, 10)
const addDays = (d, n) => new Date(d.getTime() + n * 86400000)

const DEMO = {
  running: false,
  settings: { name: '30 days free trial', limit: 'No limits', expiration: '30 days', duration: '1 month' },
  creators: [
    // made-up examples, only shown in a plain browser (npm run dev)
    { name: 'DEMO A', status: 'ok', link: 'https://onlyfans.com/example_a/trial/0000000000example0000000000aaaa', expires: iso(addDays(today, 30)) },
    { name: 'DEMO B', status: 'soon', link: 'https://onlyfans.com/example_b/trial/0000000000example0000000000bbbb', expires: iso(addDays(today, 2)) },
    { name: 'DEMO C', status: 'expired', link: 'https://onlyfans.com/example_c/trial/0000000000example0000000000cccc', expires: iso(addDays(today, -1)) },
    { name: 'DEMO D', status: 'none' },
    { name: 'DEMO FREE', status: 'free' },
  ],
}

function api() {
  return window.pywebview?.api ?? null
}

async function call(method, ...args) {
  const a = api()
  if (a) return a[method](...args)
  // browser preview
  if (method === 'get_state') return DEMO
  if (method === 'copy') { try { await navigator.clipboard.writeText(args[0]) } catch { /* ignore */ } return true }
  if (method === 'copy_all') return DEMO.creators.filter((c) => c.link && c.status !== 'expired').length
  return false
}

// ---------------------------------------------------------------------------
// Small pieces
// ---------------------------------------------------------------------------
const STATUS = {
  ok: { label: 'Ready', cls: 'ok' },
  soon: { label: 'Expires soon', cls: 'soon' },
  expired: { label: 'Expired', cls: 'expired' },
  none: { label: 'No link yet', cls: 'none' },
  free: { label: 'Free account', cls: 'free' },
}

const FILTERS = [
  { key: 'all', label: 'All' },
  { key: 'ready', label: 'Ready', test: (c) => c.status === 'ok' || c.status === 'soon' },
  { key: 'missing', label: 'Missing', test: (c) => c.status === 'none' || c.status === 'expired' },
  { key: 'free', label: 'Free', test: (c) => c.status === 'free' },
]

function hue(name) {
  let h = 0
  for (const ch of name) h = (h * 31 + ch.charCodeAt(0)) % 360
  return h
}

function Avatar({ name, dim }) {
  const h = hue(name)
  const words = name.replace(/[^A-Za-z0-9 ]/g, '').split(/\s+/).filter(Boolean)
  const initials = (words.length > 1 ? words.map((w) => w[0]).join('') : words[0] ?? '').slice(0, 2).toUpperCase()
  return (
    <div
      className={'avatar' + (dim ? ' dim' : '')}
      style={{ background: `linear-gradient(135deg, hsl(${h} 70% 58%), hsl(${(h + 40) % 360} 70% 45%))` }}
    >
      {initials || '?'}
    </div>
  )
}

function fmtDate(s) {
  if (!s) return ''
  const d = new Date(s + 'T00:00:00')
  return d.toLocaleDateString(undefined, { day: 'numeric', month: 'short' })
}

// Whole days from today until the expiry date (a link made Dec 9 expires
// Jan 8: 30 today, 29 tomorrow, ...). `now` is passed in so the count is
// redone when the clock passes midnight while the app is open.
function daysLeft(s, now = Date.now()) {
  if (!s) return null
  const d = new Date(s + 'T00:00:00')
  const t = new Date(now); t.setHours(0, 0, 0, 0)
  return Math.round((d - t) / 86400000)
}

function liveStatus(c, now) {
  if (!c.expires || c.status === 'free') return c.status
  const left = daysLeft(c.expires, now)
  return left <= 0 ? 'expired' : left <= 3 ? 'soon' : 'ok'
}

const COPY_FORMATS = [
  { key: 'table', label: 'Table', hint: 'For Google Docs / Sheets - pastes as a table' },
  { key: 'text', label: 'Text list', hint: '“NAME: link” on each line - for Discord' },
  { key: 'json', label: 'JSON', hint: 'For other tools and scripts' },
]

const Icon = {
  link: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M10 13a5 5 0 0 0 7.07 0l3-3a5 5 0 0 0-7.07-7.07l-1.5 1.5" />
      <path d="M14 11a5 5 0 0 0-7.07 0l-3 3a5 5 0 0 0 7.07 7.07l1.5-1.5" />
    </svg>
  ),
  copy: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <rect x="9" y="9" width="12" height="12" rx="2.5" />
      <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1" />
    </svg>
  ),
  check: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round">
      <path d="M20 6 9 17l-5-5" />
    </svg>
  ),
  refresh: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M21 12a9 9 0 1 1-2.64-6.36" />
      <path d="M21 3v6h-6" />
    </svg>
  ),
  search: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
      <circle cx="11" cy="11" r="7" />
      <path d="m20 20-3.5-3.5" />
    </svg>
  ),
  play: (
    <svg viewBox="0 0 24 24" fill="currentColor"><path d="M7 4.5v15a1 1 0 0 0 1.5.86l12.5-7.5a1 1 0 0 0 0-1.72L8.5 3.64A1 1 0 0 0 7 4.5Z" /></svg>
  ),
  stop: (
    <svg viewBox="0 0 24 24" fill="currentColor"><rect x="6" y="6" width="12" height="12" rx="2" /></svg>
  ),
  share: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <circle cx="18" cy="5" r="3" /><circle cx="6" cy="12" r="3" /><circle cx="18" cy="19" r="3" />
      <path d="m8.6 13.5 6.8 4M15.4 6.5l-6.8 4" />
    </svg>
  ),
  download: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M12 3v12" /><path d="m7 10 5 5 5-5" /><path d="M5 21h14" />
    </svg>
  ),
  chevron: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
      <path d="m6 9 6 6 6-6" />
    </svg>
  ),
}

// ---------------------------------------------------------------------------
// The app
// ---------------------------------------------------------------------------
export default function App() {
  const [state, setState] = useState(null)
  const [running, setRunning] = useState(false)
  const [progress, setProgress] = useState(null)
  const [log, setLog] = useState([])
  const [logOpen, setLogOpen] = useState(false)
  const [query, setQuery] = useState('')
  const [filter, setFilter] = useState('all')
  const [copied, setCopied] = useState(null)
  const [toast, setToast] = useState(null)
  const [confirm, setConfirm] = useState(null)
  const [justUpdated, setJustUpdated] = useState(null)
  const [now, setNow] = useState(() => Date.now())
  const [menuOpen, setMenuOpen] = useState(false)
  const [importing, setImporting] = useState(null)   // {text, preview} while the Import window is open
  const [selected, setSelected] = useState(() => new Set())   // creators ticked for "Get links"
  const [update, setUpdate] = useState(null)   // {version, notes, stage?, pct?, error?} when a newer version is out

  // look for a newer version on start, then every 4 hours
  useEffect(() => {
    if (!state) return
    let alive = true
    const look = async () => {
      const u = await call('check_update')
      if (alive && u) setUpdate((cur) => (cur?.stage ? cur : u))
    }
    const first = setTimeout(look, 1500)
    const every = setInterval(look, 4 * 3600 * 1000)
    return () => { alive = false; clearTimeout(first); clearInterval(every) }
  }, [!!state])   // eslint-disable-line react-hooks/exhaustive-deps

  async function installUpdate() {
    setUpdate((u) => ({ ...u, stage: 'download', pct: 0, error: null }))
    const res = await call('install_update')
    if (!res?.ok) setUpdate((u) => ({ ...u, stage: 'error', error: res?.error || 'Update failed' }))
  }

  function toggleSelect(name) {
    setSelected((s) => {
      const n = new Set(s)
      if (n.has(name)) n.delete(name); else n.add(name)
      return n
    })
  }

  // re-count the days left every minute (so it ticks over at midnight)
  useEffect(() => {
    const t = setInterval(() => setNow(Date.now()), 60000)
    return () => clearInterval(t)
  }, [])

  // close the copy menu on any outside click
  useEffect(() => {
    if (!menuOpen) return
    const close = () => setMenuOpen(false)
    window.addEventListener('click', close)
    return () => window.removeEventListener('click', close)
  }, [menuOpen])
  const searchRef = useRef(null)
  const toastTimer = useRef(null)
  const logEnd = useRef(null)

  const showToast = useCallback((text, kind = 'info') => {
    setToast({ text, kind, id: Date.now() })
    clearTimeout(toastTimer.current)
    toastTimer.current = setTimeout(() => setToast(null), 2200)
  }, [])

  const load = useCallback(async () => {
    const s = await call('get_state')
    setState(s)
    setRunning(!!s.running)
  }, [])

  // first load: wait for pywebview to inject its api (or use the demo)
  useEffect(() => {
    if (api()) { load(); return }
    const onReady = () => load()
    window.addEventListener('pywebviewready', onReady)
    const t = setTimeout(() => { if (!api()) load() }, 600)
    return () => { window.removeEventListener('pywebviewready', onReady); clearTimeout(t) }
  }, [load])

  // live updates pushed from Python
  useEffect(() => {
    window.__ftl = (ev) => {
      switch (ev.type) {
        case 'log':
          setLog((l) => [...l.slice(-400), { text: ev.text, t: new Date() }])
          break
        case 'running':
          setRunning(ev.running)
          if (ev.running) { setProgress(null) }
          else {
            setProgress(null)
            const s = ev.summary
            if (s?.error) showToast(s.error, 'error')
            else if (s) showToast(
              s.failed?.length ? `Got ${s.done} links · ${s.failed.length} need a retry` : `Done - got ${s.done} links`,
              s.failed?.length ? 'warn' : 'ok')
          }
          break
        case 'progress':
          setProgress({ i: ev.i, total: ev.total, name: ev.name })
          break
        case 'creator':
          setState((s) => {
            if (!s) return s
            const list = s.creators.some((c) => c.name === ev.creator.name)
              ? s.creators.map((c) => (c.name === ev.creator.name ? ev.creator : c))
              : [...s.creators, ev.creator]
            return { ...s, creators: list }
          })
          setJustUpdated(ev.creator.name)
          setTimeout(() => setJustUpdated((n) => (n === ev.creator.name ? null : n)), 1800)
          break
        case 'state':
          setState(ev.state)
          break
        case 'update':
          setUpdate((u) => ({ ...u, stage: ev.stage, pct: ev.pct ?? u?.pct, error: ev.error }))
          break
        default:
      }
    }
    return () => { window.__ftl = undefined }
  }, [showToast])

  useEffect(() => { if (logOpen) logEnd.current?.scrollIntoView({ block: 'end' }) }, [log, logOpen])

  // Ctrl+F / "/" focuses the search box
  useEffect(() => {
    const onKey = (e) => {
      if ((e.ctrlKey && e.key.toLowerCase() === 'f') || (e.key === '/' && document.activeElement !== searchRef.current)) {
        e.preventDefault(); searchRef.current?.focus(); searchRef.current?.select()
      }
      if (e.key === 'Escape') { setConfirm(null); if (document.activeElement === searchRef.current) setQuery('') }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])

  const hideFree = state?.prefs?.hide_free ?? true
  const allCreators = useMemo(
    () => (state?.creators ?? []).map((c) => ({ ...c, status: liveStatus(c, now) })),
    [state, now])
  const freeCount = useMemo(() => allCreators.filter((c) => c.status === 'free').length, [allCreators])
  // Free accounts can't have a trial link - hidden unless switched on
  const creators = useMemo(
    () => (hideFree ? allCreators.filter((c) => c.status !== 'free') : allCreators),
    [allCreators, hideFree])

  async function toggleFree() {
    const next = !hideFree
    setState((s) => ({ ...s, prefs: { ...(s.prefs || {}), hide_free: next } }))
    if (next && filter === 'free') setFilter('all')
    await call('set_pref', 'hide_free', next)
  }
  const counts = useMemo(() => {
    const c = { ready: 0, soon: 0, missing: 0, free: 0 }
    for (const x of creators) {
      if (x.status === 'ok') c.ready++
      else if (x.status === 'soon') { c.ready++; c.soon++ }
      else if (x.status === 'free') c.free++
      else c.missing++
    }
    return c
  }, [creators])

  const shown = useMemo(() => {
    const q = query.trim().toLowerCase()
    const f = FILTERS.find((x) => x.key === filter)
    const list = creators.filter((c) => (!q || c.name.toLowerCase().includes(q)) && (!f?.test || f.test(c)))
    // skipped (free) accounts go to the bottom; everyone keeps their A-Z order
    return [...list.filter((c) => c.status !== 'free'), ...list.filter((c) => c.status === 'free')]
  }, [creators, query, filter])

  // ticked creators that can actually get a link (free accounts never count)
  const selectedNames = allCreators.filter((c) => selected.has(c.name) && c.status !== 'free').map((c) => c.name)
  const selectable = shown.filter((c) => c.status !== 'free')

  async function copyOne(c) {
    if (!c.link) {
      showToast(c.status === 'free' ? `${c.name} is a free account - no trial link` : `${c.name} has no link yet - press Get links`, 'warn')
      return
    }
    await call('copy', c.link)
    setCopied(c.name)
    setTimeout(() => setCopied((n) => (n === c.name ? null : n)), 1500)
    showToast(c.status === 'expired' ? `Copied ${c.name}'s link - but it has expired` : `Copied ${c.name}'s link`,
      c.status === 'expired' ? 'warn' : 'ok')
  }

  async function copyAll(fmt) {
    setMenuOpen(false)
    const n = await call('copy_all', fmt)
    const what = { table: 'as a table - paste into Google Docs or Sheets', text: 'one per line', json: 'as JSON' }[fmt]
    showToast(n ? `Copied ${n} links ${what}` : 'No links yet - press Get links first', n ? 'ok' : 'warn')
  }

  async function share() {
    setMenuOpen(false)
    const n = await call('share_code')
    showToast(n ? `Share code for ${n} creators copied - send it, they press Import and paste`
      : 'Preview only - open the app to share', n ? 'ok' : 'warn')
  }

  async function openImport() {
    setMenuOpen(false)
    const clip = (await call('read_clipboard')) || ''
    const text = clip.trim().startsWith('FTL1-') ? clip.trim() : ''
    setImporting({ text, preview: text ? await call('preview_import', text) : null })
  }

  async function onImportText(text) {
    setImporting((s) => ({ ...s, text }))
    const preview = text.trim() ? await call('preview_import', text) : null
    setImporting((s) => (s && s.text === text ? { ...s, preview } : s))
  }

  async function doImport() {
    const res = await call('apply_import', importing.text)
    if (res?.ok) {
      setState(res.state)
      setImporting(null)
      showToast(`Imported ${res.state.creators.length} creators`, 'ok')
    } else {
      setImporting((s) => ({ ...s, preview: { ok: false, error: res?.error || 'Import failed' } }))
    }
  }

  // only: just these creators; redo: look again even if saved;
  // fresh: make a brand-new link even if theirs still has days left
  async function start(only, redo, fresh) {
    setLogOpen(true)
    const ok = await call('get_links', only ?? null, !!redo, !!fresh)
    if (ok) setRunning(true)
    else if (!api()) showToast('Preview only - open the app to talk to Infloww', 'warn')
  }

  if (!state) {
    return <div className="loading"><div className="spinner" /></div>
  }

  const pct = progress ? Math.round(((progress.i - 1) / progress.total) * 100) : 0

  return (
    <div className="app">
      {/* header */}
      <header className="header">
        <div className="brand">
          <div className="logo">{Icon.link}</div>
          <div>
            <h1>Free Trial Links {state.version && <span className="version">v{state.version}</span>}</h1>
            <div className="chips">
              <span className="chip">{state.settings.limit}</span>
              <span className="chip">Offer {state.settings.expiration}</span>
              <span className="chip">Trial {state.settings.duration}</span>
            </div>
          </div>
        </div>
        <div className="actions">
          <button className="btn ghost" onClick={share} disabled={!creators.length} title="Copy one code with this whole list - for a friend's app">
            {Icon.share} Share
          </button>
          <button className="btn ghost" onClick={openImport} disabled={running} title="Paste a share code from someone else">
            {Icon.download} Import
          </button>
          <div className="menu-wrap" onClick={(e) => e.stopPropagation()}>
            <button className="btn ghost" onClick={() => setMenuOpen(!menuOpen)} disabled={!counts.ready}>
              {Icon.copy} Copy all <span className={`chev-sm${menuOpen ? ' up' : ''}`}>{Icon.chevron}</span>
            </button>
            {menuOpen && (
              <div className="menu">
                <div className="menu-title">Copy all {counts.ready} links as…</div>
                {COPY_FORMATS.map((f) => (
                  <button key={f.key} className="menu-item" onClick={() => copyAll(f.key)}>
                    <span className="menu-label">{f.label}</span>
                    <span className="menu-hint">{f.hint}</span>
                  </button>
                ))}
              </div>
            )}
          </div>
          {running ? (
            <button className="btn danger" onClick={() => call('stop')}>{Icon.stop} Stop</button>
          ) : (
            selectedNames.length ? (
              <>
                <button className="btn ghost" onClick={() => setConfirm({ names: selectedNames })}
                  title="Make brand-new 30-day links for the ticked creators, replacing the ones listed">
                  {Icon.refresh} Fresh links
                </button>
                <button className="btn primary" onClick={() => { start(selectedNames, true); setSelected(new Set()) }}
                  title="Look up only the ticked creators (free accounts are never included)">
                  {Icon.play} Get links for {selectedNames.length} selected
                </button>
              </>
            ) : (
              <button className="btn primary" onClick={() => start()}
                title="Every creator without a fresh link (free accounts are skipped)">
                {Icon.play} Get links{counts.missing ? <span className="badge">{counts.missing}</span> : null}
              </button>
            )
          )}
        </div>
      </header>

      {/* update available */}
      {update && (
        <section className={`update ${update.stage === 'error' ? 'bad' : ''}`}>
          <div className="update-icon">{Icon.download}</div>
          <div className="update-text">
            {update.stage === 'download' ? (
              <><b>Downloading v{update.version}…</b> {update.pct ?? 0}%
                <div className="bar"><div className="bar-fill" style={{ width: `${Math.max(update.pct ?? 0, 2)}%` }} /></div></>
            ) : update.stage === 'restart' ? (
              <b>Restarting into v{update.version}…</b>
            ) : update.stage === 'error' ? (
              <><b>Update didn’t work:</b> {update.error}</>
            ) : (
              <><b>Version {update.version} is out</b>{update.notes ? <span className="update-notes"> - {update.notes}</span> : null}</>
            )}
          </div>
          {(!update.stage || update.stage === 'error') && (
            <>
              <button className="btn primary small" onClick={installUpdate} disabled={running}
                title={running ? 'Wait until Get links has finished' : 'Download it and restart - your links stay'}>
                {update.stage === 'error' ? 'Try again' : 'Update now'}
              </button>
              <button className="update-later" onClick={() => setUpdate(null)}>Later</button>
            </>
          )}
        </section>
      )}

      {/* stats */}
      <section className={`stats${hideFree ? ' three' : ''}`}>
        <Stat label="Ready to share" value={counts.ready} tone="ok" active={filter === 'ready'} onClick={() => setFilter(filter === 'ready' ? 'all' : 'ready')} />
        <Stat label="Expiring in 3 days" value={counts.soon} tone="soon" />
        <Stat label="Still to get" value={counts.missing} tone="missing" active={filter === 'missing'} onClick={() => setFilter(filter === 'missing' ? 'all' : 'missing')} />
        {!hideFree && (
          <Stat label="Free accounts" value={counts.free} tone="free" active={filter === 'free'} onClick={() => setFilter(filter === 'free' ? 'all' : 'free')} />
        )}
      </section>

      {/* progress */}
      {running && (
        <section className="progress">
          <div className="progress-top">
            <div className="pulse" />
            <div className="progress-text">
              {progress ? <>Working on <b>{progress.name}</b> · {progress.i} of {progress.total}</> : 'Starting - reading creators from Infloww…'}
            </div>
            <div className="progress-hint">Leave the mouse and keyboard alone</div>
          </div>
          <div className="bar"><div className="bar-fill" style={{ width: progress ? `${Math.max(pct, 2)}%` : '2%' }} /></div>
        </section>
      )}

      {/* toolbar */}
      <section className="toolbar">
        <div className="search">
          {Icon.search}
          <input ref={searchRef} value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search creators…" spellCheck={false} />
          {query && <button className="clear" onClick={() => setQuery('')}>×</button>}
          <kbd>Ctrl F</kbd>
        </div>
        <button
          className={`toggle${hideFree ? '' : ' on'}`}
          onClick={toggleFree}
          title={hideFree ? 'Show the free accounts (they can’t have a trial link)' : 'Hide the free accounts'}
        >
          <span className="switch"><span className="knob" /></span>
          Free accounts
          <span className="count">{freeCount}</span>
        </button>
        <div className="segmented">
          {FILTERS.filter((f) => !(hideFree && f.key === 'free')).map((f) => (
            <button key={f.key} className={filter === f.key ? 'on' : ''} onClick={() => setFilter(f.key)}>
              {f.label}
              <span className="count">{f.test ? creators.filter(f.test).length : creators.length}</span>
            </button>
          ))}
        </div>
      </section>

      {/* list */}
      <section className="list">
        <div className="list-head">
          <span className="who">
            <Check
              on={selectable.length > 0 && selectable.every((c) => selected.has(c.name))}
              some={selectable.some((c) => selected.has(c.name))}
              disabled={running || !selectable.length}
              title="Tick everyone shown"
              onClick={() => setSelected((s) => {
                const all = selectable.every((c) => s.has(c.name))
                const n = new Set(s)
                selectable.forEach((c) => (all ? n.delete(c.name) : n.add(c.name)))
                return n
              })}
            />
            Creator
            {selectedNames.length > 0 && (
              <button className="clear-sel" onClick={() => setSelected(new Set())}>
                {selectedNames.length} selected · clear
              </button>
            )}
          </span>
          <span>Free trial link</span><span>Expires</span><span />
        </div>
        <div className="rows">
          {shown.length === 0 && (
            <div className="empty">
              {creators.length === 0
                ? <>No creators yet - press <b>Get links</b> to read them from Infloww,<br />or <b>Import</b> a share code someone sent you.</>
                : 'Nobody matches.'}
            </div>
          )}
          {shown.map((c) => {
            const st = STATUS[c.status] ?? STATUS.none
            const left = daysLeft(c.expires, now)
            const isCopied = copied === c.name
            const isCurrent = running && progress?.name === c.name
            return (
              <div
                key={c.name}
                className={`row ${st.cls}${isCurrent ? ' current' : ''}${justUpdated === c.name ? ' flash' : ''}`}
                onClick={() => copyOne(c)}
                title={c.link ? 'Click to copy' : ''}
              >
                <div className="who">
                  <Check
                    on={selected.has(c.name)}
                    disabled={running || c.status === 'free'}
                    title={c.status === 'free' ? 'Free account - no trial link possible' : `Tick ${c.name} to get just their link`}
                    onClick={() => toggleSelect(c.name)}
                  />
                  <Avatar name={c.name} dim={c.status === 'free'} />
                  <span className="name">{c.name}</span>
                </div>
                <div className="link">
                  {c.link ? (
                    <span className="url">
                      <span className="host">onlyfans.com/</span>
                      {c.link.replace(/^https?:\/\/(www\.)?onlyfans\.com\//, '')}
                    </span>
                  ) : (
                    <span className="placeholder">{c.status === 'free' ? 'Free account - skipped' : 'No link yet'}</span>
                  )}
                </div>
                <div className="exp">
                  {c.expires ? (
                    <>
                      <span className={`pill ${st.cls}`} title={`Offer ends ${fmtDate(c.expires)}`}>
                        {c.status === 'expired' ? 'Expired' : `${left} day${left === 1 ? '' : 's'} left`}
                      </span>
                      <span className="exp-date">{fmtDate(c.expires)}</span>
                    </>
                  ) : (
                    <span className={`pill ${st.cls}`}>{st.label}</span>
                  )}
                </div>
                <div className="row-actions" onClick={(e) => e.stopPropagation()}>
                  {c.status !== 'free' && (
                    <button
                      className="icon-btn"
                      title={`Get ${c.name}'s link now (just this one)`}
                      disabled={running}
                      onClick={() => setConfirm(c)}
                    >
                      {Icon.refresh}
                    </button>
                  )}
                  <button className={`copy-btn${isCopied ? ' done' : ''}`} disabled={!c.link} onClick={() => copyOne(c)}>
                    {isCopied ? <>{Icon.check} Copied</> : <>{Icon.copy} Copy</>}
                  </button>
                </div>
              </div>
            )
          })}
        </div>
      </section>

      {/* activity log */}
      <section className={`log ${logOpen ? 'open' : ''}`}>
        <button className="log-head" onClick={() => setLogOpen(!logOpen)}>
          <span className={`dot ${running ? 'live' : ''}`} />
          Activity
          <span className="log-last">{log.length ? log[log.length - 1].text : 'Nothing yet'}</span>
          <span className="chev">{Icon.chevron}</span>
        </button>
        {logOpen && (
          <div className="log-body">
            {log.length === 0 && <div className="log-line dim">Nothing yet.</div>}
            {log.map((l, i) => (
              <div key={i} className={`log-line${l.text.startsWith('!') || l.text.includes('FAILED') ? ' bad' : ''}`}>
                <span className="time">{l.t.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })}</span>
                {l.text}
              </div>
            ))}
            <div ref={logEnd} />
          </div>
        )}
      </section>

      {/* confirm */}
      {confirm && (
        <div className="modal-bg" onClick={() => setConfirm(null)}>
          {confirm.names ? (
            /* fresh links for the ticked creators */
            <div className="modal" onClick={(e) => e.stopPropagation()}>
              <h3>Make fresh links for {confirm.names.length} creator{confirm.names.length === 1 ? '' : 's'}?</h3>
              <p>
                Makes a brand-new 30-day “{state.settings.name}” link in Infloww for{' '}
                <b>{confirm.names.slice(0, 6).join(', ')}{confirm.names.length > 6 ? ` and ${confirm.names.length - 6} more` : ''}</b>,
                even if their current one still has days left. The list then shows the new link.
                The old links aren’t deleted in Infloww, so anyone using them isn’t cut off.
              </p>
              <div className="modal-actions">
                <button className="btn ghost" onClick={() => setConfirm(null)}>Cancel</button>
                <button className="btn primary" autoFocus onClick={() => {
                  const n = confirm.names; setConfirm(null); setSelected(new Set()); start(n, true, true)
                }}>
                  {Icon.refresh} Make fresh links
                </button>
              </div>
            </div>
          ) : (
            /* one creator: check again, or replace with a fresh link */
            <div className="modal" onClick={(e) => e.stopPropagation()}>
              <h3>{confirm.name}</h3>
              <p>
                {confirm.link ? (
                  <>Their link {confirm.status === 'expired' ? 'has expired' : <>has <b>{daysLeft(confirm.expires, now)} days left</b></>}.{' '}</>
                ) : 'No link yet. '}
                Only {confirm.name} is done - nobody else. Leave the mouse alone while it runs.
              </p>
              <div className="choice-list">
                <button className="choice" onClick={() => { const c = confirm; setConfirm(null); start([c.name], true) }}>
                  <span className="choice-icon">{Icon.play}</span>
                  <span>
                    <b>Check again</b>
                    <span className="menu-hint">Uses their “{state.settings.name}” link if it’s still fresh, otherwise makes a new one</span>
                  </span>
                </button>
                <button className="choice accent" autoFocus onClick={() => { const c = confirm; setConfirm(null); start([c.name], true, true) }}>
                  <span className="choice-icon">{Icon.refresh}</span>
                  <span>
                    <b>Make a fresh link</b>
                    <span className="menu-hint">A brand-new 30-day link replaces this one in the list (the old one keeps working in Infloww)</span>
                  </span>
                </button>
              </div>
              <div className="modal-actions">
                <button className="btn ghost" onClick={() => setConfirm(null)}>Cancel</button>
              </div>
            </div>
          )}
        </div>
      )}

      {/* import */}
      {importing && (
        <div className="modal-bg" onClick={() => setImporting(null)}>
          <div className="modal wide" onClick={(e) => e.stopPropagation()}>
            <h3>Import a shared list</h3>
            <p>Paste the share code someone sent you (it starts with <code>FTL1-</code>). Your list is replaced with theirs.</p>
            <textarea
              className="code-box"
              autoFocus
              spellCheck={false}
              placeholder="FTL1-…"
              value={importing.text}
              onChange={(e) => onImportText(e.target.value)}
            />
            <div className={`import-preview ${importing.preview ? (importing.preview.ok ? 'ok' : 'bad') : ''}`}>
              {!importing.preview && 'Waiting for a code…'}
              {importing.preview?.ok && <>{Icon.check} {importing.preview.creators} creators · {importing.preview.links} links · {importing.preview.free} free accounts</>}
              {importing.preview && !importing.preview.ok && importing.preview.error}
            </div>
            <div className="modal-actions">
              <button className="btn ghost" onClick={() => setImporting(null)}>Cancel</button>
              <button className="btn primary" disabled={!importing.preview?.ok} onClick={doImport}>
                {Icon.download} Import
              </button>
            </div>
          </div>
        </div>
      )}

      {/* toast */}
      {toast && <div key={toast.id} className={`toast ${toast.kind}`}>{toast.kind === 'ok' && Icon.check}{toast.text}</div>}
    </div>
  )
}

function Check({ on, some, disabled, title, onClick }) {
  return (
    <button
      className={`check${on ? ' on' : some ? ' some' : ''}`}
      disabled={disabled}
      title={title}
      onClick={(e) => { e.stopPropagation(); onClick() }}
    >
      {on ? Icon.check : some ? <span className="dash" /> : null}
    </button>
  )
}

function Stat({ label, value, tone, onClick, active }) {
  return (
    <button className={`stat ${tone}${active ? ' active' : ''}${onClick ? '' : ' static'}`} onClick={onClick} disabled={!onClick}>
      <span className="stat-value">{value}</span>
      <span className="stat-label">{label}</span>
    </button>
  )
}
