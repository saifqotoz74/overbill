const view = document.getElementById('view');
const state = { status: 'all' };
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const money = n => (Number(n) < 0 ? '−' : '') + '$' + Math.abs(Number(n || 0)).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const api = async (p, o) => { const r = await fetch(p, o); if (!r.ok) throw new Error(await r.text()); return r.json(); };

async function route() {
  const h = location.hash.replace(/^#\/?/, '') || 'overview';
  const [page, id] = h.split('/');
  document.querySelectorAll('#nav a').forEach(a => a.classList.toggle('active', a.dataset.route === page));
  view.innerHTML = '<div class="loading">Loading…</div>';
  try {
    if (page === 'overview') return overview();
    if (page === 'audits') return audits();
    if (page === 'audit') return audit(id);
    if (page === 'properties') return properties();
  } catch (e) { view.innerHTML = `<div class="panel"><h3>Error</h3><p>${esc(e.message)}</p></div>`; }
}

async function overview() {
  const d = await api('/api/overview');
  const t = d.totals;
  const totalType = d.by_type.reduce((a, x) => a + x.amount, 0) || 1;
  view.innerHTML = `
    <div class="eyebrow">Lease audit desk</div>
    <h1>What the landlord billed, recomputed against the lease.</h1>
    <p class="sub">Every reconciliation statement is recomputed line by line: excluded categories, the management fee cap, the tenant's real pro-rata share, the annual cap, and whether the arithmetic matches. Each finding names the lease term it rests on and becomes the dispute letter.</p>
    <div class="kpis">
      <div class="kpi"><div class="n">${money(t.overcharge)}</div><div class="l">Overcharged, identified</div><div class="h">${t.tenants_overcharged} of ${t.audits} tenant-years</div></div>
      <div class="kpi"><div class="n">${money(t.billed)}</div><div class="l">Billed by landlords</div><div class="h">across ${t.audits} statements</div></div>
      <div class="kpi"><div class="n">${money(t.expected)}</div><div class="l">Properly chargeable</div><div class="h">after lease terms applied</div></div>
      <div class="kpi"><div class="n">${money(t.recovered)}</div><div class="l">Recovered</div><div class="h">letters marked recovered</div></div>
    </div>
    <div class="grid2">
      <div class="panel">
        <h3>Largest overcharges</h3>
        <table><thead><tr><th>Tenant</th><th>Year</th><th class="num">Billed</th><th class="num">Should be</th><th class="num">Over</th></tr></thead>
        <tbody>${d.audits.slice(0, 10).map(a => `<tr onclick="location.hash='#/audit/${a.id}'" style="cursor:pointer">
          <td><div class="t">${esc(a.tenant)}</div><div class="meta">${esc(a.property_name)}</div></td>
          <td class="mono">${a.year}</td><td class="num">${money(a.billed_amount)}</td>
          <td class="num">${money(a.expected_amount)}</td><td class="num">${money(a.overcharge)}</td></tr>`).join('')}</tbody></table>
      </div>
      <div>
        <div class="panel"><h3>Where the money is</h3>
          <div class="bar">${d.by_type.map(x => `<span style="width:${(x.amount / totalType * 100).toFixed(1)}%;background:${x.type === 'excluded_category' ? 'var(--crit)' : x.type === 'cap' ? 'var(--high)' : x.type === 'pro_rata' ? 'var(--med)' : 'var(--slate)'}"></span>`).join('')}</div>
          ${d.by_type.map(x => `<div class="row" style="justify-content:space-between;padding:6px 0;border-bottom:1px solid var(--rule)"><span><span class="tag">${esc(x.type)}</span> ${x.count}</span><span class="mono">${money(x.amount)}</span></div>`).join('')}
        </div>
        <div class="panel"><h3>Categories on the statements</h3>
          <div class="row">${Object.entries(d.categories).map(([k, v]) => `<span class="tag">${esc(v)}</span>`).join('')}</div>
        </div>
      </div>
    </div>`;
}

async function audits() {
  const d = await api(`/api/audits?status=${state.status}`);
  const statuses = ['all', 'open', 'recovered', 'rejected'];
  view.innerHTML = `
    <div class="eyebrow">Audits</div>
    <h1>Every tenant-year, recomputed</h1>
    <p class="sub">A row per tenant per statement. The findings column shows what the recomputation changed, and the amount is the difference between what was billed and what the lease allows.</p>
    <div class="chips">${statuses.map(s => `<button class="chip ${state.status === s ? 'on' : ''}" data-s="${s}">${s}</button>`).join('')}</div>
    <div class="panel" style="padding:0"><table>
      <thead><tr><th>Tenant</th><th>Property</th><th>Year</th><th class="num">SF</th><th class="num">Billed</th><th class="num">Should be</th><th class="num">Over</th><th>Findings</th><th>Status</th></tr></thead>
      <tbody>${d.audits.map(a => `<tr onclick="location.hash='#/audit/${a.id}'" style="cursor:pointer">
        <td class="t">${esc(a.tenant)}</td><td>${esc(a.property_name)}</td><td class="mono">${a.year}</td>
        <td class="num">${a.sf ? a.sf.toLocaleString() : ''}</td>
        <td class="num">${money(a.billed_amount)}</td><td class="num">${money(a.expected_amount)}</td>
        <td class="num">${money(a.overcharge)}</td>
        <td>${(a.findings || []).map(f => `<span class="tag">${esc(f.type)}</span>`).join('')}</td>
        <td><span class="st ${esc(a.status)}">${esc(a.status)}</span></td></tr>`).join('')}</tbody></table></div>`;
  document.querySelectorAll('[data-s]').forEach(b => b.onclick = () => { state.status = b.dataset.s; audits(); });
}

async function audit(id) {
  const a = await api(`/api/audits/${id}`);
  const findings = (a.findings || []).filter(f => f.amount > 0);
  view.innerHTML = `
    <div class="crumbs"><a href="#/audits">Audits</a> / ${esc(a.tenant)} ${a.year}</div>
    <div class="row" style="align-items:flex-start">
      <div style="flex:1"><h1>${esc(a.tenant)} · ${esc(a.property_name)} · ${a.year}</h1>
        <div class="row" style="margin-top:6px"><span class="tag">Suite ${esc(a.suite)}</span><span class="tag">${a.sf.toLocaleString()} SF</span>
        <span class="mono">${esc(a.lease_ref || '')}</span><span class="st ${esc(a.status)}">${esc(a.status)}</span></div></div>
      <button class="btn primary" onclick="makeLetter(${a.id})">Draft dispute letter</button>
    </div>
    <div class="kpis" style="grid-template-columns:repeat(3,1fr)">
      <div class="kpi"><div class="n">${money(a.billed_amount)}</div><div class="l">Billed</div></div>
      <div class="kpi"><div class="n">${money(a.expected_amount)}</div><div class="l">Recomputed</div><div class="h">${(a.share_billed * 100).toFixed(2)}% billed share</div></div>
      <div class="kpi"><div class="n">${money(a.overcharge)}</div><div class="l">Overcharge</div></div>
    </div>
    <div class="grid2">
      <div class="panel"><h3>Findings</h3>
        ${findings.map(f => `<div style="padding:9px 0;border-bottom:1px solid var(--rule)">
          <div class="row"><span class="tag">${esc(f.type)}</span><span class="spacer"></span><span class="mono">${money(f.amount)}</span></div>
          <div style="margin-top:5px;font-size:13.5px">${esc(f.explanation)}</div></div>`).join('') || '<div class="empty">No findings: the billing matches the lease.</div>'}
      </div>
      <div>
        <div class="panel"><h3>Lease terms applied</h3>
          <div class="meta">Cap: ${a.cap_pct ? `${a.cap_pct}% ${esc(a.cap_type.replace('_',' '))}` : 'none'}</div>
          <div class="meta">Management fee: ${a.mgmt_fee_pct ? a.mgmt_fee_pct + '% of CAM' : 'not capped'}</div>
          <div class="meta">Exclusions: ${(a.exclusions || []).map(e => `<span class="tag">${esc(e)}</span>`).join('') || 'none'}</div>
          <div class="meta">Base year: ${a.base_year || 'none'}</div>
        </div>
        <div class="panel"><h3>Statement lines</h3>
          ${a.line_items.map(i => `<div class="row" style="justify-content:space-between;padding:4px 0;border-bottom:1px solid var(--rule)"><span>${esc(i.category)}</span><span class="mono">${money(i.amount)}</span></div>`).join('')}
          <div class="row" style="justify-content:space-between;padding:8px 0"><strong>Total</strong><span class="mono">${money(a.line_items.reduce((s, i) => s + i.amount, 0))}</span></div>
        </div>
      </div>
    </div>
    ${a.letter && a.letter.id ? `<div class="panel"><h3>Letter</h3>
      <div class="row" style="margin-bottom:10px">
        <a class="btn" href="/api/letters/${a.letter.id}" target="_blank">Open letter text</a>
        <button class="btn" onclick="markLetter(${a.letter.id},'sent')">Mark sent</button>
        <button class="btn primary" onclick="markLetter(${a.letter.id},'recovered')">Mark recovered</button>
        <button class="btn" onclick="markLetter(${a.letter.id},'rejected')">Landlord rejected</button>
      </div>
      <div class="letter">${esc(a.letter_body || '')}</div></div>` : ''}`;
  if (a.letter && a.letter.id) {
    const body = await (await fetch(`/api/letters/${a.letter.id}`)).text();
    const el = view.querySelector('.letter'); if (el) el.textContent = body;
  }
}
async function makeLetter(id) { await api(`/api/audits/${id}/letter`, { method: 'POST' }); audit(id); }
async function markLetter(id, action) { await api(`/api/letters/${id}/mark`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ action }) }); location.hash = '#/audits'; }
window.makeLetter = makeLetter; window.markLetter = markLetter;

