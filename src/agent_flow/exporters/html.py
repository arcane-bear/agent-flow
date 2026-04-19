"""Render a Flow (+ optional FlowRun) as a self-contained interactive HTML page.

The generated file embeds all styles, JavaScript, and data. It pulls D3 v7
from a CDN at runtime — open the file in any browser and it just works.
"""

from __future__ import annotations

import json
from typing import Optional

from agent_flow.core import Flow, FlowRun

_TEMPLATE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>__TITLE__ · agent-flow</title>
<script src="https://cdn.jsdelivr.net/npm/d3@7/dist/d3.min.js"></script>
<style>
  :root {
    --bg: #0b1020;
    --panel: #121a33;
    --panel-2: #1a2448;
    --ink: #e6ebff;
    --muted: #8a94c2;
    --accent: #7aa2ff;
    --ok: #22c55e;
    --err: #ef4444;
    --skip: #9aa4c3;
    --run: #f59e0b;
    --pend: #64748b;
    --edge: #3a4780;
    --llm: #8b5cf6;
    --transform: #14b8a6;
    --conditional: #f59e0b;
    --parallel: #ec4899;
    --function: #38bdf8;
    --step: #7aa2ff;
  }
  * { box-sizing: border-box; }
  html, body { margin: 0; padding: 0; background: var(--bg); color: var(--ink);
    font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", "Segoe UI",
                 Inter, Roboto, Helvetica, Arial, sans-serif; }
  header {
    padding: 18px 24px; background: linear-gradient(180deg, #121a33, #0b1020);
    border-bottom: 1px solid #1f2a52; display: flex; align-items: center; gap: 24px;
  }
  header h1 { margin: 0; font-size: 18px; font-weight: 600; letter-spacing: .2px; }
  header .sub { color: var(--muted); font-size: 13px; }
  header .stats { margin-left: auto; display: flex; gap: 18px; }
  header .stat { text-align: right; }
  header .stat .k { color: var(--muted); font-size: 11px; text-transform: uppercase;
    letter-spacing: .08em; }
  header .stat .v { font-size: 15px; font-weight: 600; }
  header .badge { display: inline-block; padding: 2px 8px; border-radius: 999px;
    font-size: 11px; font-weight: 600; text-transform: uppercase; letter-spacing: .06em; }
  .badge.ok  { background: rgba(34,197,94,.15); color: var(--ok); }
  .badge.err { background: rgba(239,68,68,.15); color: var(--err); }
  .badge.run { background: rgba(245,158,11,.15); color: var(--run); }
  .badge.pend{ background: rgba(100,116,139,.2); color: var(--pend); }

  main { display: grid; grid-template-columns: 1fr 420px; height: calc(100vh - 68px); }
  .viz { position: relative; overflow: hidden; display: flex; flex-direction: column; }
  #dag { flex: 1 1 auto; min-height: 0; }
  .viz .legend {
    position: absolute; top: 12px; left: 12px; background: rgba(18,26,51,.8);
    border: 1px solid #23306a; border-radius: 10px; padding: 10px 12px; font-size: 12px;
    backdrop-filter: blur(6px);
  }
  .legend .row { display: flex; align-items: center; gap: 8px; margin: 3px 0; }
  .legend .dot { width: 10px; height: 10px; border-radius: 3px; }
  svg { width: 100%; height: 100%; display: block; }
  .node rect { stroke-width: 2px; cursor: pointer; transition: filter .15s; }
  .node:hover rect { filter: brightness(1.15); }
  .node.selected rect { stroke: #fff; stroke-width: 3px; }
  .node text { fill: var(--ink); font-size: 12px; pointer-events: none;
    font-family: -apple-system, BlinkMacSystemFont, Inter, sans-serif; }
  .node .title { font-weight: 600; }
  .node .meta { fill: var(--muted); font-size: 10.5px; }
  .node .bar-bg { fill: rgba(255,255,255,.08); }
  .node .bar-fg { fill: rgba(255,255,255,.55); }
  .edge { fill: none; stroke: var(--edge); stroke-width: 1.5px; opacity: .65; }
  .edge.hl { stroke: #fff; opacity: 1; stroke-width: 2px; }

  .timeline { flex: 0 0 auto; padding: 16px 20px; border-top: 1px solid #1f2a52;
    background: rgba(18,26,51,.6); }
  .timeline h3 { margin: 0 0 10px; font-size: 12px; color: var(--muted);
    text-transform: uppercase; letter-spacing: .08em; }
  .timeline svg { height: 120px; }
  .tl .bar { rx: 3; }
  .tl .label { fill: var(--ink); font-size: 11px; }
  .tl .axis { stroke: #23306a; }

  aside {
    border-left: 1px solid #1f2a52; background: var(--panel); overflow-y: auto;
    padding: 18px 20px;
  }
  aside h2 { margin: 0 0 4px; font-size: 16px; }
  aside .muted { color: var(--muted); font-size: 12px; margin-bottom: 12px; }
  aside .kv { display: grid; grid-template-columns: 110px 1fr; gap: 6px 10px;
    font-size: 13px; margin-bottom: 16px; }
  aside .kv .k { color: var(--muted); }
  aside details {
    background: var(--panel-2); border: 1px solid #23306a; border-radius: 10px;
    padding: 10px 12px; margin-bottom: 10px;
  }
  aside details[open] { box-shadow: 0 2px 12px rgba(0,0,0,.2); }
  aside summary { cursor: pointer; font-weight: 600; font-size: 13px; }
  aside pre {
    margin: 10px 0 0; background: #0b1330; border: 1px solid #1a2448; border-radius: 8px;
    padding: 10px 12px; font-size: 12px; line-height: 1.45; overflow: auto;
    max-height: 320px; color: #cdd6ff;
  }
  .empty { color: var(--muted); font-size: 13px; padding: 40px 0; text-align: center; }
  .hint { color: var(--muted); font-size: 12px; margin-top: 10px; }
</style>
</head>
<body>
<header>
  <div>
    <h1>__TITLE__</h1>
    <div class="sub" id="flow-sub">agent-flow workflow</div>
  </div>
  <div class="stats">
    <div class="stat"><div class="k">Status</div><div class="v" id="stat-status">—</div></div>
    <div class="stat"><div class="k">Steps</div><div class="v" id="stat-steps">—</div></div>
    <div class="stat"><div class="k">Duration</div><div class="v" id="stat-duration">—</div></div>
    <div class="stat"><div class="k">Tokens</div><div class="v" id="stat-tokens">—</div></div>
  </div>
</header>
<main>
  <section class="viz">
    <div class="legend" id="legend"></div>
    <svg id="dag"></svg>
    <div class="timeline">
      <h3>Timing</h3>
      <svg id="tl"></svg>
    </div>
  </section>
  <aside id="detail">
    <div class="empty">Click a step to inspect its input, output, and metadata.</div>
  </aside>
</main>
<script id="flow-data" type="application/json">__DATA__</script>
<script>
(function () {
  const data = JSON.parse(document.getElementById('flow-data').textContent);
  const steps = data.steps || [];
  const run = data.run || null;
  const results = run ? run.results : [];
  const resultsByName = Object.fromEntries(results.map(r => [r.step_name, r]));

  const TYPE_COLORS = {
    llm: "#8b5cf6", transform: "#14b8a6", conditional: "#f59e0b",
    parallel: "#ec4899", function: "#38bdf8", step: "#7aa2ff"
  };
  const STATUS_STROKE = {
    completed: "#22c55e", failed: "#ef4444", skipped: "#9aa4c3",
    running: "#f59e0b", pending: "#64748b"
  };

  // --- Header stats ---
  document.getElementById('flow-sub').textContent =
    (run ? `run ${run.run_id} · ` : '') + `${steps.length} step${steps.length === 1 ? '' : 's'}`;
  const statusEl = document.getElementById('stat-status');
  if (run) {
    const cls = run.status === 'completed' ? 'ok'
              : run.status === 'failed' ? 'err'
              : run.status === 'running' ? 'run' : 'pend';
    statusEl.innerHTML = `<span class="badge ${cls}">${run.status}</span>`;
  } else {
    statusEl.innerHTML = `<span class="badge pend">definition</span>`;
  }
  document.getElementById('stat-steps').textContent = steps.length;
  document.getElementById('stat-duration').textContent =
    run ? formatDuration(run.duration_ms) : '—';
  document.getElementById('stat-tokens').textContent =
    run ? (run.total_tokens || 0).toLocaleString() : '—';

  // --- Legend ---
  const legend = document.getElementById('legend');
  Object.entries(TYPE_COLORS).forEach(([k, v]) => {
    const row = document.createElement('div');
    row.className = 'row';
    row.innerHTML = `<span class="dot" style="background:${v}"></span>${k}`;
    legend.appendChild(row);
  });

  // --- DAG layout: topological layers (columns), step names as nodes ---
  const stepByName = Object.fromEntries(steps.map(s => [s.name, s]));
  const depthOf = {};
  function getDepth(name, seen) {
    if (depthOf[name] !== undefined) return depthOf[name];
    if (seen.has(name)) return 0;
    seen.add(name);
    const s = stepByName[name];
    const deps = (s && s.depends_on) || [];
    const d = deps.length ? 1 + Math.max(...deps.map(d => getDepth(d, seen))) : 0;
    depthOf[name] = d;
    return d;
  }
  steps.forEach(s => getDepth(s.name, new Set()));

  const layers = {};
  steps.forEach(s => {
    const d = depthOf[s.name];
    (layers[d] = layers[d] || []).push(s);
  });
  const numLayers = Math.max(...Object.keys(layers).map(Number)) + 1;

  const svg = d3.select('#dag');
  const resize = () => {
    const parent = svg.node().parentElement;
    // Use the SVG's own flex-sized box, not the whole viz panel.
    const w = svg.node().clientWidth || parent.clientWidth;
    const h = svg.node().clientHeight || (parent.clientHeight - 160);
    svg.attr('viewBox', null);
    svg.attr('width', w).attr('height', Math.max(h, 260));
    render();
  };

  const NODE_W = 190, NODE_H = 72, H_GAP = 70, V_GAP = 28;

  function layout() {
    const positions = {};
    const width = svg.node().clientWidth || 900;
    const totalW = numLayers * NODE_W + (numLayers - 1) * H_GAP;
    const x0 = Math.max(40, (width - totalW) / 2);
    const heights = {};
    for (let d = 0; d < numLayers; d++) {
      const col = layers[d] || [];
      heights[d] = col.length * NODE_H + (col.length - 1) * V_GAP;
    }
    const maxH = Math.max(...Object.values(heights), NODE_H);
    for (let d = 0; d < numLayers; d++) {
      const col = layers[d] || [];
      const y0 = (maxH - heights[d]) / 2 + 30;
      col.forEach((s, i) => {
        positions[s.name] = {
          x: x0 + d * (NODE_W + H_GAP),
          y: y0 + i * (NODE_H + V_GAP),
        };
      });
    }
    return { positions, totalHeight: maxH + 60 };
  }

  function render() {
    svg.selectAll('*').remove();
    const { positions, totalHeight } = layout();

    const defs = svg.append('defs');
    defs.append('marker')
      .attr('id', 'arrow').attr('viewBox', '0 -5 10 10').attr('refX', 10).attr('refY', 0)
      .attr('markerWidth', 7).attr('markerHeight', 7).attr('orient', 'auto')
      .append('path').attr('d', 'M0,-5L10,0L0,5').attr('fill', 'var(--edge)');

    const g = svg.append('g');
    const edgeG = g.append('g').attr('class', 'edges');
    const nodeG = g.append('g').attr('class', 'nodes');

    // Edges
    steps.forEach(s => {
      (s.depends_on || []).forEach(dep => {
        const from = positions[dep], to = positions[s.name];
        if (!from || !to) return;
        const x1 = from.x + NODE_W, y1 = from.y + NODE_H / 2;
        const x2 = to.x, y2 = to.y + NODE_H / 2;
        const mx = (x1 + x2) / 2;
        edgeG.append('path')
          .attr('class', 'edge')
          .attr('data-from', dep).attr('data-to', s.name)
          .attr('marker-end', 'url(#arrow)')
          .attr('d', `M${x1},${y1} C${mx},${y1} ${mx},${y2} ${x2},${y2}`);
      });
    });

    // Nodes
    const nodes = nodeG.selectAll('g.node')
      .data(steps, d => d.name)
      .join('g')
      .attr('class', 'node')
      .attr('transform', d => `translate(${positions[d.name].x},${positions[d.name].y})`)
      .on('click', (e, d) => selectNode(d.name));

    nodes.append('rect')
      .attr('width', NODE_W).attr('height', NODE_H).attr('rx', 12)
      .attr('fill', d => shade(TYPE_COLORS[d.type] || TYPE_COLORS.step, -18))
      .attr('stroke', d => {
        const r = resultsByName[d.name];
        return r ? STATUS_STROKE[r.status] || TYPE_COLORS[d.type] : TYPE_COLORS[d.type];
      });

    // Type pill
    nodes.append('rect')
      .attr('x', 10).attr('y', 8).attr('width', 56).attr('height', 18).attr('rx', 9)
      .attr('fill', d => TYPE_COLORS[d.type] || TYPE_COLORS.step)
      .attr('opacity', .85);
    nodes.append('text').attr('x', 38).attr('y', 21)
      .attr('text-anchor', 'middle').attr('font-size', 10.5)
      .attr('font-weight', 700).attr('fill', '#0b1020')
      .text(d => d.type.toUpperCase());

    nodes.append('text').attr('class', 'title').attr('x', 12).attr('y', 44)
      .text(d => trunc(d.name, 22));

    nodes.append('text').attr('class', 'meta').attr('x', 12).attr('y', 60)
      .text(d => {
        const r = resultsByName[d.name];
        if (r) return `${formatDuration(r.duration_ms)} · ${r.tokens || 0} tok` +
                     (r.model ? ` · ${trunc(r.model, 12)}` : '');
        return d.model ? `model: ${trunc(d.model, 18)}` : 'not run';
      });

    // Duration bar (normalized to longest step)
    if (run) {
      const maxDur = Math.max(1, ...results.map(r => r.duration_ms));
      nodes.append('rect').attr('class', 'bar-bg')
        .attr('x', 12).attr('y', NODE_H - 8).attr('width', NODE_W - 24).attr('height', 4).attr('rx', 2);
      nodes.append('rect').attr('class', 'bar-fg')
        .attr('x', 12).attr('y', NODE_H - 8)
        .attr('width', d => {
          const r = resultsByName[d.name];
          return r ? Math.max(2, (r.duration_ms / maxDur) * (NODE_W - 24)) : 0;
        })
        .attr('height', 4).attr('rx', 2);
    }

    // Status dot in top-right
    nodes.append('circle').attr('cx', NODE_W - 14).attr('cy', 17).attr('r', 5)
      .attr('fill', d => {
        const r = resultsByName[d.name];
        return r ? STATUS_STROKE[r.status] : '#64748b';
      });

    // Center viewport on the full graph
    const bbox = g.node().getBBox();
    const parent = svg.node();
    const W = parent.clientWidth, H = parent.clientHeight || 500;
    const scale = Math.min(1, Math.min(W / (bbox.width + 80), H / (bbox.height + 80)));
    const tx = (W - bbox.width * scale) / 2 - bbox.x * scale;
    const ty = (H - bbox.height * scale) / 2 - bbox.y * scale;
    g.attr('transform', `translate(${tx},${ty}) scale(${scale})`);

    const zoom = d3.zoom().scaleExtent([0.3, 2.5]).on('zoom', ev => {
      g.attr('transform', ev.transform);
    });
    svg.call(zoom.transform, d3.zoomIdentity.translate(tx, ty).scale(scale));
    svg.call(zoom);

    renderTimeline();
  }

  function renderTimeline() {
    const tl = d3.select('#tl');
    tl.selectAll('*').remove();
    if (!run || !results.length) {
      tl.append('text').attr('x', 10).attr('y', 20).attr('fill', 'var(--muted)')
        .attr('font-size', 12).text('No run data. Execute the flow to see timing.');
      tl.attr('height', 40);
      return;
    }
    const parent = tl.node().parentElement;
    const W = parent.clientWidth - 40;
    const rowH = 22, pad = 14;
    tl.attr('width', W).attr('height', results.length * rowH + pad * 2);

    const t0 = run.started_at;
    const tTot = Math.max(1, run.duration_ms) / 1000;
    const labelW = 120;
    const barArea = W - labelW - 24;

    // Axis ticks
    const ticks = 5;
    for (let i = 0; i <= ticks; i++) {
      const x = labelW + (i / ticks) * barArea;
      tl.append('line').attr('class', 'axis').attr('x1', x).attr('x2', x)
        .attr('y1', pad - 4).attr('y2', results.length * rowH + pad);
      tl.append('text').attr('x', x).attr('y', pad - 6).attr('fill', 'var(--muted)')
        .attr('font-size', 10).attr('text-anchor', 'middle')
        .text(formatDuration((i / ticks) * run.duration_ms));
    }

    results.forEach((r, i) => {
      const y = pad + i * rowH;
      const start = (r.started_at || t0) - t0;
      const dur = (r.duration_ms || 0) / 1000;
      const x = labelW + (start / tTot) * barArea;
      const w = Math.max(2, (dur / tTot) * barArea);
      const stepDef = stepByName[r.step_name] || {};
      tl.append('text').attr('x', 0).attr('y', y + 14).attr('class', 'label')
        .text(trunc(r.step_name, 16));
      tl.append('rect').attr('class', 'bar')
        .attr('x', x).attr('y', y + 4).attr('width', w).attr('height', 14)
        .attr('rx', 3).attr('ry', 3)
        .attr('fill', TYPE_COLORS[stepDef.type] || TYPE_COLORS.step)
        .attr('stroke', STATUS_STROKE[r.status]).attr('stroke-width', 1.5)
        .style('cursor', 'pointer')
        .on('click', () => selectNode(r.step_name));
      tl.append('text')
        .attr('x', x + w + 6).attr('y', y + 15).attr('fill', 'var(--muted)')
        .attr('font-size', 10).text(formatDuration(r.duration_ms));
    });
  }

  function selectNode(name) {
    d3.selectAll('g.node').classed('selected', d => d.name === name);
    d3.selectAll('.edge').classed('hl', function () {
      const el = d3.select(this);
      return el.attr('data-from') === name || el.attr('data-to') === name;
    });
    renderDetail(name);
  }

  function renderDetail(name) {
    const s = stepByName[name];
    const r = resultsByName[name];
    const el = document.getElementById('detail');
    if (!s) { el.innerHTML = '<div class="empty">Step not found.</div>'; return; }
    const badge = r
      ? `<span class="badge ${r.status === 'completed' ? 'ok' : r.status === 'failed' ? 'err' : r.status === 'running' ? 'run' : 'pend'}">${r.status}</span>`
      : '<span class="badge pend">not run</span>';
    const kv = `
      <div class="kv">
        <div class="k">Type</div><div>${s.type}</div>
        <div class="k">Status</div><div>${badge}</div>
        <div class="k">Duration</div><div>${r ? formatDuration(r.duration_ms) : '—'}</div>
        <div class="k">Tokens</div><div>${r ? (r.tokens || 0) : '—'}</div>
        <div class="k">Model</div><div>${(r && r.model) || s.model || '—'}</div>
        <div class="k">Depends on</div><div>${(s.depends_on || []).join(', ') || '—'}</div>
      </div>`;
    const input = r ? `<details open><summary>Input</summary><pre>${escapeHTML(pretty(r.input))}</pre></details>` : '';
    const output = r ? `<details open><summary>Output</summary><pre>${escapeHTML(pretty(r.output))}</pre></details>` : '';
    const meta = r && Object.keys(r.metadata || {}).length
      ? `<details><summary>Metadata</summary><pre>${escapeHTML(pretty(r.metadata))}</pre></details>` : '';
    const err = r && r.error ? `<details open><summary>Error</summary><pre>${escapeHTML(r.error)}</pre></details>` : '';
    el.innerHTML = `<h2>${escapeHTML(s.name)}</h2><div class="muted">${s.type} step</div>` +
      kv + input + output + meta + err +
      `<div class="hint">Tip: scroll/drag to pan · pinch/wheel to zoom the DAG.</div>`;
  }

  // --- Helpers ---
  function pretty(v) {
    if (v === null || v === undefined) return '';
    if (typeof v === 'string') return v;
    try { return JSON.stringify(v, null, 2); } catch { return String(v); }
  }
  function escapeHTML(s) {
    return String(s).replace(/[&<>"']/g, c => (
      { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]
    ));
  }
  function trunc(s, n) { return (s || '').length > n ? s.slice(0, n - 1) + '…' : s; }
  function formatDuration(ms) {
    if (ms === null || ms === undefined) return '—';
    if (ms < 1) return ms.toFixed(2) + 'ms';
    if (ms < 1000) return ms.toFixed(0) + 'ms';
    if (ms < 60000) return (ms / 1000).toFixed(2) + 's';
    return (ms / 60000).toFixed(2) + 'm';
  }
  function shade(hex, pct) {
    const c = hex.replace('#', '');
    const n = parseInt(c, 16);
    const r = Math.max(0, Math.min(255, (n >> 16) + pct));
    const g = Math.max(0, Math.min(255, ((n >> 8) & 0xff) + pct));
    const b = Math.max(0, Math.min(255, (n & 0xff) + pct));
    return '#' + ((r << 16) | (g << 8) | b).toString(16).padStart(6, '0');
  }

  window.addEventListener('resize', resize);
  resize();
  if (steps.length) selectNode(steps[0].name);
})();
</script>
</body>
</html>
"""


def to_html(flow: Flow, run: Optional[FlowRun] = None, title: Optional[str] = None) -> str:
    """Return a complete, self-contained HTML string. Open it in any browser."""
    data = {
        "flow_name": flow.name,
        "steps": flow.describe(),
        "run": run.to_dict(steps_definition=flow.describe()) if run else None,
    }
    json_blob = json.dumps(data, default=str)
    # Guard against </script> appearing in embedded strings.
    json_blob = json_blob.replace("</", "<\\/")
    html = _TEMPLATE.replace("__TITLE__", _escape(title or flow.name))
    html = html.replace("__DATA__", json_blob)
    return html


def _escape(s: str) -> str:
    return (
        s.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )
