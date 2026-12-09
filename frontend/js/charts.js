// Small SVG chart kit for the live dashboard (dataviz method: thin marks, recessive grid,
// one axis per chart, hover on every mark, text in text inks). Palettes validated with the
// dataviz validator against the paper surface #FFFDF7 (see DECISION_LOG B14).
import { s, h, clear } from "./dom.js";

export const C = {
  surface: "#FFFDF7", grid: "#ECE5D6", axis: "#D8CFBE", ink: "#1E1B18", muted: "#5A5048",
  series: "#257de0", cv: "#B8407A",
  state: { queue: "#00b894", active: "#257de0", freeze: "#f2a600", blocked: "#ec4647" },
  backlog: "#E2DACB", done: "#A8E0A0", doneLine: "#23642B",
  // ordinal blue ramps (validated --ordinal; 5-6 steps rely on the 2px gap + labels)
  ramps: {
    1: ["#519ced"], 2: ["#84b9f3", "#2370cd"], 3: ["#84b9f3", "#519ced", "#1b64be"],
    4: ["#84b9f3", "#519ced", "#2370cd", "#0f4a96"],
    5: ["#84b9f3", "#519ced", "#257de0", "#1b64be", "#0f4a96"],
    6: ["#84b9f3", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"],
  },
  heat: ["#F3EEE4", "#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"],
};

// ------------------------------------------------------------------ tooltip (one for the page)
let tip;
function tooltip() {
  if (!tip) {
    tip = h("div", { class: "viz-tip", role: "status", "aria-live": "off" });
    document.body.append(tip);
  }
  return tip;
}
export function showTip(ev, rows, title) {
  const t = tooltip();
  t.replaceChildren(
    title ? h("div", { class: "viz-tip-title", text: title }) : null,
    ...rows.map(([value, label, color, kind]) => h("div", { class: "viz-tip-row" },
      color ? h("i", { class: kind === "box" ? "box" : "line", "data-c": color }) : null,
      h("b", { text: value }), h("span", { text: label }))),
  );
  for (const i of t.querySelectorAll("i[data-c]")) i.style.setProperty("--c", i.dataset.c);
  t.hidden = false;
  const x = ev.clientX + 14, y = ev.clientY + 14;
  const r = t.getBoundingClientRect();
  t.style.left = `${Math.min(x, window.innerWidth - r.width - 8)}px`;
  t.style.top = `${Math.min(y, window.innerHeight - r.height - 8)}px`;
}
export function hideTip() { if (tip) tip.hidden = true; }

// ------------------------------------------------------------------ scales / axes
export function nice(max, count = 4) {
  if (!(max > 0)) return { max: 1, step: 1 / count };
  const raw = max / count;
  const mag = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((st) => st >= raw);
  return { max: Math.ceil(max / step) * step, step };
}

const fmtTick = (v) => (Math.abs(v) >= 10000 ? `${Math.round(v / 1000)}K` : Number.isInteger(v) ? v.toLocaleString("en") : v.toFixed(1));

export class Plot {
  constructor(svg, { height = 200, left = 40, right = 16, top = 12, bottom = 26 } = {}) {
    this.svg = svg;
    this.w = Math.max(svg.clientWidth || svg.parentElement.clientWidth || 400, 240);
    this.h = height;
    this.m = { left, right, top, bottom };
    clear(svg);
    svg.setAttribute("viewBox", `0 0 ${this.w} ${this.h}`);
    svg.setAttribute("height", String(this.h));
    this.x0 = left; this.x1 = this.w - right; this.y0 = this.h - bottom; this.y1 = top;
  }
  sx(domainMax) { return (v) => this.x0 + (domainMax > 0 ? v / domainMax : 0) * (this.x1 - this.x0); }
  sy(domainMax) { return (v) => this.y0 - (domainMax > 0 ? v / domainMax : 0) * (this.y0 - this.y1); }
  add(...els) { this.svg.append(...els); return els[0]; }

  yAxis(max, fmt = fmtTick, count = 4) {
    const n = nice(max, count);
    const sy = this.sy(n.max);
    for (let v = 0; v <= n.max + 1e-9; v += n.step) {
      this.add(s("line", { x1: this.x0, x2: this.x1, y1: sy(v), y2: sy(v), stroke: v === 0 ? C.axis : C.grid, "stroke-width": 1 }));
      this.add(s("text", { x: this.x0 - 6, y: sy(v) + 3.5, "text-anchor": "end", class: "tick", text: fmt(v) }));
    }
    return n.max;
  }
  xAxisTime(max, unit = "h") {
    const n = nice(max, Math.max(2, Math.floor((this.x1 - this.x0) / 90)));
    const sx = this.sx(n.max);
    for (let v = 0; v <= n.max + 1e-9; v += n.step) {
      const last = v + n.step > n.max + 1e-9;
      this.add(s("text", { x: sx(v), y: this.y0 + 16, "text-anchor": v === 0 ? "start" : last ? "end" : "middle", class: "tick", text: last ? `${fmtTick(v)} ${unit}` : fmtTick(v) }));
    }
    return n.max;
  }
  // a transparent layer over the plot area for crosshair charts
  hover(onMove) {
    const r = s("rect", { x: this.x0, y: this.y1, width: this.x1 - this.x0, height: this.y0 - this.y1, fill: "transparent", class: "hit" });
    const hair = s("line", { y1: this.y1, y2: this.y0, stroke: C.muted, "stroke-opacity": ".45", "stroke-width": 1, visibility: "hidden" });
    this.add(hair, r);
    r.addEventListener("pointermove", (ev) => {
      const pt = this.svg.createSVGPoint();
      pt.x = ev.clientX; pt.y = ev.clientY;
      const p = pt.matrixTransform(this.svg.getScreenCTM().inverse());
      const x = onMove(p.x, ev);
      if (x === null || x === undefined) { hair.setAttribute("visibility", "hidden"); return; }
      hair.setAttribute("x1", x); hair.setAttribute("x2", x); hair.setAttribute("visibility", "visible");
    });
    r.addEventListener("pointerleave", () => { hair.setAttribute("visibility", "hidden"); hideTip(); });
  }
}

export const path = (pts) => pts.map(([x, y], i) => `${i ? "L" : "M"}${x.toFixed(1)},${y.toFixed(1)}`).join("");

// a 4px-rounded-top column from the baseline (square at the baseline)
export function column(x, y, w, h0, fill) {
  const r = Math.min(4, w / 2, h0);
  if (h0 <= 0.5) return s("rect", { x, y: y - 1, width: w, height: 1, fill });
  return s("path", { fill, d: `M${x},${y}V${y - h0 + r}Q${x},${y - h0} ${x + r},${y - h0}H${x + w - r}Q${x + w},${y - h0} ${x + w},${y - h0 + r}V${y}Z` });
}

export function legend(el, items) {
  el.replaceChildren(...items.map(([label, color, kind]) => {
    const i = h("i", { class: kind || "box" });
    i.style.setProperty("--c", color);
    return h("span", {}, i, label);
  }));
}

export function heatColor(v, max) {
  if (!(v > 0) || !(max > 0)) return [C.heat[0], C.ink];
  const k = 1 + Math.min(C.heat.length - 2, Math.floor((v / max) * (C.heat.length - 1.0001)));
  return [C.heat[k], k >= 4 ? "#FFFFFF" : C.ink];
}

// ---------------------------------------------------------------- standalone export
// Copies the chart into a self-contained SVG (computed text styles inlined, paper background,
// title on top). PNG = that SVG drawn on a 2x canvas. Data URLs only, so the strict CSP holds.
const SVGNS = "http://www.w3.org/2000/svg";
const TEXT_PROPS = ["font-family", "font-size", "font-weight", "fill", "fill-opacity", "paint-order", "stroke", "stroke-width", "stroke-linejoin", "font-variant-numeric"];

// legend entries from the HTML legend next to the chart: [[label, colour, shape], ...]
function legendItems(svg) {
  const el = svg.parentElement.querySelector(".viz-legend");
  if (!el) return [];
  return [...el.querySelectorAll("span")].map((sp) => {
    const i = sp.querySelector("i");
    return [sp.textContent.trim(), i ? i.style.getPropertyValue("--c") : "#000", i ? i.className : "box"];
  });
}

function standalone(svg, title) {
  const box = svg.viewBox.baseVal;
  const items = legendItems(svg);
  const w = box.width || svg.clientWidth, top = 32;
  const plotH = box.height || svg.clientHeight, hgt = plotH + (items.length ? 30 : 0);
  const out = document.createElementNS(SVGNS, "svg");
  out.setAttribute("xmlns", SVGNS);
  out.setAttribute("width", String(Math.ceil(w + 24)));
  out.setAttribute("height", String(Math.ceil(hgt + top + 16)));
  out.setAttribute("viewBox", `-12 ${-top} ${Math.ceil(w + 24)} ${Math.ceil(hgt + top + 16)}`);
  const bg = document.createElementNS(SVGNS, "rect");
  for (const [k, v] of Object.entries({ x: -12, y: -top, width: w + 24, height: hgt + top + 16, fill: C.surface })) bg.setAttribute(k, String(v));
  const t = document.createElementNS(SVGNS, "text");
  for (const [k, v] of Object.entries({ x: 0, y: -12, "font-family": "Fraunces, Georgia, serif", "font-size": 15, "font-weight": 600, fill: "#1E1B18" })) t.setAttribute(k, String(v));
  t.textContent = title;
  const g = svg.cloneNode(true);
  const src = svg.querySelectorAll("text"), dst = g.querySelectorAll("text");
  src.forEach((el, i) => {
    const cs = getComputedStyle(el);
    for (const p of TEXT_PROPS) { const v = cs.getPropertyValue(p); if (v && v !== "none" && v !== "normal") dst[i].setAttribute(p, v); }
  });
  g.removeAttribute("class");
  g.removeAttribute("id");
  g.setAttribute("x", "0");
  g.setAttribute("y", "0");
  g.setAttribute("width", String(w));
  g.setAttribute("height", String(plotH));
  for (const el of g.querySelectorAll(".hit")) el.remove();
  out.append(bg, t, g);
  let x = 0;
  for (const [label, colour, shape] of items) {
    const y = plotH + 18;
    const mark = document.createElementNS(SVGNS, shape.includes("dot") ? "circle" : "rect");
    const attrs = shape.includes("dot") ? { cx: x + 5, cy: y - 4, r: 4.5, fill: colour }
      : shape.includes("line") ? { x, y: y - 5, width: 14, height: 2, fill: colour }
      : { x, y: y - 10, width: 12, height: 12, rx: 2, fill: colour };
    for (const [k, v] of Object.entries(attrs)) mark.setAttribute(k, String(v));
    const tx = document.createElementNS(SVGNS, "text");
    for (const [k, v] of Object.entries({ x: x + 18, y, "font-family": "Instrument Sans, Arial, sans-serif", "font-size": 12, fill: "#1E1B18" })) tx.setAttribute(k, String(v));
    tx.textContent = label;
    out.append(mark, tx);
    x += 26 + label.length * 6.6;
  }
  return { text: new XMLSerializer().serializeToString(out), width: w + 24, height: hgt + top + 16 };
}

function download(href, name) {
  const a = document.createElement("a");
  a.href = href;
  a.download = name;
  document.body.append(a);
  a.click();
  a.remove();
}

export function exportChart(svg, title, name, kind) {
  const { text, width, height } = standalone(svg, title);
  const url = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(text)}`;
  if (kind === "svg") { download(url, name); return; }
  const img = new Image();
  img.onload = () => {
    const scale = 2, canvas = document.createElement("canvas");
    canvas.width = Math.ceil(width * scale);
    canvas.height = Math.ceil(height * scale);
    const ctx = canvas.getContext("2d");
    ctx.scale(scale, scale);
    ctx.drawImage(img, 0, 0, width, height);
    download(canvas.toDataURL("image/png"), name);
  };
  img.src = url;
}
