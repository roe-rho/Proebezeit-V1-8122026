// Live analytics below the board. Every metric value comes from the engine (frame metrics, the
// regular-grid series, card records); the browser selects what has happened by "now", bins it for
// display and draws it.
import { s, h, $ } from "./dom.js";
import { C, Plot, path, column, legend, showTip, hideTip, heatColor, nice } from "./charts.js";
import { fmt1, fmt2, pct, int } from "./format.js";

const STATE_LABEL = { queue: "Waiting", active: "Working", freeze: "Frozen", blocked: "Blocked" };
const WORKER_STATES = [["busy", "Busy"], ["swarming", "Swarming"], ["held", "Held"],
  ["wip_capped", "WIP cap"], ["starved", "Starved"], ["no_work_left", "No work"]];

// series points up to time `now`, closed with the live frame value at `now`
function upto(run, now, pick, live) {
  const S = run.series, out = [];
  for (let k = 0; k < S.t.length && S.t[k] <= now; k++) out.push([S.t[k], pick(S, k)]);
  out.push([now, live]);
  return out;
}

function seriesIndex(run, tx) {
  const S = run.series;
  let k = 0;
  while (k + 1 < S.t.length && S.t[k + 1] <= tx) k++;
  return k;
}

export class Dashboard {
  constructor() {
    this.run = null;
  }

  mount(run) {
    this.run = run;
    const T = run.frames[run.frames.length - 1].t;
    this.T = Math.max(T, 1);
    const done = run.card_records.filter((c) => c.done_t !== null);
    this.maxCycle = Math.max(1, ...done.map((c) => c.cycle));
    this.maxLead = Math.max(1, ...done.map((c) => c.lead));
    const last = run.frames[run.frames.length - 1].metrics;
    this.maxWip = Math.max(1, ...run.series.wip);
    this.maxSup = Math.max(0.05, ...run.series.s_up);
    this.maxDcfd = Math.max(1, last.d_cfd);
    this.maxFreezeStage = Math.max(1, ...Object.values(last.stage_state_h).map((x) => x.freeze));
    // throughput bucket: a clean number of hours giving <= 24 buckets
    this.bucket = [2, 4, 8, 12, 24, 48].find((b) => this.T / b <= 24) || 48;
    this.nBuckets = Math.max(1, Math.ceil(this.T / this.bucket));
    const counts = new Array(this.nBuckets).fill(0);
    for (const c of done) counts[Math.min(this.nBuckets - 1, Math.floor(c.done_t / this.bucket))]++;
    this.maxBucket = Math.max(1, ...counts);
    this.leadBin = nice(this.maxLead, 12).step;
    const lc = {};
    for (const c of done) { const b = Math.floor(c.lead / this.leadBin); lc[b] = (lc[b] || 0) + 1; }
    this.maxLeadCount = Math.max(1, ...Object.values(lc));
    let maxAge = 1;
    for (const f of run.frames) for (const list of Object.values(f.cols)) for (const c of list) maxAge = Math.max(maxAge, c.age || 0);
    this.maxAge = Math.max(maxAge, this.maxCycle);
  }

  render(i) {
    const run = this.run;
    if (!run) return;
    const f = run.frames[i];
    this.f = f;
    this.now = f.t;
    this.figures(f);
    this.cfd();
    this.scatter();
    this.aging();
    this.throughput();
    this.leadHist();
    this.wipLine();
    this.stageHeat();
    this.workerHeat();
    this.supLine();
    this.freezeBars();
    this.dcfdLine();
  }

