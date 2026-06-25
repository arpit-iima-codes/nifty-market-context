"""Decision Cockpit — server-renders a single-file HTML dashboard."""
from __future__ import annotations

from fastapi import APIRouter
from fastapi.responses import HTMLResponse

router = APIRouter(tags=["cockpit"])

_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>NIFTY Market Context — Decision Cockpit</title>
<style>
  :root {
    --bg: #0f1117; --surface: #1a1d27; --border: #2a2d3a;
    --text: #e2e4ec; --muted: #7a7f94; --accent: #5b8dee;
    --risk-on: #22c55e; --risk-off: #ef4444; --cautious: #f59e0b;
    --neutral-c: #7a7f94; --mixed: #a78bfa; --supportive: #22c55e; --headwind: #ef4444;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { background: var(--bg); color: var(--text); font-family: -apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif; font-size: 14px; line-height: 1.6; }

  /* ── Header ── */
  header { background: var(--surface); border-bottom: 1px solid var(--border); padding: 12px 16px; display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; }
  header h1 { font-size: 15px; font-weight: 600; letter-spacing: .02em; color: var(--text); }
  .header-right { display: flex; align-items: center; gap: 10px; flex-shrink: 0; }
  .meta { font-size: 12px; color: var(--muted); }
  .version-select { background: var(--surface); color: var(--text); border: 1px solid var(--border); border-radius: 6px; padding: 5px 10px; font-size: 13px; cursor: pointer; max-width: 260px; }
  .version-select:focus { outline: none; border-color: var(--accent); }
  .refresh-btn { background: var(--accent); color: #fff; border: none; border-radius: 6px; padding: 6px 14px; font-size: 13px; cursor: pointer; white-space: nowrap; }
  .refresh-btn:hover { opacity: .85; }

  /* ── Layout ── */
  main { max-width: 900px; margin: 20px auto; padding: 0 14px 40px; }
  .card { background: var(--surface); border: 1px solid var(--border); border-radius: 10px; padding: 18px; margin-bottom: 16px; }
  .card-header { display: flex; align-items: center; gap: 8px; margin-bottom: 14px; flex-wrap: wrap; }
  .card-header h2 { font-size: 18px; font-weight: 700; }

  /* ── Chips ── */
  .chip { display: inline-block; padding: 2px 10px; border-radius: 20px; font-size: 12px; font-weight: 600; text-transform: uppercase; letter-spacing: .04em; white-space: nowrap; }
  .chip-risk_on, .chip-supportive { background: #14532d; color: #4ade80; }
  .chip-risk_off, .chip-headwind   { background: #450a0a; color: #f87171; }
  .chip-cautious                   { background: #451a03; color: #fbbf24; }
  .chip-neutral                    { background: #1e1e2a; color: #94a3b8; }
  .chip-mixed                      { background: #2e1065; color: #c4b5fd; }

  /* ── Sections ── */
  section { margin-bottom: 20px; }
  section h3 { font-size: 12px; font-weight: 600; text-transform: uppercase; letter-spacing: .06em; color: var(--muted); margin-bottom: 10px; }
  p { color: var(--text); }

  /* ── Factor rows ── */
  .factor-row { display: flex; flex-direction: column; align-items: flex-start; gap: 5px; padding: 12px 0; border-bottom: 1px solid var(--border); }
  .factor-row:last-child { border-bottom: none; }
  .factor-name { font-weight: 600; word-break: break-word; }
  .factor-note { color: var(--muted); word-break: break-word; }
  .inline-sources { display: flex; flex-wrap: wrap; gap: 4px; margin-top: 2px; }

  /* ── Conflicts ── */
  .consensus-list, .disclaimer-list { list-style: disc; padding-left: 20px; color: var(--muted); }
  .consensus-list li, .disclaimer-list li { margin-bottom: 4px; }
  .conflict { padding: 10px 0; border-bottom: 1px solid var(--border); }
  .conflict:last-child { border-bottom: none; }
  .conflict-topic { font-weight: 600; margin-bottom: 8px; }
  .views { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
  .view-box { background: #12141f; border-radius: 6px; padding: 10px; font-size: 13px; color: var(--muted); }
  .view-label { font-size: 11px; font-weight: 600; text-transform: uppercase; color: var(--accent); margin-bottom: 4px; }

  /* ── Sources ── */
  .source-link { display: inline-block; margin: 4px 6px 4px 0; color: var(--accent); text-decoration: none; font-size: 13px; border: 1px solid var(--border); border-radius: 5px; padding: 2px 8px; }
  .source-link:hover { background: var(--border); }
  .source-tier { font-size: 10px; margin-left: 4px; color: var(--muted); }

  .empty { text-align: center; padding: 60px 20px; color: var(--muted); font-size: 16px; }
  .error { color: #f87171; }

  /* ── Mobile ── */
  @media (max-width: 600px) {
    header { padding: 10px 12px; }
    header h1 { font-size: 13px; }
    .meta { display: none; }

    main { margin: 12px auto; padding: 0 10px 32px; }
    .card { padding: 14px 12px; }
    .card-header h2 { font-size: 16px; }

    /* Conflict views stack vertically */
    .views { grid-template-columns: 1fr; }

    .source-link { font-size: 12px; }
  }
</style>
</head>
<body>
<header>
  <h1>NIFTY Market Context — Decision Cockpit</h1>
  <div class="header-right">
    <select class="version-select" id="version-select" onchange="onVersionChange(this.value)">
      <option value="latest">Latest</option>
    </select>
    <span class="meta" id="last-refreshed">—</span>
    <button class="refresh-btn" id="refresh-btn" onclick="loadContext()">Refresh</button>
  </div>
</header>
<main id="main">
  <div class="empty">Loading…</div>
</main>

<script>
function chip(label) {
  return `<span class="chip chip-${label}">${label.replace(/_/g,' ')}</span>`;
}

function fmtDate(iso) {
  try {
    return new Date(iso).toLocaleString('en-IN', {timeZone:'Asia/Kolkata', dateStyle:'medium', timeStyle:'short'});
  } catch { return iso; }
}

async function loadHistory() {
  try {
    const res = await fetch('/api/market-context/history');
    if (!res.ok) return;
    const entries = await res.json();
    const sel = document.getElementById('version-select');
    const cur = sel.value;
    sel.innerHTML = '<option value="latest">Latest</option>';
    entries.forEach(e => {
      const opt = document.createElement('option');
      opt.value = e.index;
      opt.textContent = `${fmtDate(e.received_at)}  ·  ${e.session.replace(/_/g,' ')}  ·  ${e.overall_bias_label.replace(/_/g,' ')}`;
      sel.appendChild(opt);
    });
    if ([...sel.options].some(o => o.value === cur)) sel.value = cur;
  } catch(_) {}
}

function onVersionChange(val) {
  const btn = document.getElementById('refresh-btn');
  if (val === 'latest') {
    btn.disabled = false;
    btn.style.opacity = '';
    loadContext();
  } else {
    btn.disabled = true;
    btn.style.opacity = '0.4';
    loadHistoryEntry(parseInt(val, 10));
  }
}

async function loadHistoryEntry(index) {
  const main = document.getElementById('main');
  main.innerHTML = '<div class="empty">Loading…</div>';
  try {
    const res = await fetch(`/api/market-context/history/${index}`);
    if (!res.ok) throw new Error('HTTP ' + res.status);
    render(await res.json());
  } catch(e) {
    main.innerHTML = `<div class="empty error">Error loading version: ${esc(e.message)}</div>`;
  }
}

function renderSources(ids, sourceMap) {
  if (!ids || !ids.length) return '';
  const links = ids.map(id => {
    const s = sourceMap[id];
    if (!s) return '';
    return `<a class="source-link" href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.title)}<span class="source-tier">${esc(s.tier)}</span></a>`;
  }).filter(Boolean).join('');
  return links ? `<div class="inline-sources">${links}</div>` : '';
}

function renderFactor(f, sourceMap) {
  return `<div class="factor-row">
    <span class="factor-name">${esc(f.factor)}</span>
    ${chip(f.label)}
    <span class="factor-note">${esc(f.note)}</span>
    ${renderSources(f.source_ids, sourceMap)}
  </div>`;
}

function esc(s) {
  const d = document.createElement('div'); d.textContent = String(s ?? ''); return d.innerHTML;
}

function render(ctx) {
  const main = document.getElementById('main');
  const sourceMap = Object.fromEntries((ctx.sources || []).map(s => [s.id, s]));
  const referencedIds = new Set([
    ...(ctx.macro_context || []).flatMap(f => f.source_ids || []),
    ...(ctx.micro_context || []).flatMap(f => f.source_ids || []),
    ...(ctx.conflicts || []).flatMap(c => c.source_ids || []),
  ]);
  const unreferencedSources = (ctx.sources || []).filter(s => !referencedIds.has(s.id));

  main.innerHTML = `
  <div class="card">
    <div class="card-header">
      <h2>${esc(ctx.market)}</h2>
      ${chip(ctx.overall_bias_label)}
      <span class="chip" style="background:#1a1d27;color:#7a7f94;">${esc(ctx.session.replace(/_/g,' '))}</span>
      <span style="font-size:13px;color:var(--muted)">Published: ${fmtDate(ctx.published_at || ctx.generated_at_ist)}</span>
    </div>

    <section>
      <h3>Summary</h3>
      <p>${esc(ctx.summary)}</p>
    </section>

    <section>
      <h3>Macro Context</h3>
      ${(ctx.macro_context || []).map(f => renderFactor(f, sourceMap)).join('')}
    </section>

    <section>
      <h3>Micro Context</h3>
      ${(ctx.micro_context || []).map(f => renderFactor(f, sourceMap)).join('')}
    </section>

    <section>
      <h3>Consensus</h3>
      <ul class="consensus-list">${(ctx.consensus || []).map(c => `<li>${esc(c)}</li>`).join('')}</ul>
    </section>

    <section>
      <h3>Conflicts</h3>
      ${(ctx.conflicts || []).map(c => `
        <div class="conflict">
          <div class="conflict-topic">${esc(c.topic)}</div>
          <div class="views">
            <div class="view-box"><div class="view-label">View A</div>${esc(c.view_a)}</div>
            <div class="view-box"><div class="view-label">View B</div>${esc(c.view_b)}</div>
          </div>
          ${renderSources(c.source_ids, sourceMap)}
        </div>`).join('')}
    </section>

    <section>
      <h3>Key Levels Context</h3>
      <p>${esc(ctx.key_levels_context)}</p>
    </section>

    ${unreferencedSources.length ? `
    <section>
      <h3>Sources</h3>
      ${unreferencedSources.map(s => `
        <a class="source-link" href="${esc(s.url)}" target="_blank" rel="noopener">
          ${esc(s.title)}<span class="source-tier">${esc(s.tier)}</span>
        </a>`).join('')}
    </section>` : ''}

    <section>
      <h3>Disclaimers</h3>
      <ul class="disclaimer-list">${(ctx.disclaimers || []).map(d => `<li>${esc(d)}</li>`).join('')}</ul>
    </section>
  </div>`;
}

async function loadContext() {
  const main = document.getElementById('main');
  document.getElementById('last-refreshed').textContent =
    'Last refreshed: ' + new Date().toLocaleTimeString('en-IN');
  try {
    const res = await fetch('/api/market-context/latest');
    if (res.status === 404) {
      main.innerHTML = '<div class="empty">No context published yet.</div>';
      return;
    }
    if (!res.ok) throw new Error('HTTP ' + res.status);
    render(await res.json());
  } catch (e) {
    main.innerHTML = `<div class="empty error">Error loading context: ${esc(e.message)}</div>`;
  }
}

loadContext();
loadHistory();
setInterval(loadContext, 60_000);
setInterval(() => {
  if (document.getElementById('version-select').value === 'latest') loadHistory();
}, 60_000);
</script>
</body>
</html>"""


@router.get("/", response_class=HTMLResponse, include_in_schema=False)
@router.get("/market-context", response_class=HTMLResponse, include_in_schema=False)
async def cockpit() -> HTMLResponse:
    return HTMLResponse(content=_HTML)