async function properties() {
  const d = await api('/api/properties');
  view.innerHTML = `
    <div class="eyebrow">Properties and leases</div>
    <h1>The terms the audit rests on</h1>
    <p class="sub">Square footage, cap, management fee cap, exclusions and the lease section each term comes from. Change a term and the recomputation changes with it.</p>
    ${d.properties.map(p => `<div class="panel">
      <div class="row"><div class="t">${esc(p.name)}</div><span class="spacer"></span><span class="mono">${p.rentable_sf.toLocaleString()} rentable SF · ${esc(p.city)}</span></div>
      <table style="margin-top:10px"><thead><tr><th>Tenant</th><th>Suite</th><th class="num">SF</th><th class="num">Share</th><th>Cap</th><th class="num">Mgmt fee</th><th>Exclusions</th><th>Lease</th></tr></thead>
      <tbody>${p.leases.map(l => `<tr><td class="t">${esc(l.tenant)}</td><td class="mono">${esc(l.suite)}</td>
        <td class="num">${l.sf.toLocaleString()}</td><td class="num">${(l.sf / p.rentable_sf * 100).toFixed(2)}%</td>
        <td>${l.cap_pct ? `${l.cap_pct}% ${esc(l.cap_type.replace('_',' '))}` : '—'}</td>
        <td class="num">${l.mgmt_fee_pct ? l.mgmt_fee_pct + '%' : '—'}</td>
        <td>${(l.exclusions || []).map(e => `<span class="tag">${esc(e)}</span>`).join('')}</td>
        <td class="mono">${esc(l.lease_ref || '')}</td></tr>`).join('')}</tbody></table>
    </div>`).join('')}`;
}

window.addEventListener('hashchange', route);
route();