  // ---------------------------------------------------------------- figures
  figures(f) {
    const m = f.metrics;
    const fig = (label, value, unit, note) => h("div", {}, h("dt", { text: label, title: note || null }),
      h("dd", { class: "num" }, value, unit ? h("small", { text: unit }) : null));
    $("figs").replaceChildren(
      fig("Throughput", fmt2(m.throughput_per_h), "cards / h"),
      fig("WIP now", `${m.wip}`, `avg ${fmt1(m.avg_wip)}`),
      fig("Lead time p85", fmt1(m.lead_p85), "h", "85 % of finished cards took this long or less"),
      fig("Cycle time p85", fmt1(m.cycle_p85), "h"),
      fig("Flow efficiency", pct(m.flow_eff), "%", "working time / lead time of finished cards"),
      fig("Done", `${m.done}`, `of ${this.run.cards} · rework ${m.rework}`),
    );
    $("figs-study").replaceChildren(
      fig("S_up · starved", pct(m.s_up), "%", "share of staffed time workers had nothing to pull"),
      fig("Handoff freeze", fmt1(m.freeze_h), "card-h", "finished cards waiting for a downstream slot"),
      fig("D_CFD", int(m.d_cfd), "item-h", "area between arrivals and Done since t = 0"),
    );
  }

  // ---------------------------------------------------------------- CFD (stacked, smooth)
  cfd() {
    const run = this.run, f = this.f, now = this.now;
    const p = new Plot($("cfd"), { height: 240, right: 96 });
    const N = p.yAxis(run.cards);
    const X = p.xAxisTime(this.T);
    const sx = p.sx(X), sy = p.sy(N);
    const S = run.series;
    // display decimation: ~36 samples across the run so the bands read as smooth flow
    const every = Math.max(1, Math.ceil((S.t.length - 1) / 36));
    const idx = [];
    for (let k = 0; k < S.t.length && S.t[k] <= now; k += every) idx.push(k);
    const n = run.columns.length;
    // boundaries top->bottom: arrived, reached[0..n-1], done
    const bound = (k, b) => (b === 0 ? S.arrived[k] : b <= n ? S.reached[k][b - 1] : S.done[k]);
    const liveBound = (b) => (b === 0 ? f.cfd.arrived : b <= n ? f.cfd.reached[b - 1] : f.cfd.done);
    const pts = (b) => [...idx.map((k) => [sx(S.t[k]), sy(bound(k, b))]), [sx(now), sy(liveBound(b))]];
    const ramp = C.ramps[n] || C.ramps[6];
    const bands = [["Backlog", C.backlog], ...run.columns.map((c, j) => [c.label, ramp[j]]), ["Done", C.done]];
    const base = [[sx(0), sy(0)], [sx(now), sy(0)]];
    for (let b = 0; b <= n + 1; b++) {
      const top = pts(b);
      const bottom = b <= n ? pts(b + 1) : base;
      p.add(s("path", { d: `${path(top)}${path(bottom.slice().reverse()).replace("M", "L")}Z`, fill: bands[b][1], stroke: C.surface, "stroke-width": 2, "stroke-linejoin": "round" }));
    }
    p.add(s("path", { d: path(pts(n + 1)), fill: "none", stroke: C.doneLine, "stroke-width": 2, "stroke-linejoin": "round" }));
    // D_CFD: hatched area between arrivals and Done
    p.add(s("defs", {}, s("pattern", { id: "hatch", width: 6, height: 6, patternUnits: "userSpaceOnUse", patternTransform: "rotate(45)" },
      s("line", { x1: 0, y1: 0, x2: 0, y2: 6, stroke: C.cv, "stroke-opacity": ".35", "stroke-width": 1.5 }))));
    if ($("cfd-dcfd").checked) p.add(s("path", { d: `${path(pts(0))}${path(pts(n + 1).reverse()).replace("M", "L")}Z`, fill: "url(#hatch)" }));
    // direct labels at the right edge, in text ink, only where the band is tall enough
    let lastY = -99;
    for (let b = n + 1; b >= 0; b--) {
      const yTop = sy(liveBound(b)), yBot = b <= n ? sy(liveBound(b + 1)) : sy(0);
      const mid = (yTop + yBot) / 2;
      if (yBot - yTop >= 11 && Math.abs(mid - lastY) >= 12) {
        p.add(s("text", { x: sx(now) + 6, y: mid + 3.5, class: "label", text: `${bands[b][0]} ${b <= n ? liveBound(b) - liveBound(b + 1) : f.cfd.done}` }));
        lastY = mid;
      }
    }
    legend($("cfd-legend"), bands.map(([l, c]) => [l, c, "box"]));
    p.hover((x, ev) => {
      if (x > sx(now) || x < p.x0) { hideTip(); return null; }
      const k = seriesIndex(run, ((x - p.x0) / (p.x1 - p.x0)) * X);
      const rows = [];
      for (let b = 0; b <= n + 1; b++) {
        const v = b <= n ? bound(k, b) - bound(k, b + 1) : S.done[k];
        rows.push([String(v), bands[b][0], bands[b][1], "box"]);
      }
      showTip(ev, rows, `hour ${fmt1(S.t[k])} · ${S.arrived[k]} arrived`);
      return sx(S.t[k]);
    });
    $("cfd").setAttribute("aria-label", `Cumulative flow at hour ${fmt1(now)}: ${f.cfd.done} of ${run.cards} done`);
  }

