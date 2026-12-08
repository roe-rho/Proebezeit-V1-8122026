// Cumulative flow diagram, drawn from server frames up to the current one (no metric is computed here).
import { s, clear } from "./dom.js";
import { fmt1 } from "./format.js";

const X0 = 44, X1 = 548, Y0 = 180, Y1 = 16;

function steps(frames, upto, value, sx, sy) {
  const pts = [];
  let prev = null;
  for (let k = 0; k <= upto; k++) {
    const v = value(frames[k]);
    const x = sx(frames[k].t);
    if (prev !== null && prev !== v) pts.push([x, sy(prev)]);
    pts.push([x, sy(v)]);
    prev = v;
  }
  return pts;
}

const str = (pts) => pts.map(([x, y]) => `${x.toFixed(1)},${y.toFixed(1)}`).join(" ");

export function drawCfd(svg, run, upto) {
  clear(svg);
  const frames = run.frames;
  const T = Math.max(frames[frames.length - 1].t, 1);
  const N = Math.max(run.cards, 1);
  const sx = (t) => X0 + (t / T) * (X1 - X0);
  const sy = (v) => Y0 - (v / N) * (Y0 - Y1);
  const now = frames[upto].t;

  svg.append(
    s("defs", {}, s("pattern", { id: "hatch", width: 6, height: 6, patternUnits: "userSpaceOnUse", patternTransform: "rotate(45)" },
      s("line", { x1: 0, y1: 0, x2: 0, y2: 6, stroke: "#6B123C", "stroke-opacity": ".28", "stroke-width": 2 }))),
    s("line", { x1: X0, y1: Y0, x2: X1, y2: Y0, stroke: "#E2DACB" }),
    s("line", { x1: X0, y1: Y1, x2: X0, y2: Y0, stroke: "#E2DACB" }),
  );

  const arrived = steps(frames, upto, (f) => f.cfd.arrived, sx, sy);
  const done = steps(frames, upto, (f) => f.cfd.done, sx, sy);
  const xNow = sx(now);
  arrived.push([xNow, arrived[arrived.length - 1][1]]);
  done.push([xNow, done[done.length - 1][1]]);
  svg.append(s("polygon", { fill: "url(#hatch)", points: str([...arrived, ...done.slice().reverse()]) }));
  run.columns.forEach((c, i) => {
    const pts = steps(frames, upto, (f) => f.cfd.reached[i], sx, sy);
    pts.push([xNow, pts[pts.length - 1][1]]);
    svg.append(s("polyline", { fill: "none", stroke: "#5A5048", "stroke-width": 1, "stroke-dasharray": "3 3", points: str(pts) }));
  });
  svg.append(
    s("polyline", { fill: "none", stroke: "#1E1B18", "stroke-width": 1.75, points: str(arrived) }),
    s("polyline", { fill: "none", stroke: "#23642B", "stroke-width": 2, points: str(done) }),
    s("line", { x1: xNow, y1: Y1, x2: xNow, y2: Y0, stroke: "#5A5048", "stroke-opacity": ".35" }),
    s("text", { x: 8, y: Y1 + 4, text: String(N) }),
    s("text", { x: 30, y: Y0 + 4, text: "0" }),
    s("text", { x: X0, y: Y0 + 20, text: "h 0" }),
    s("text", { x: X1, y: Y0 + 20, "text-anchor": "end", text: `h ${fmt1(T)}` }),
  );
  svg.setAttribute("aria-label",
    `Cumulative flow: ${frames[upto].cfd.arrived} arrived, ${frames[upto].cfd.done} done by hour ${fmt1(now)}`);
}
