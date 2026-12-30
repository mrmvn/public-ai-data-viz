#!/usr/bin/env python3
"""Render graph.json into a self-contained index.html (vis-network from CDN).

Bipartite layout: datasets in a lane at the top, models in a lane at the bottom, edges =
`trained on`. Labels are staggered over a few rows per lane so they never overlap. The graph is
wider than the screen: slide it with the slider, the scroll wheel or by dragging. Also:
hover-to-highlight a node's neighborhood, a stats line, and a filter toggle (with sources / GPAI notice). Orphan
datasets (no model) are dropped at render time; graph.json stays the complete data artifact.

Data is embedded inline so the HTML is a single self-contained file (works on GitHub Pages
and from file://). Re-run after build_graph.py.

Usage:
    python prep_viz.py
"""

import os
import json
import string

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = HERE

TEMPLATE = string.Template("""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AI training data — models &amp; datasets</title>
<script src="https://unpkg.com/vis-network/standalone/umd/vis-network.min.js"></script>
<style>
  html, body { margin: 0; height: 100%; font-family: system-ui, sans-serif; }
  #net { width: 100%; height: 100vh; background: #fafafa; }
  #panel {
    position: absolute; top: 12px; right: 12px; z-index: 10;
    background: #fff; border: 1px solid #ddd;
    border-radius: 8px; padding: 10px 14px; font-size: 13px; line-height: 1.6;
    box-shadow: 0 1px 4px rgba(0,0,0,.08); max-width: 250px;
  }
  #panel h1 { font-size: 14px; margin: 0 0 4px; display: flex; align-items: center; gap: 4px; }
  #panel h1 a { flex: 1; color: inherit; text-decoration: none; }
  #panel h1 a:hover { text-decoration: underline; }
  #shareBtn {
    background: none; border: none; cursor: pointer; padding: 0;
    font-size: 13px; color: #333; line-height: 1; flex-shrink: 0; opacity: 0.5;
  }
  #shareBtn:hover { opacity: 1; }
  #shareToast { font-size: 11px; color: #222; white-space: nowrap; }
  #stats { color: #444; margin: 4px 0; font-variant-numeric: tabular-nums; }
  #filter { margin: 4px 0 2px; padding: 0; border: 0; }
  #filter label { display: block; cursor: pointer; }
  #filter input { margin-right: 6px; vertical-align: middle; cursor: pointer; }
  #legend-detail {
    overflow: hidden; max-height: 0; opacity: 0;
    transition: max-height 0.25s ease, opacity 0.2s ease;
  }
  #panel:hover #legend-detail { max-height: 320px; opacity: 1; }
  #legend-hint { font-size: 11px; color: #bbb; margin-top: 2px; }
  #panel:hover #legend-hint { display: none; }
  .dot { display: inline-block; width: 10px; height: 10px; border-radius: 50%;
         margin-right: 6px; vertical-align: middle; }
  .ln  { display: inline-block; width: 18px; height: 0; border-top: 3px solid;
         margin-right: 6px; vertical-align: middle; }
  .muted { color: #888; }
  #slidebar { position: absolute; bottom: 26px; left: 12px; right: 12px; z-index: 10;
              display: flex; align-items: center; gap: 10px; }
  #slider { flex: 1; margin: 0; cursor: grab; accent-color: #3a72e8; }
  #slider:disabled { opacity: 0.3; cursor: default; }
  #overview { font: inherit; font-size: 12px; padding: 2px 10px; cursor: pointer;
              background: #fff; border: 1px solid #ccc; border-radius: 6px; }
  #license { position: absolute; bottom: 8px; right: 12px; z-index: 10; font-size: 11px; color: #888; }
  #license a { color: #888; }
</style>
</head>
<body>
<div id="panel">
  <h1>
    <a href="https://mrmvn.github.io/public-ai-data-viz/">AI models &amp; public training data</a>
    <button id="shareBtn" title="Copy link">🔗</button><span id="shareToast" style="display:none">Copied!</span>
  </h1>
  <div id="stats"></div>
  <fieldset id="filter">
    <label><input type="radio" name="filter" value="gpai" checked>with a GPAI notice</label>
    <label><input type="radio" name="filter" value="sources">with public data sources</label>
  </fieldset>
  <label style="display:block;margin-top:4px;cursor:pointer">
    <input type="checkbox" id="timeaxis" checked autocomplete="off" style="margin-right:6px;vertical-align:middle;cursor:pointer">time axis</label>
  <div id="legend-detail">
    <div style="margin-top:8px">
      <div><span class="dot" style="background:#e8923a"></span>dataset (top)</div>
      <div><span class="dot" style="background:#3a72e8"></span>model (bottom)</div>
      <div><span style="display:inline-block;width:9px;height:9px;background:#3a72e8;border:2px solid #e02424;margin-right:5px;vertical-align:middle"></span>no disclosed public data sources</div>
      <div><span class="ln" style="border-color:#4caf50"></span>pre-training</div>
      <div><span class="ln" style="border-color:#9c27b0"></span>post-training</div>
      <div><span class="ln" style="border-color:#bbbbbb"></span>stage unspecified</div>
      <div><span class="ln" style="border-color:#777; border-top-style:dashed"></span>based on (lineage)</div>
    </div>
    <div id="axislegend" style="margin-top:6px; border-top:1px solid #eee; padding-top:6px">
      <div><b>bottom axis</b>: publication date (older left &rarr; newer right)</div>
      <div><span class="ln" style="border-color:#e02424; border-top-style:dashed"></span>EU AI Act / GPAI milestone dates</div>
    </div>
    <div class="muted" style="margin-top:6px">hover to focus &middot; scroll or drag to slide &middot; Ctrl+scroll or pinch to zoom &middot; click a node to open it</div>
  </div>
  <div id="legend-hint" class="muted">ⓘ hover for legend &amp; tips</div>
</div>
<div id="net"></div>
<div id="slidebar">
  <input type="range" id="slider" min="0" max="1000" value="0" aria-label="Slide the graph left or right">
  <button id="overview" title="Switch between the readable view and the whole graph">show all</button>
</div>
<div id="license"><a href="https://github.com/mrmvn/public-ai-data-viz/tree/main/data" target="_blank">data</a> under <a href="https://creativecommons.org/publicdomain/zero/1.0/" target="_blank">CC0</a> &middot; <a href="https://github.com/mrmvn/public-ai-data-viz" target="_blank">code</a> under <a href="https://www.gnu.org/licenses/agpl-3.0.html" target="_blank">AGPL 3.0</a></div>
<script>
const GRAPH = $graph;
const MODELS_WITH_SOURCES = new Set(GRAPH.edges.map(e => e.model));   // disclosed >=1 dataset

const ROW_DS = 40, ROW_MODEL = 54;     // vertical px between the staggered rows of a lane
const DS_ROWS = 4, MAX_MODEL_ROWS = 5; // rows per lane
const LANE_GAP = 380;                  // vertical px between the dataset and model lanes
const GAP_X = 16;                      // min horizontal px between two boxes of a row
const MODEL_FONT = 22, MAX_LABEL = 34; // longer dataset names are shortened (full name in tooltip)
const COL_DATASET = "#e8923a", COL_MODEL = "#3a72e8";
const EDGE_COLOR = { "pre-training": "#4caf50", "post-training": "#9c27b0" };
const DEFAULT_EDGE = "#aaaaaa", BASED_EDGE = "#777777";
const FADE_NODE = "#e6e6e6", FADE_EDGE = "#ececec";
const AXIS_GAP = 45;                   // px from the model lane to the time axis
// EU AI Act / GPAI milestones drawn as vertical reference lines on the time axis
const GPAI_DATES = [
  { date: "2024-08-01", label: "EU AI Act enters into force" },
  { date: "2025-08-02", label: "GPAI rules apply" },
  { date: "2026-08-02", label: "GPAI enforcement starts" }
];

const nodesDS = new vis.DataSet();
const edgesDS = new vis.DataSet();
let nodeBase = {};                     // id -> base color (for un-highlighting)
let edgeBase = {};                     // edge id -> {color, width}
let neighbors = {};                    // node id -> Set of adjacent node + edge ids
let AXIS = null;                       // time-axis scale params, set per build()
let TIME_AXIS = true;                   // toggled by the checkbox; default on

let BOUNDS = null;                     // extent of the drawing, set per build()

const measureCtx = document.createElement("canvas").getContext("2d");
function boxWidth(label, size, margin) {
  measureCtx.font = size + "px arial";
  return measureCtx.measureText(label).width + 2 * margin + 4;
}
const shorten = s => s.length > MAX_LABEL ? s.slice(0, MAX_LABEL - 1).trimEnd() + "\u2026" : s;

// Fill rows left to right, always continuing the shortest one, so the order still reads left to right.
function packRows(items, nRows) {
  const right = new Array(nRows).fill(0);
  items.forEach(it => {
    const row = right.indexOf(Math.min(...right));
    it.row = row; it.x = right[row] + it.w / 2;
    right[row] += it.w + GAP_X;
  });
  return Math.max(...right);
}
// Keep each item at its exact x and give it the first row where it fits; returns the rows used.
function packAt(items) {
  const right = [];
  items.forEach(it => {
    let row = right.findIndex(r => r + GAP_X <= it.x - it.w / 2);
    if (row < 0) row = right.length;
    it.row = row; right[row] = it.x + it.w / 2;
  });
  return right.length;
}

// Boxes of one row, sorted by target: least total (squared) shift from the targets without overlap.
// Boxes that would collide are merged into a block centred on its members' average target.
function settle(row) {
  const blocks = [];
  let offset = 0;
  row.forEach((b, i) => {
    if (i) offset += (row[i - 1].w + b.w) / 2 + GAP_X;
    b.offset = offset;
    let block = { sum: b.target - offset, n: 1, items: [b] };
    while (blocks.length && blocks[blocks.length - 1].sum / blocks[blocks.length - 1].n >= block.sum / block.n) {
      const prev = blocks.pop();
      block = { sum: prev.sum + block.sum, n: prev.n + block.n, items: prev.items.concat(block.items) };
    }
    blocks.push(block);
  });
  blocks.forEach(k => k.items.forEach(b => b.x = k.sum / k.n + b.offset));
}

function build(mode) {
  const visibleModels = GRAPH.models.filter(m =>
    mode === "gpai" ? !!m.gpai : MODELS_WITH_SOURCES.has(m.id));
  const modelIds = new Set(visibleModels.map(m => m.id));

  // --- merge edition families: map every dataset to its family root (follow edition_of) ---
  const dsById = {}; GRAPH.datasets.forEach(d => dsById[d.id] = d);
  function root(id) {
    let d = dsById[id], guard = 0;
    while (d && d.edition_of && dsById[d.edition_of] && guard++ < 20) d = dsById[d.edition_of];
    return d ? d.id : id;
  }
  const members = {};                    // root id -> [member labels] (for tooltip)
  GRAPH.datasets.forEach(d => { const r = root(d.id); (members[r] = members[r] || []).push(d.label); });

  // trained-on edges: remap each dataset to its family root, dedup per model (mixed stage -> null)
  const seen = {}, edges = [];
  GRAPH.edges.filter(e => modelIds.has(e.model)).forEach(e => {
    const ds = root(e.dataset), k = e.model + "|" + ds;
    if (seen[k] === undefined) { seen[k] = edges.length; edges.push({ model: e.model, dataset: ds, stage: e.stage }); }
    else if (edges[seen[k]].stage !== e.stage) edges[seen[k]].stage = null;
  });

  const deg = {};
  edges.forEach(e => { deg[e.model] = (deg[e.model]||0)+1; deg[e.dataset] = (deg[e.dataset]||0)+1; });
  // degree drives label font size (more connections = visually heavier), capped to keep
  // box height predictable so the fixed STEP never overlaps.
  const fsize = id => Math.min(20, 13 + 2 * Math.sqrt(deg[id] || 0));

  const dsUsed = new Set(edges.map(e => e.dataset));
  const datasets = GRAPH.datasets.filter(d => dsUsed.has(d.id));   // only family roots survive
  const models = visibleModels.slice();

  const dsBox = datasets.map(d => ({ id: d.id, w: boxWidth(shorten(d.label), fsize(d.id), 8) }));
  const dsWidth = dsBox.reduce((n, b) => n + b.w + GAP_X, 0) / DS_ROWS;
  let width = dsWidth;
  const usedBy = {}, uses = {};          // dataset id -> model ids, and the reverse
  edges.forEach(e => {
    (usedBy[e.dataset] = usedBy[e.dataset] || []).push(e.model);
    (uses[e.model] = uses[e.model] || []).push(e.dataset);
  });
  const xOf = {};                        // current x of every node
  const meanX = ids => ids.reduce((n, id) => n + xOf[id], 0) / ids.length;
  // put every dataset as close as possible to the average position of its models
  const placeDatasets = () => {
    dsBox.forEach(b => b.target = meanX(usedBy[b.id]));
    dsBox.sort((a,b) => a.target - b.target || (a.id < b.id ? -1 : 1));
    for (let r = 0; r < DS_ROWS; r++) {
      const row = dsBox.filter((b, i) => i % DS_ROWS === r);
      row.forEach(b => b.row = r);
      settle(row);
    }
    dsBox.forEach(b => xOf[b.id] = b.x);
  };

  // model lane: at the publication date (time axis on) or by degree (off)
  const T = m => Date.parse(m.publication_date);
  if (TIME_AXIS) models.sort((a,b) => (T(a) || Infinity) - (T(b) || Infinity));
  else models.sort((a,b) => (deg[b.id]||0) - (deg[a.id]||0));
  const mBox = models.map(m => ({ id: m.id, t: T(m), w: boxWidth(m.label, MODEL_FONT, 10) }));
  let modelRows, minT, maxT;
  if (TIME_AXIS) {
    const times = mBox.map(b => b.t).filter(t => !isNaN(t));
    minT = Math.min(...times); maxT = Math.max(...times);
    // lengthen the axis until the busiest period fits in the available rows
    for (;; width *= 1.1) {
      let undated = width;
      mBox.forEach(b => {
        if (!isNaN(b.t)) b.x = maxT === minT ? width / 2 : (b.t - minT) / (maxT - minT) * width;
        else { undated += 150 + b.w; b.x = undated - b.w / 2; }
      });
      modelRows = packAt(mBox);
      if (modelRows <= MAX_MODEL_ROWS || width > 40000) break;
    }
  } else {
    const total = mBox.reduce((n, b) => n + b.w + GAP_X, 0);
    modelRows = Math.min(MAX_MODEL_ROWS, Math.max(1, Math.ceil(total / width)));
    const spread = () => {                 // in the current order, over the full width
      const mWidth = packRows(mBox, modelRows);
      width = Math.max(width, mWidth);
      mBox.forEach(b => xOf[b.id] = b.x *= width / mWidth);
    };
    // no dates to respect: alternately move datasets towards their models and models towards
    // their datasets, and keep the order with the shortest links
    let best = Infinity, bestOrder;
    for (let i = 0; i < 30; i++) {
      spread(); placeDatasets();
      const length = edges.reduce((n, e) => n + Math.abs(xOf[e.model] - xOf[e.dataset]), 0);
      if (length < best) { best = length; bestOrder = mBox.slice(); }
      const target = {};
      mBox.forEach(b => target[b.id] = uses[b.id] ? meanX(uses[b.id]) : Infinity);   // unlinked last
      mBox.sort((a,b) => target[a.id] === target[b.id] ? 0 : target[a.id] - target[b.id]);
    }
    mBox.splice(0, mBox.length, ...bestOrder);
    spread();
  }
  mBox.forEach(b => xOf[b.id] = b.x);
  placeDatasets();

  const modelTop = (DS_ROWS - 1) * ROW_DS + LANE_GAP;
  const axisY = modelTop + (modelRows - 1) * ROW_MODEL + AXIS_GAP;
  const pos = {};
  dsBox.forEach(b => pos[b.id] = { x: b.x, y: b.row * ROW_DS });
  mBox.forEach(b => pos[b.id] = { x: b.x, y: modelTop + b.row * ROW_MODEL });
  const all = dsBox.concat(mBox);
  BOUNDS = { x0: Math.min(...all.map(b => b.x - b.w / 2)), x1: Math.max(...all.map(b => b.x + b.w / 2)),
             y0: -25, y1: TIME_AXIS ? axisY + 60 : axisY - AXIS_GAP + 30 };
  AXIS = TIME_AXIS ? { minT, maxT, width, axisY, laneTop: modelTop - 60,
                       marks: mBox.filter(b => !isNaN(b.t)).map(b => pos[b.id]) } : null;

  const nodes = [];
  datasets.forEach(d => {
    const mem = members[d.id] || [d.label];
    nodes.push({
      id: d.id, label: shorten(d.label),
      title: d.label + "  (used by " + (deg[d.id]||0) + ")" +
             (mem.length > 1 ? " — merges " + mem.length + " editions: " + mem.join(", ") : ""),
      url: d.url, x: pos[d.id].x, y: pos[d.id].y, fixed: true,
      shape: "box", color: { background: COL_DATASET, border: "#c9742a" },
      borderWidth: 1, margin: 8,
      font: { color: "#1a1a1a", size: fsize(d.id) }
    });
  });
  models.forEach(m => {
    const noSrc = !MODELS_WITH_SOURCES.has(m.id);
    const extra = [m.gpai && "GPAI notice", m.paper && "paper"].filter(Boolean);
    nodes.push({
      id: m.id, label: m.label,
      title: m.label + "  (" + (deg[m.id]||0) + " datasets)" +
             (extra.length ? " — " + extra.join(", ") : "") +
             (noSrc ? " — no disclosed public data sources" : ""),
      url: m.url, x: pos[m.id].x, y: pos[m.id].y, fixed: true,
      shape: "box",
      color: { background: COL_MODEL, border: noSrc ? "#e02424" : (m.gpai ? "#1a3c8a" : "#2a55b0") },
      borderWidth: (noSrc || m.gpai) ? 2 : 1, borderWidthSelected: 4,
      margin: 10,
      font: { color: "#ffffff", size: MODEL_FONT }
    });
  });
  // trained-on edges (dataset family -> model)
  const visEdges = edges.map((e, i) => ({
    id: "t" + i, from: e.dataset, to: e.model,
    color: { color: EDGE_COLOR[e.stage] || DEFAULT_EDGE, opacity: 0.65 }, width: 1.5,
    smooth: { type: "cubicBezier", forceDirection: "vertical", roundness: 0.5 }
  }));

  // `based on` lineage: dashed within-lane links (datasets remapped through family root,
  // models direct). Drawn only when both endpoints are visible; self-links skipped.
  const visN = new Set(nodes.map(n => n.id));
  let lj = 0;
  const lineage = (src, dst) => {
    if (src && dst && src !== dst && visN.has(src) && visN.has(dst))
      visEdges.push({ id: "b" + (lj++), from: src, to: dst,
        color: { color: BASED_EDGE, opacity: 0.85 }, width: 1.5, dashes: true,
        smooth: { type: "curvedCW", roundness: 0.3 } });
  };
  GRAPH.datasets.forEach(d => { if (d.based_on) lineage(root(d.based_on), root(d.id)); });
  GRAPH.models.forEach(m => { if (m.based_on) lineage(m.based_on, m.id); });

  // adjacency for hover-highlight
  neighbors = {};
  nodes.forEach(n => neighbors[n.id] = new Set());
  visEdges.forEach(e => {
    neighbors[e.from].add(e.to); neighbors[e.from].add("e" + e.id);
    neighbors[e.to].add(e.from);  neighbors[e.to].add("e" + e.id);
  });
  nodeBase = {}; nodes.forEach(n => nodeBase[n.id] = n.color);
  edgeBase = {}; visEdges.forEach(e => edgeBase[e.id] = { color: e.color.color, width: e.width });

  nodesDS.clear(); nodesDS.add(nodes);
  edgesDS.clear(); edgesDS.add(visEdges);

  document.getElementById("stats").innerHTML =
    "<b style='color:" + COL_DATASET + "'>" + datasets.length + "</b> datasets &middot; " +
    "<b style='color:" + COL_MODEL + "'>" + models.length + "</b> models &middot; " +
    "<b>" + edges.length + "</b> links";
}

function highlight(id) {
  const keepN = neighbors[id],
        nUpd = nodesDS.map(n => ({ id: n.id,
          color: (n.id === id || keepN.has(n.id)) ? nodeBase[n.id] : FADE_NODE }));
  const eUpd = edgesDS.map(e => {
    const on = keepN.has("e" + e.id);
    return { id: e.id, color: { color: on ? edgeBase[e.id].color : FADE_EDGE, opacity: on ? 0.9 : 0.2 },
             width: on ? 3 : 1.5 };
  });
  nodesDS.update(nUpd); edgesDS.update(eUpd);
}

function clearHighlight() {
  nodesDS.update(nodesDS.map(n => ({ id: n.id, color: nodeBase[n.id] })));
  edgesDS.update(edgesDS.map(e => ({ id: e.id,
    color: { color: edgeBase[e.id].color, opacity: 0.65 }, width: edgeBase[e.id].width })));
}

document.getElementById("shareBtn").addEventListener("click", () => {
  navigator.clipboard.writeText(window.location.href).then(() => {
    const t = document.getElementById("shareToast");
    t.style.display = "inline";
    setTimeout(() => t.style.display = "none", 2000);
  });
});

build("gpai");

const network = new vis.Network(document.getElementById("net"),
  { nodes: nodesDS, edges: edgesDS },
  { physics: false, interaction: { hover: true, tooltipDelay: 120 } });

network.on("hoverNode", p => highlight(p.node));
network.on("blurNode", clearHighlight);
network.on("click", p => {
  if (!p.nodes.length) return;
  const n = nodesDS.get(p.nodes[0]);
  if (n && n.url) window.open(n.url, "_blank");
});

// publication-date axis + GPAI reference lines (network coordinates), drawn behind the boxes
network.on("beforeDrawing", ctx => {
  if (!AXIS) return;
  const { minT, maxT, width, axisY, laneTop, marks } = AXIS;
  const X = t => (maxT === minT) ? width / 2 : (t - minT) / (maxT - minT) * width;
  ctx.lineWidth = 1; ctx.textAlign = "left"; ctx.textBaseline = "middle";

  // axis, with a stem from each model down to its exact date
  ctx.strokeStyle = "#888"; ctx.setLineDash([]);
  ctx.beginPath(); ctx.moveTo(-30, axisY); ctx.lineTo(width + 30, axisY); ctx.stroke();
  ctx.strokeStyle = "#b9c9ee"; ctx.fillStyle = COL_MODEL;
  marks.forEach(p => {
    ctx.beginPath(); ctx.moveTo(p.x, p.y); ctx.lineTo(p.x, axisY); ctx.stroke();
    ctx.beginPath(); ctx.arc(p.x, axisY, 3.5, 0, 2 * Math.PI); ctx.fill();
  });

  // quarter ticks, years labelled
  ctx.font = "15px system-ui"; ctx.fillStyle = "#555"; ctx.strokeStyle = "#999";
  const y0 = new Date(minT).getUTCFullYear(), y1 = new Date(maxT).getUTCFullYear();
  for (let yr = y0; yr <= y1; yr++) for (let q = 0; q < 4; q++) {
    const t = Date.UTC(yr, q * 3, 1); if (t < minT || t > maxT) continue;
    const x = X(t), h = q ? 5 : 12;
    ctx.beginPath(); ctx.moveTo(x, axisY); ctx.lineTo(x, axisY + h); ctx.stroke();
    if (!q) ctx.fillText(String(yr), x + 4, axisY + 16);
  }

  // GPAI / AI Act milestone lines, labelled under the axis
  ctx.strokeStyle = "#e02424"; ctx.fillStyle = "#c81e1e"; ctx.lineWidth = 1.5;
  GPAI_DATES.forEach(g => {
    const t = Date.parse(g.date); if (t < minT || t > maxT) return;
    const x = X(t);
    ctx.setLineDash([6, 4]);
    ctx.beginPath(); ctx.moveTo(x, laneTop); ctx.lineTo(x, axisY + 46); ctx.stroke();
    ctx.setLineDash([]);
    ctx.fillText("\\u2696 " + g.label, x + 5, axisY + 40);
  });
});

// --- sliding: the graph fills the height of the window and is moved left and right ---
const net = document.getElementById("net"), slider = document.getElementById("slider"),
      overview = document.getElementById("overview");
const PAD = 24, PANEL = 290, FOOTER = 60;   // px kept free: edges, legend panel, slider + licence
let showAll = false;

// range of the view centre, in network coordinates (room is left at the end for the panel)
function slideRange() {
  const s = network.getScale(), half = net.clientWidth / 2;
  const lo = BOUNDS.x0 + (half - PAD) / s, hi = BOUNDS.x1 - (half - PANEL) / s;
  return { lo, hi: Math.max(lo, hi) };
}
function syncSlider() {
  const { lo, hi } = slideRange(), x = network.getViewPosition().x;
  slider.disabled = hi - lo < 1;
  slider.value = slider.disabled ? 0 : 1000 * Math.min(1, Math.max(0, (x - lo) / (hi - lo)));
}
function slideTo(x) {
  const { lo, hi } = slideRange();
  network.moveTo({ position: { x: Math.min(hi, Math.max(lo, x)), y: network.getViewPosition().y },
                   scale: network.getScale(), animation: false });
  syncSlider();
}
function resetView() {
  const h = BOUNDS.y1 - BOUNDS.y0, w = BOUNDS.x1 - BOUNDS.x0;
  let s = Math.min(1.2, Math.max(0.55, (net.clientHeight - FOOTER - PAD) / h));
  if (showAll) s = Math.min(s, (net.clientWidth - PAD - PANEL) / w);
  const y = (BOUNDS.y0 + BOUNDS.y1) / 2 + (FOOTER - PAD) / 2 / s;
  network.moveTo({ position: { x: BOUNDS.x0 + (net.clientWidth / 2 - PAD) / s, y }, scale: s, animation: false });
  overview.textContent = showAll ? "zoom in" : "show all";
  syncSlider();
}
slider.addEventListener("input", () => {
  const { lo, hi } = slideRange();
  slideTo(lo + (hi - lo) * slider.value / 1000);
});
overview.addEventListener("click", () => { showAll = !showAll; resetView(); });
// wheel / trackpad slides; with Ctrl (also sent by trackpad pinches) vis-network zooms as usual
net.addEventListener("wheel", e => {
  if (e.ctrlKey || e.metaKey) return;
  e.preventDefault(); e.stopPropagation();
  const d = Math.abs(e.deltaX) > Math.abs(e.deltaY) ? e.deltaX : e.deltaY;
  slideTo(network.getViewPosition().x + d * (e.deltaMode === 1 ? 30 : 1) / network.getScale());
}, { capture: true, passive: false });
network.on("dragEnd", syncSlider);
network.on("zoom", syncSlider);
window.addEventListener("resize", () => setTimeout(resetView, 100));
resetView();

const currentMode = () => document.querySelector('input[name=filter]:checked').value;

document.getElementById("filter").addEventListener("change", () => {
  build(currentMode());
  resetView();
});

document.getElementById("timeaxis").addEventListener("change", e => {
  TIME_AXIS = e.target.checked;
  document.getElementById("axislegend").style.display = TIME_AXIS ? "block" : "none";
  build(currentMode());
  resetView();
});
</script>
</body>
</html>
""")


def main():
    with open(os.path.join(SITE, "graph.json")) as f:
        graph = json.load(f)
    html = TEMPLATE.substitute(graph=json.dumps(graph, ensure_ascii=False))
    out = os.path.join(SITE, "index.html")
    with open(out, "w") as f:
        f.write(html)
    print("wrote %s  (%d models, %d datasets, %d edges)"
          % (out, len(graph["models"]), len(graph["datasets"]), len(graph["edges"])))


if __name__ == "__main__":
    main()