  // ---------------------------------------------------------------- cycle time scatterplot
  scatter() {
    const run = this.run, m = this.f.metrics, now = this.now;
    const p = new Plot($("scatter"), { height: 220, right: 56 });
    const Y = p.yAxis(this.maxCycle);
    const X = p.xAxisTime(this.T);
    const sx = p.sx(X), sy = p.sy(Y);
    for (const [k, label] of [["cycle_p50", "50%"], ["cycle_p85", "85%"], ["cycle_p95", "95%"]]) {
      if (m[k] === null) continue;
      p.add(s("line", { x1: p.x0, x2: p.x1, y1: sy(m[k]), y2: sy(m[k]), stroke: C.muted, "stroke-width": 1, "stroke-opacity": ".55" }));
      p.add(s("text", { x: p.x1 + 4, y: sy(m[k]) + 3.5, class: "label", text: `${label} ${fmt1(m[k])}` }));
    }
    const done = run.card_records.filter((c) => c.done_t !== null && c.done_t <= now + 1e-9);
    const hasCv = run.card_records.some((c) => c.cv);
    for (const c of done) {
      const g = s("g", { class: "mark", tabindex: "-1" });
      g.append(s("circle", { cx: sx(c.done_t), cy: sy(c.cycle), r: 12, fill: "transparent" }),
        s("circle", { cx: sx(c.done_t), cy: sy(c.cycle), r: 4.5, fill: c.cv ? C.cv : C.series, stroke: C.surface, "stroke-width": 2 }));
      g.addEventListener("pointermove", (ev) => showTip(ev, [[`${fmt1(c.cycle)} h`, "cycle time"], [`${fmt1(c.lead)} h`, "lead time"],
        [`hour ${fmt1(c.done_t)}`, "finished"], [c.size, "size"]], `#${c.id}${c.cv ? " · CV worker touched" : ""}`));
      g.addEventListener("pointerleave", hideTip);
      p.add(g);
    }
    legend($("scatter-legend"), hasCv ? [["Synthetic seats only", C.series, "dot"], ["Touched by the CV worker", C.cv, "dot"]] : []);
  }

  // ---------------------------------------------------------------- WIP aging
  aging() {
    const run = this.run, f = this.f, m = f.metrics;
    const p = new Plot($("aging"), { height: 220, right: 56 });
    const Y = p.yAxis(this.maxAge);
    const sy = p.sy(Y);
    const n = run.columns.length, bw = (p.x1 - p.x0) / n;
    for (const [k, label] of [["cycle_p50", "50%"], ["cycle_p85", "85%"]]) {
      if (m[k] === null) continue;
      p.add(s("line", { x1: p.x0, x2: p.x1, y1: sy(m[k]), y2: sy(m[k]), stroke: C.muted, "stroke-width": 1, "stroke-opacity": ".55" }));
      p.add(s("text", { x: p.x1 + 4, y: sy(m[k]) + 3.5, class: "label", text: `${label} ${fmt1(m[k])}` }));
    }
    run.columns.forEach((col, j) => {
      const cx = p.x0 + bw * (j + 0.5);
      if (j > 0) p.add(s("line", { x1: p.x0 + bw * j, x2: p.x0 + bw * j, y1: p.y1, y2: p.y0, stroke: C.grid }));
      p.add(s("text", { x: cx, y: p.y0 + 16, "text-anchor": "middle", class: "tick", text: col.label }));
      const cards = f.cols[col.id];
      cards.forEach((c, q) => {
        const off = ((q % 7) - 3) * Math.min(10, bw / 9);
        const state = c.state === "done_wait" ? "freeze" : c.state === "queued" ? "queue" : c.state;
        const g = s("g", { class: "mark" });
        g.append(s("circle", { cx: cx + off, cy: sy(c.age || 0), r: 12, fill: "transparent" }),
          s("circle", { cx: cx + off, cy: sy(c.age || 0), r: 4.5, fill: C.state[state] || C.series, stroke: C.surface, "stroke-width": 2 }));
        g.addEventListener("pointermove", (ev) => showTip(ev, [[`${fmt1(c.age)} h`, "age in progress"], [STATE_LABEL[state] || state, "state"],
          [c.worker || "–", "worker"]], `#${c.id} · ${col.label}`));
        g.addEventListener("pointerleave", hideTip);
        p.add(g);
      });
    });
    legend($("aging-legend"), Object.entries(STATE_LABEL).map(([k, l]) => [l, C.state[k], "dot"]));
  }

  // ---------------------------------------------------------------- throughput run chart
  throughput() {
    const run = this.run, now = this.now, B = this.bucket;
    const counts = new Array(this.nBuckets).fill(0);
    for (const c of run.card_records) if (c.done_t !== null && c.done_t <= now + 1e-9) counts[Math.min(this.nBuckets - 1, Math.floor(c.done_t / B))]++;
    const p = new Plot($("throughput"), { height: 180 });
    const Y = p.yAxis(this.maxBucket, undefined, 3);
    const sy = p.sy(Y);
    const slot = (p.x1 - p.x0) / this.nBuckets, w = Math.min(24, slot - 2);
    counts.forEach((v, k) => {
      if (k * B > now) return;
      const x = p.x0 + slot * k + (slot - w) / 2;
      const g = s("g", { class: "mark" });
      g.append(s("rect", { x: p.x0 + slot * k, y: p.y1, width: slot, height: p.y0 - p.y1, fill: "transparent" }), column(x, p.y0, w, p.y0 - sy(v), C.series));
      g.addEventListener("pointermove", (ev) => showTip(ev, [[String(v), "cards finished"]], `hours ${k * B}–${(k + 1) * B}`));
      g.addEventListener("pointerleave", hideTip);
      p.add(g);
    });
    for (let k = 0; k <= this.nBuckets; k += Math.max(1, Math.ceil(this.nBuckets / 6))) {
      p.add(s("text", { x: p.x0 + slot * k, y: p.y0 + 16, "text-anchor": k ? "middle" : "start", class: "tick", text: k ? `${k * B} h` : "0" }));
    }
    $("throughput-sub").textContent = `Cards finished per ${B} h`;
  }

  // ---------------------------------------------------------------- lead time histogram
  leadHist() {
    const run = this.run, now = this.now, m = this.f.metrics, W = this.leadBin;
    const nb = Math.ceil(this.maxLead / W) + 1;
    const counts = new Array(nb).fill(0);
    for (const c of run.card_records) if (c.done_t !== null && c.done_t <= now + 1e-9) counts[Math.floor(c.lead / W)]++;
    const p = new Plot($("leadhist"), { height: 180 });
    const Y = p.yAxis(this.maxLeadCount, undefined, 3);
    const sy = p.sy(Y), sxv = p.sx(nb * W);
    const slot = (p.x1 - p.x0) / nb, w = Math.min(24, slot - 2);
    counts.forEach((v, k) => {
      if (!v) return;
      const g = s("g", { class: "mark" });
      g.append(s("rect", { x: p.x0 + slot * k, y: p.y1, width: slot, height: p.y0 - p.y1, fill: "transparent" }), column(p.x0 + slot * k + (slot - w) / 2, p.y0, w, p.y0 - sy(v), C.series));
      g.addEventListener("pointermove", (ev) => showTip(ev, [[String(v), "cards"]], `lead ${fmt1(k * W)}–${fmt1((k + 1) * W)} h`));
      g.addEventListener("pointerleave", hideTip);
      p.add(g);
    });
    [["lead_p50", "50%"], ["lead_p85", "85%"]].forEach(([k, label], j) => {
      if (m[k] === null) return;
      const x = sxv(m[k]), right = x > (p.x0 + p.x1) / 2;
      p.add(s("line", { x1: x, x2: x, y1: p.y1, y2: p.y0, stroke: C.muted, "stroke-width": 1, "stroke-opacity": ".6" }));
      p.add(s("text", { x: right ? x - 4 : x + 4, y: p.y1 + 9 + j * 14, "text-anchor": right ? "end" : "start", class: "label halo", text: `${label} ${fmt1(m[k])} h` }));
    });
    for (let k = 0; k <= nb; k += Math.max(1, Math.ceil(nb / 6))) p.add(s("text", { x: p.x0 + slot * k, y: p.y0 + 16, "text-anchor": k ? "middle" : "start", class: "tick", text: k ? `${fmtNum(k * W)} h` : "0" }));
  }

  // ---------------------------------------------------------------- generic live line
  line(id, key, max, fmt, liveValue, label, area = false) {
    const run = this.run, now = this.now;
    const p = new Plot($(id), { height: 180 });
    const Y = p.yAxis(max, fmt, 3);
    const X = p.xAxisTime(this.T);
    const sx = p.sx(X), sy = p.sy(Y);
    const pts = upto(run, now, (S, k) => S[key][k], liveValue).map(([t, v]) => [sx(t), sy(v)]);
    if (area) p.add(s("path", { d: `${path(pts)}L${pts[pts.length - 1][0]},${p.y0}L${pts[0][0]},${p.y0}Z`, fill: C.series, "fill-opacity": ".10" }));
    p.add(s("path", { d: path(pts), fill: "none", stroke: C.series, "stroke-width": 2, "stroke-linejoin": "round", "stroke-linecap": "round" }));
    const [ex, ey] = pts[pts.length - 1];
    p.add(s("circle", { cx: ex, cy: ey, r: 4, fill: C.series, stroke: C.surface, "stroke-width": 2 }));
    p.hover((x, ev) => {
      if (x > sx(now)) { hideTip(); return null; }
      const k = seriesIndex(run, ((x - p.x0) / (p.x1 - p.x0)) * X);
      showTip(ev, [[fmt(run.series[key][k]), label]], `hour ${fmt1(run.series.t[k])}`);
      return sx(run.series.t[k]);
    });
  }

  wipLine() { this.line("wipline", "wip", this.maxWip, (v) => String(Math.round(v)), this.f.metrics.wip, "cards in progress"); }
  supLine() { this.line("supline", "s_up", this.maxSup, (v) => `${(v * 100).toFixed(0)}%`, this.f.metrics.s_up, "starved share so far"); }
  dcfdLine() { this.line("dcfdline", "d_cfd", this.maxDcfd, (v) => fmtNum(v), this.f.metrics.d_cfd, "item-hours", true); }

  // ---------------------------------------------------------------- heatmaps
  heat(id, rows, cols, value, max, fmt, tipTitle, unit) {
    const svg = $(id);
    const labelW = 112, cellH = 28, headH = 22;
    const p = new Plot(svg, { height: headH + rows.length * (cellH + 2) + 4, left: labelW, top: headH, bottom: 4, right: 4 });
    const cw = (p.x1 - p.x0) / cols.length;
    cols.forEach(([, label], j) => p.add(s("text", { x: p.x0 + cw * (j + 0.5), y: 14, "text-anchor": "middle", class: "tick", text: label })));
    rows.forEach(([rk, rl], r) => {
      const y = p.y1 + r * (cellH + 2);
      p.add(s("text", { x: p.x0 - 8, y: y + cellH / 2 + 4, "text-anchor": "end", class: "label", text: rl }));
      cols.forEach(([ck, cl], j) => {
        const v = value(rk, ck);
        const [fill, ink] = heatColor(v, max);
        const g = s("g", { class: "mark" });
        g.append(s("rect", { x: p.x0 + cw * j + 1, y, width: cw - 2, height: cellH, rx: 2, fill }));
        const txt = fmt(v);
        if (cw > 40 && txt) g.append(s("text", { x: p.x0 + cw * (j + 0.5), y: y + cellH / 2 + 4, "text-anchor": "middle", class: "cell", fill: ink, text: txt }));
        g.addEventListener("pointermove", (ev) => showTip(ev, [[`${fmt(v) || "0"}${unit}`, cl]], `${rl} · ${tipTitle}`));
        g.addEventListener("pointerleave", hideTip);
        p.add(g);
      });
    });
  }

  stageHeat() {
    const run = this.run, st = this.f.metrics.stage_state_h;
    let max = 0;
    for (const v of Object.values(st)) for (const x of Object.values(v)) max = Math.max(max, x);
    this.heat("heat-stage", run.columns.map((c) => [c.id, c.label]), Object.entries(STATE_LABEL),
      (r, c) => st[r][c], max, (v) => (v > 0.05 ? fmtNum(v) : ""), "card-hours so far", " card-h");
    heatKey($("heat-stage-key"), max, "card-h");
  }

  workerHeat() {
    const ws = this.f.metrics.worker_state_h, now = Math.max(this.now, 1e-9);
    const ids = Object.keys(ws);
    this.heat("heat-worker", ids.map((w) => [w, w === "CV" ? "CV (demo)" : w]), WORKER_STATES,
      (r, c) => ws[r][c] / now, 1, (v) => (v > 0.005 ? `${Math.round(v * 100)}%` : ""), "share of time so far", "");
    heatKey($("heat-worker-key"), 1, "%");
  }

  // ---------------------------------------------------------------- freeze per stage
  freezeBars() {
    const run = this.run, st = this.f.metrics.stage_state_h;
    const svg = $("freezebars");
    const rowH = 26, labelW = 112;
    const p = new Plot(svg, { height: 18 + run.columns.length * (rowH + 4), left: labelW, top: 8, bottom: 10, right: 64 });
    const sx = p.sx(this.maxFreezeStage);
    run.columns.forEach((c, j) => {
      const v = st[c.id].freeze, y = p.y1 + j * (rowH + 4);
      p.add(s("text", { x: p.x0 - 8, y: y + rowH / 2 + 4, "text-anchor": "end", class: "label", text: c.label }));
      const wpx = Math.max(0, sx(v) - p.x0), bh = Math.min(20, rowH - 6), by = y + (rowH - bh) / 2;
      const r = Math.min(4, wpx / 2);
      if (wpx > 0.5) p.add(s("path", { fill: C.state.freeze, d: `M${p.x0},${by}H${p.x0 + wpx - r}Q${p.x0 + wpx},${by} ${p.x0 + wpx},${by + r}V${by + bh - r}Q${p.x0 + wpx},${by + bh} ${p.x0 + wpx - r},${by + bh}H${p.x0}Z` }));
      p.add(s("line", { x1: p.x0, x2: p.x0, y1: y, y2: y + rowH, stroke: C.axis }));
      p.add(s("text", { x: p.x0 + wpx + 6, y: y + rowH / 2 + 4, class: "label", text: `${fmt1(v)} h` }));
    });
  }
}

const fmtNum = (v) => (v === 0 ? "0" : v >= 100 ? Math.round(v).toLocaleString("en") : v >= 10 ? v.toFixed(0) : v.toFixed(1));

function heatKey(el, max, unit) {
  const steps = C.heat.slice(1);
  el.replaceChildren(h("span", { class: "k-lab", text: "0" }), ...steps.map((c) => {
    const i = h("i", {});
    i.style.setProperty("--c", c);
    return i;
  }), h("span", { class: "k-lab", text: unit === "%" ? "100%" : `${fmtNum(max)} ${unit}` }));
}
