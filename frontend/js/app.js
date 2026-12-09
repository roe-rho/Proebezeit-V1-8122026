// Board lab: setup form -> POST /api/board/runs -> client-side playback of server frames.
import { h, icon, $ } from "./dom.js";
import { fmt1, fmt2, pct, int } from "./format.js";
import { Board } from "./board.js";
import { Dashboard } from "./dashboard.js";
import { mountGlossary } from "./glossary.js";

const state = { presets: null, run: null, i: 0, playing: false, speed: 1, clock: 0, last: 0, opener: null,
  edit: null, applied: null, seat: null };

// ------------------------------------------------------------------ api
async function api(path, options = {}) {
  const res = await fetch(path, { credentials: "same-origin", ...options });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(body.message || `Request failed (${res.status})`);
  return body;
}

// ------------------------------------------------------------------ setup: stage editor
// Stages carry a stable id (st_1, st_2, …) that keys every engine table. The name is display
// only, so renaming never changes a seeded run; the type (industry stage) sets pen and CV fit.
function industry() {
  return state.presets.industries.find((x) => x.id === $("f-industry").value);
}

// Pen colours a custom stage can take (DESIGN.md marker pens, named by role category).
const PENS = [["dev", "Blue · development"], ["qa", "Green · quality"], ["ops", "Orange · operations"],
  ["design", "Pink · design"], ["edu", "Yellow · education"], ["mfg", "Teal · manufacturing"]];
const isCustom = (k) => /^custom_\d+$/.test(k);

function kind(id) {
  return industry().stages.find((st) => st.id === id);
}

// stage type of an editor row; custom stages have none (own name and colour, no CV experience)
function typeOf(st) {
  return isCustom(st.kind) ? { id: st.kind, label: "Custom", pen: st.pen, rework_pct: 0, custom: true } : kind(st.kind);
}

function loadPreset(bp) {
  state.edit = {
    next: bp.stages.length + 1,
    stages: bp.stages.map((st, i) => ({ stage_id: `st_${i + 1}`, kind: st.kind, name: kind(st.kind).label,
      wip: st.wip, seats: st.seats, rework_pct: st.rework_pct, months: 0 })),
  };
  renderEditor();
}

function numberInput(value, [min, max], label, onInput, disabled = false) {
  const el = h("input", { type: "number", value, min, max, step: 1, inputmode: "numeric", required: true,
    "aria-label": label, disabled });
  el.addEventListener("input", () => { onInput(Number(el.value)); refreshChecks(); });
  return el;
}

function iconBtn(id, label, onClick, disabled) {
  return h("button", { class: "row-btn", type: "button", "aria-label": label, title: label, disabled,
    on: { click: onClick } }, icon(id));
}

function renderEditor() {
  const L = state.presets.limits, E = state.edit.stages, hasCv = $("f-cv").value !== "";
  const rows = E.map((st, i) => {
    const k = typeOf(st);
    const name = h("input", { type: "text", value: st.name, maxlength: 40, required: true, class: "name",
      "aria-label": `Name of stage ${i + 1}` });
    name.addEventListener("input", () => { st.name = name.value; fillCvSelect(); idleBoard(); });
    name.addEventListener("change", () => { if (name.value.trim()) renameStage(st.stage_id, name.value, false); });
    return h("tr", { data: { stage: st.stage_id } },
      h("td", { class: "pos num", text: String(i + 1) }),
      h("td", {}, name),
      h("td", { class: "kind" }, h("i", { class: `pen-sw pen-${k.pen}` }), k.label),
      h("td", {}, numberInput(st.wip, L.wip, `${st.name} WIP limit`, (v) => (st.wip = v))),
      h("td", {}, numberInput(st.seats, L.seats, `${st.name} seats`, (v) => (st.seats = v))),
      h("td", { class: "pctcell" }, i === 0
        ? h("span", { class: "muted", title: "The first stage has no stage before it", text: "–" })
        : [numberInput(st.rework_pct, L.rework_pct, `${st.name} rework chance back to the stage before, percent`, (v) => (st.rework_pct = v)), h("span", { class: "unit", text: "%" })]),
      h("td", {}, k.custom
        ? h("span", { class: "muted", title: "Custom stages have no stage type, so the CV profile has no experience for them: the CV seat works at novice speed there and never swarms into them.", text: "n/a" })
        : numberInput(st.months, L.months, `${st.name} demo CV months`, (v) => (st.months = v), !hasCv)),
      h("td", { class: "row-tools" },
        iconBtn("i-up", `Move ${st.name} earlier`, () => moveStage(i, -1), i === 0),
        iconBtn("i-dn", `Move ${st.name} later`, () => moveStage(i, 1), i === E.length - 1),
        iconBtn("i-x", `Remove ${st.name}`, () => { E.splice(i, 1); renderEditor(); }, E.length <= L.stages[0])),
    );
  });
  $("stage-rows").replaceChildren(...rows);
  const used = new Set(E.map((st) => st.kind));
  const full = E.length >= L.stages[1];
  $("add-chips").replaceChildren(...industry().stages.filter((k) => !used.has(k.id)).map((k) => h("button", {
    class: `chip pen-${k.pen}`, type: "button", disabled: full,
    title: full ? `At most ${L.stages[1]} stages` : `Adds ${k.label}: WIP ${state.presets.defaults.wip}, rework ${k.rework_pct} %`,
    on: { click: () => addStage(k) },
  }, icon("i-plus"), k.label)), customAdder(full));
  $("preset-chips").replaceChildren(...industry().board_presets.map((bp) => h("button", {
    class: "chip preset", type: "button", title: bp.note, on: { click: () => loadPreset(bp) },
  }, h("b", { text: bp.label }), h("small", { text: bp.note }))));
  fillCvSelect();
  refreshChecks();
  idleBoard();
}

// Until the simulation starts the board shows only its columns: no cards, no seats, no metrics.
function idleBoard() {
  if (state.run) return;
  board.skeleton(state.edit.stages.map((st) => ({ id: st.stage_id, label: st.name || typeOf(st).label,
    pen: typeOf(st).pen, wip_limit: st.wip })),
  "Not started yet. Press ▶ Play or “Apply & re-run” to start the simulation; cards appear once it runs.");
}

function addStage(k, name = k.label, pen = undefined) {
  const E = state.edit.stages;
  E.push({ stage_id: `st_${state.edit.next++}`, kind: k.id, name, pen, wip: state.presets.defaults.wip,
    seats: state.presets.defaults.workers, rework_pct: E.length ? k.rework_pct : 0, months: 0 });
  renderEditor();
}

// "+ Custom stage": a chip that opens a small inline form (name + colour). Enter adds, Esc cancels.
function customAdder(full) {
  const chip = h("button", { class: "chip custom", type: "button", disabled: full,
    title: full ? `At most ${state.presets.limits.stages[1]} stages` : "Add a stage with your own name and colour" },
    icon("i-plus"), "Custom stage");
  chip.addEventListener("click", () => {
    const name = h("input", { type: "text", maxlength: 40, placeholder: "Stage name", "aria-label": "Name of the custom stage", required: true });
    const pen = h("select", { "aria-label": "Colour of the custom stage" },
      ...PENS.map(([v, label]) => h("option", { value: v, text: label })));
    const add = h("button", { class: "btn primary small", type: "button", text: "Add" });
    const cancel = h("button", { class: "btn small", type: "button", text: "Cancel" });
    const form = h("span", { class: "custom-form", role: "group", "aria-label": "New custom stage" }, name, pen, add, cancel);
    const done = (ok) => {
      const v = name.value.replace(/\s+/g, " ").trim();
      if (ok && !v) { name.focus(); name.setAttribute("aria-invalid", "true"); return; }
      if (ok) {
        const used = new Set(state.edit.stages.map((st) => st.kind));
        let n = 1;
        while (used.has(`custom_${n}`)) n++;
        addStage({ id: `custom_${n}`, rework_pct: 0 }, v, pen.value);
      } else renderEditor();
    };
    add.addEventListener("click", () => done(true));
    cancel.addEventListener("click", () => done(false));
    form.addEventListener("keydown", (e) => {
      if (e.key === "Enter") { e.preventDefault(); done(true); }
      else if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); done(false); }
    });
    chip.replaceWith(form);
    name.focus();
  });
  return chip;
}

function moveStage(i, d) {
  const E = state.edit.stages;
  [E[i], E[i + d]] = [E[i + d], E[i]];
  renderEditor();
  $("stage-rows").querySelectorAll("tr")[i + d]?.querySelector(d < 0 ? ".row-btn" : ".row-btn:nth-child(2)")?.focus();
}

function fillCvSelect() {
  const sel = $("f-cv");
  const prev = sel.value;
  const E = state.edit.stages;
  sel.replaceChildren(h("option", { value: "", text: "None (synthetic seats only)" }),
    ...E.map((st) => h("option", { value: st.stage_id, text: st.name || typeOf(st).label })));
  sel.value = E.some((st) => st.stage_id === prev) ? prev : "";
  syncCvControls();
}

function syncCvControls() {
  const hasCv = $("f-cv").value !== "";
  $("f-rule").disabled = !hasCv;
  $("f-swarm").disabled = !hasCv;
  $("swarm-wrap").setAttribute("aria-disabled", String(!hasCv));
  if (!hasCv) $("f-swarm").checked = false;
  // custom stages show "n/a" instead of a months input
  for (const inp of $("stage-rows").querySelectorAll("tr td:nth-child(7) input")) inp.disabled = !hasCv;
  refreshChecks();
}

// Inline warnings (no dialogs) and the "not applied yet" marker.
function refreshChecks() {
  if (!state.edit) return;
  if (!state.run) setTimeout(idleBoard, 0); // WIP limits shown on the empty board
  const E = state.edit.stages;
  const warn = [];
  for (const st of E) if (st.wip < st.seats) warn.push(`${st.name}: WIP ${st.wip} < ${st.seats} seats. Some seats will idle even without a downstream jam.`);
  if (E.length > 5) warn.push("Wide board—use Drawer view for captures.");
  const seats = E.reduce((n, st) => n + (Number(st.seats) || 0), 0);
  if (seats > 10) warn.push(`${seats} seats in total: harder to read in Heatmap · worker time.`);
  $("warnings").replaceChildren(...warn.map((w) => h("li", { text: w })));
  for (const tr of $("stage-rows").querySelectorAll("tr")) {
    const st = E.find((x) => x.stage_id === tr.dataset.stage);
    tr.classList.toggle("warn", !!st && st.wip < st.seats);
  }
  const dirty = state.applied !== null && applyKey(readRequest().body) !== state.applied;
  $("dirty").hidden = !dirty;
  $("run-btn").classList.toggle("pending", dirty);
}

function applyKey(body) {
  return JSON.stringify({ ...body, stages: body.stages.map(({ name, ...rest }) => rest) });
}

function resetForm() {
  const d = state.presets.defaults;
  $("f-cards").value = d.cards;
  $("f-seed").value = d.seed;
  $("f-rule").value = d.rule_set;
  $("f-swarm").checked = false;
  $("f-cv").value = "";
  loadPreset(industry().board_presets[0]);
  $("form-error").textContent = "";
}

function readRequest() {
  const L = state.presets.limits;
  const E = state.edit.stages;
  const cards = Number($("f-cards").value), seed = Number($("f-seed").value);
  const errors = [];
  const inRange = (v, [lo, hi]) => Number.isInteger(v) && v >= lo && v <= hi;
  if (!inRange(E.length, L.stages)) errors.push(`Use ${L.stages[0]}–${L.stages[1]} stages.`);
  if (!inRange(cards, L.cards)) errors.push(`Cards must be ${L.cards[0]}–${L.cards[1]}.`);
  if (!Number.isInteger(seed) || seed < 0) errors.push("Seed must be a whole number ≥ 0.");
  for (const st of E) {
    if (!st.name.trim()) errors.push("Every stage needs a name.");
    if (!inRange(st.wip, L.wip)) errors.push(`WIP limits must be ${L.wip[0]}–${L.wip[1]}.`);
    if (!inRange(st.seats, L.seats)) errors.push(`Seats must be ${L.seats[0]}–${L.seats[1]}.`);
    if (!inRange(st.rework_pct, L.rework_pct)) errors.push(`Rework must be ${L.rework_pct[0]}–${L.rework_pct[1]} %.`);
    if (!inRange(st.months, L.months)) errors.push(`Months must be ${L.months[0]}–${L.months[1]}.`);
  }
  const cv = $("f-cv").value || null;
  return {
    errors: [...new Set(errors)],
    body: { industry_id: $("f-industry").value, cards, seed, cv_stage: cv, rule_set: $("f-rule").value,
      swarming: cv !== null && $("f-swarm").checked,
      stages: E.map((st, i) => ({ stage_id: st.stage_id, kind: st.kind, name: st.name.trim() || typeOf(st).label, pen: isCustom(st.kind) ? st.pen : undefined,
        wip_limit: st.wip, seats: st.seats, rework_pct: i === 0 ? 0 : st.rework_pct, demo_months: cv ? st.months : 0 })) },
  };
}

async function submit(ev) {
  ev.preventDefault();
  const { errors, body } = readRequest();
  $("form-error").textContent = errors.join(" ");
  if (errors.length) return;
  const btn = $("run-btn");
  btn.disabled = true;
  btn.textContent = "Running…";
  $("board").classList.add("busy");
  try {
    const run = await api("/api/board/runs", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
    });
    run.titles = industry().titles;
    run.size_hours = industry().size_hours;
    state.applied = applyKey(body);
    loadRun(run);
    play(); // the simulation starts right away; the board fills as it plays
  } catch (e) {
    $("form-error").textContent = e.message;
  } finally {
    $("board").classList.remove("busy");
    btn.disabled = false;
    btn.textContent = "Apply & re-run";
    refreshChecks();
  }
}

// Rename = display only: no re-run. The server keeps the new name for the CSV export.
let renameT;
function renameStage(stageId, name, fromBoard) {
  name = name.replace(/\s+/g, " ").trim().slice(0, 40);
  if (!name) return;
  const st = state.edit.stages.find((x) => x.stage_id === stageId);
  if (st) {
    st.name = name;
    const inp = $("stage-rows").querySelector(`tr[data-stage="${stageId}"] input.name`);
    if (inp && fromBoard) inp.value = name;
    fillCvSelect();
  }
  const run = state.run;
  const col = run && run.columns.find((c) => c.id === stageId);
  if (!col || col.label === name) return;
  col.label = name;
  board.setLabel(stageId, name);
  dash.render(state.i);
  renderSeat();
  clearTimeout(renameT);
  renameT = setTimeout(() => {
    api(`/api/board/runs/${run.run_id}/names`, { method: "PATCH", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ names: Object.fromEntries(run.columns.map((c) => [c.id, c.label])) }) })
      .catch((e) => { $("form-error").textContent = `Rename not saved for the CSV: ${e.message}`; });
  }, 300);
}

// ------------------------------------------------------------------ playback
const board = new Board($("board"), { onCard: openCard, onMore: openList, onSeat: openSeat,
  onRename: (id, name) => renameStage(id, name, true) });
const dash = new Dashboard();
let dashPending = false;

function loadRun(run) {
  pause();
  state.run = run;
  state.i = 0;
  state.clock = 0;
  const ind = industry();
  $("title").textContent = `${ind.label} board${run.swarming ? " · swarming on" : ""}`;
  const cvText = run.cv ? `demo CV worker in ${run.columns.find((c) => c.id === run.cv.home).label} (${run.cv.rule_set})` : "all seats synthetic";
  $("meta").textContent = `${run.columns.length} stages · ${run.cards} cards · ${cvText}`;
  board.mount(run);
  dash.mount(run);
  closeSeat(false);
  const scrub = $("pb-scrub");
  scrub.max = String(run.frames.length - 1);
  for (const id of ["pb-reset", "pb-play", "pb-step", "pb-scrub"]) $(id).disabled = false;
  fillExport(run);
  show(0, false);
}

function show(i, animate) {
  const run = state.run;
  state.i = Math.max(0, Math.min(i, run.frames.length - 1));
  const f = run.frames[state.i];
  board.render(f, animate);
  renderFinal(state.i === run.frames.length - 1);
  if (!dashPending) {
    dashPending = true;
    requestAnimationFrame(() => { dashPending = false; if (state.run) dash.render(state.i); });
  }
  $("pb-scrub").value = String(state.i);
  $("clock").textContent = `hour ${fmt1(f.t)} / ${run.horizon_h}`;
  $("status").textContent = `seed ${run.seed} · topo ${run.topology} · event ${state.i} / ${run.frames.length - 1}`;
  $("status").title = "topo = short hash of stages, WIP limits, seats, rework and CV settings (not names)";
  renderSeat();
  if (state.i === run.frames.length - 1) pause();
}

// ------------------------------------------------------------------ seat inspector
const ACT = {
  started: (l) => `pulled #${l.card} from its home queue`,
  swarmed: (l, col) => `home queue was empty, so it pulled #${l.card} in ${col} (eligible stage)`,
  finished: (l) => `finished #${l.card}`,
  handed_off: (l, col) => `handed #${l.card} on to ${col}`,
  returned: (l, col) => `sent #${l.card} back to ${col} for rework`,
  blocked: (l) => `#${l.card} got blocked; the seat waits with it`,
};
const NOW = {
  busy: "working at home", swarming: "swarming (helping downstream)", held: "held: keeps a finished card during a handoff freeze",
  wip_capped: "idle: home column is at its WIP limit", starved: "starved: nothing to pull at home",
  no_work_left: "idle: no work left upstream",
};
const TREND_H = 8;

function colLabel(id) {
  if (id === "done") return "Done";
  const c = state.run.columns.find((x) => x.id === id);
  return c ? c.label : id;
}

function openSeat(id, el) {
  state.seat = { id, opener: el };
  $("seat-pop").hidden = false;
  renderSeat();
  $("sp-close").focus();
}

function closeSeat(refocus = true) {
  if (!state.seat) return;
  const id = state.seat.id;
  state.seat = null;
  $("seat-pop").hidden = true;
  if (refocus) document.querySelector(`.av[data-seat="${id}"]`)?.focus();
}

function renderSeat() {
  if (!state.seat || !state.run) return;
  const run = state.run, f = run.frames[state.i];
  const w = f.workers.find((x) => x.id === state.seat.id);
  if (!w) { closeSeat(false); return; }
  const t = Math.max(f.t, 1e-9);
  // the share at an earlier frame, for the ↑ / ↓ cue (display only: hours come from the engine)
  let j = state.i;
  while (j > 0 && run.frames[j].t > f.t - TREND_H) j--;
  const prev = run.frames[j], tp = prev.t;
  const share = (fr, tt, keys) => (tt > 0 ? keys.reduce((n, k) => n + fr.metrics.worker_state_h[w.id][k], 0) / tt : null);
  const row = (label, keys, note) => {
    const now = share(f, t, keys), then = share(prev, tp, keys);
    let cue = "", cls = "flat";
    if (then !== null && f.t - tp > 0.5) {
      const d = (now - then) * 100;
      if (d >= 1) { cue = "↑"; cls = "up"; } else if (d <= -1) { cue = "↓"; cls = "down"; } else cue = "→";
    }
    return [h("dt", { text: label, title: note }),
      h("dd", { class: "num" }, `${Math.round(now * 100)}%`, cue ? h("span", { class: `cue ${cls}`, title: `since hour ${fmt1(tp)}`, text: cue }) : null)];
  };
  const working = w.state === "busy" || w.state === "swarming";
  const out = working ? `${(1000 / w.factor_milli).toFixed(1)}x` : "0.0x";
  const outNote = working
    ? (w.factor_milli === 1000 ? "base speed" : `${w.cv ? "CV stage fit" : "factor"} in ${colLabel(w.col)}: takes ${(w.factor_milli / 1000).toFixed(2)}× the base time`)
    : "not working right now";
  const l = w.last;
  const reason = l ? `hour ${fmt1(l.t)}: ${ACT[l.act](l, colLabel(l.col))}` : "no action yet";
  $("sp-title").textContent = `${w.id} · home ${colLabel(w.home)}`;
  $("sp-body").replaceChildren(
    h("p", { class: "sp-tag", text: w.cv ? "Demo CV seat (experience-based speed)" : "Synthetic seat (base speed at home)" }),
    h("p", { class: "sp-now" }, h("b", { text: NOW[w.state] || w.state }), w.card ? ` · card #${w.card}` : ""),
    h("p", { class: "sp-out" }, h("span", { class: "num big", text: out }), h("span", { text: ` effective output · ${outNote}` })),
    h("dl", { class: "sp-metrics" }, ...row("Busy", ["busy", "swarming"], "working at home or swarming"),
      ...row("S_up · starved", ["starved"], "nothing to pull at home"), ...row("Held", ["held"], "kept a finished card during a handoff freeze")),
    h("p", { class: "sp-why" }, h("span", { class: "muted", text: "Last action · " }), reason),
  );
  // place under the seat token, inside the viewport
  const el = document.querySelector(`.av[data-seat="${w.id}"]`);
  const pop = $("seat-pop");
  if (el) {
    const r = el.getBoundingClientRect(), pw = pop.offsetWidth || 300;
    pop.style.setProperty("--x", `${Math.max(8, Math.min(window.innerWidth - pw - 8, r.left - 12))}px`);
    pop.style.setProperty("--y", `${Math.min(window.innerHeight - pop.offsetHeight - 8, r.bottom + 10)}px`);
  }
}

function renderFinal(atEnd) {
  const fin = $("final");
  if (atEnd) {
    const r = state.run.final;
    const words = { drained: "All cards done", deadlocked: "Stopped: deadlock (no card can move)",
      capped_horizon: `Stopped at the ${state.run.horizon_h} h horizon`, capped_events: "Stopped at the event guard" };
    fin.replaceChildren(h("b", { text: words[r.outcome] || r.outcome }),
      ` · makespan ${fmt1(r.makespan_h)} h · lead p50 / p85 / p95 ${fmt1(r.lead_p50)} / ${fmt1(r.lead_p85)} / ${fmt1(r.lead_p95)} h`,
      r.littles_law_err !== null ? ` · Little's law check ${r.littles_law_err < 1e-9 ? "holds" : "off"}` : "");
    fin.hidden = false;
  } else fin.hidden = true;
}

function play() {
  if (!state.run) { $("setup-form").requestSubmit(); return; } // first Play = start the simulation
  if (state.i >= state.run.frames.length - 1) show(0, false);
  state.playing = true;
  state.clock = state.run.frames[state.i].t;
  state.last = performance.now();
  setPlayIcon();
  requestAnimationFrame(tick);
}

function pause() {
  state.playing = false;
  setPlayIcon();
}

function setPlayIcon() {
  const b = $("pb-play");
  b.setAttribute("aria-label", state.playing ? "Pause" : "Play");
  b.replaceChildren(icon(state.playing ? "i-pause" : "i-play"));
}

// 1× = 1 simulated hour per second; speed changes the display only.
function tick(now) {
  if (!state.playing) return;
  const dt = Math.min(now - state.last, 1000) / 1000;
  state.last = now;
  state.clock += dt * state.speed;
  const frames = state.run.frames;
  let j = state.i;
  while (j + 1 < frames.length && frames[j + 1].t <= state.clock) j++;
  if (j !== state.i) show(j, true);
  if (state.playing) requestAnimationFrame(tick);
}

function step() {
  pause();
  if (state.run) show(state.i + 1, true);
}

// ------------------------------------------------------------------ drawer
function openDrawer(kicker, title, body, opener) {
  if ($("glossary").dataset.open === "true") { $("glossary").dataset.open = "false"; $("gl-btn").setAttribute("aria-expanded", "false"); }
  state.opener = opener || document.activeElement;
  $("d-kicker").textContent = kicker;
  $("d-title").textContent = title;
  $("d-body").replaceChildren(body);
  $("drawer").dataset.open = "true";
  $("d-close").focus();
}

function openGlossary() {
  closeDrawer();
  state.glOpener = document.activeElement;
  $("glossary").dataset.open = "true";
  $("gl-btn").setAttribute("aria-expanded", "true");
  $("gl-search").focus();
}

function closeGlossary() {
  if ($("glossary").dataset.open !== "true") return false;
  $("glossary").dataset.open = "false";
  $("gl-btn").setAttribute("aria-expanded", "false");
  (state.glOpener && state.glOpener.isConnected ? state.glOpener : $("gl-btn")).focus();
  return true;
}

function closeDrawer() {
  if ($("drawer").dataset.open !== "true") return;
  $("drawer").dataset.open = "false";
  if (state.opener && state.opener.isConnected) state.opener.focus();
}

function findCard(id) {
  const f = state.run.frames[state.i];
  for (const [colId, list] of Object.entries(f.cols)) {
    const c = list.find((x) => x.id === id);
    if (c) return [c, colId];
  }
  for (const key of ["backlog", "done"]) {
    const c = f[key].top.find((x) => x.id === id);
    if (c) return [c, key];
  }
  return [null, null];
}

function openCard(id, opener) {
  const run = state.run;
  const f = run.frames[state.i];
  const [c, colId] = findCard(id);
  if (!c) return;
  const col = run.columns.find((x) => x.id === colId);
  const stageLabel = col ? col.label : colId === "done" ? "Done" : "Backlog";
  const stateWords = { backlog: "Waiting in the backlog", queued: c.rework ? "Rework, waiting for a worker" : "Waiting for a worker",
    active: `In progress · ${c.worker}`, done_wait: `Freeze · finished here, waiting for a slot downstream (${fmt1(c.wait)} h)`,
    blocked: "Blocked by an external dependency", done: "Done" };
  const rows = [
    ["Size", `${c.size}${run.size_hours && run.size_hours[c.size] ? ` · ${run.size_hours[c.size]} h base` : ""}`],
    ["Stage", stageLabel],
    ["State", stateWords[c.state] || c.state],
    ["Worker", c.worker ? `${c.worker}${c.state === "done_wait" ? " (held)" : ""}` : "–"],
    ["Attempt", c.stage_idx !== null ? String(c.attempt) : "–"],
    [c.state === "done" ? "Lead time" : "Lead so far", `${fmt1(c.state === "done" ? c.lead : f.t)} h`],
    ["Draw index", c.stage_idx !== null ? `[card ${c.id}, stage ${c.stage_idx + 1}, attempt ${Math.max(c.attempt, 1)}]` : "–"],
    ["CV worker touched", c.cv ? "yes (plum pin)" : "no"],
  ];
  const dl = h("dl", {}, ...rows.flatMap(([k, v]) => [h("dt", { text: k }), h("dd", { class: /\d/.test(v) ? "num" : null, text: v })]));
  openDrawer(`#${c.id}`, board.title(c.id), dl, opener);
}

function openList(colId, label, list, total) {
  let body;
  if (list) {
    body = h("ul", {}, ...list.map((c) => h("li", {}, h("button", {
      type: "button", on: { click: () => openCard(c.id, document.querySelector(`.card[data-id="${c.id}"]`)) },
    }, h("span", { class: "num", text: `#${c.id}` }), board.title(c.id)))));
  } else {
    const f = state.run.frames[state.i];
    body = h("p", { text: colId === "backlog"
      ? `${total} cards are waiting. Cards are pulled in number order, so the next ones are #${f.backlog.top.map((c) => c.id).join(", #")}.`
      : `${total} cards are done. The four most recent are on the board; the timeline CSV has every event.` });
  }
  openDrawer(`${total} cards`, label, body);
}

// ------------------------------------------------------------------ export
function fillExport(run) {
  const items = [
    ["summary", "Run summary", "one row: all final metrics"],
    ["timeline", "Timeline", "one row per event: CFD, WIP, live metrics"],
    ["stages", "Board topology", "stageId, stageName, wipLimit, seatCount"],
    ["workers", "Worker time", "hours per worker state"],
  ];
  $("export-list").replaceChildren(...items.map(([t, name, sub]) => h("li", {},
    h("a", { href: `/api/board/runs/${run.run_id}/csv?table=${t}`, download: "" }, name, h("small", { text: sub })))));
  $("export-btn").setAttribute("aria-disabled", "false");
}

// ------------------------------------------------------------------ wiring
async function init() {
  board.empty("Loading…");
  try {
    state.presets = await api("/api/board/presets");
  } catch (e) {
    $("form-error").textContent = `Could not load presets: ${e.message}`;
    return;
  }
  const P = state.presets;
  $("f-industry").replaceChildren(...P.industries.map((x) => h("option", { value: x.id, text: x.label })));
  $("f-rule").replaceChildren(...P.rule_sets.map((r) => h("option", { value: r, text: r })));
  $("f-cards").min = P.limits.cards[0]; $("f-cards").max = P.limits.cards[1];
  $("f-seed").min = 0;
  resetForm();
  $("setup-sub").textContent = `Pull system, closed batch, horizon ${P.horizon_h} h · Backlog and Done stay fixed`;
  $("cfd-dcfd").addEventListener("change", () => state.run && dash.render(state.i));
  let resizeT;
  new ResizeObserver(() => { clearTimeout(resizeT); resizeT = setTimeout(() => state.run && dash.render(state.i), 120); }).observe(document.querySelector(".dash"));
  initFolds();
  dash.idle();
  $("pb-play").disabled = false;
  $("status").textContent = "not started";

  $("f-industry").addEventListener("change", () => { $("f-cv").value = ""; loadPreset(industry().board_presets[0]); });
  $("f-cv").addEventListener("change", syncCvControls);
  for (const id of ["f-cards", "f-seed", "f-rule", "f-swarm"]) $(id).addEventListener("input", refreshChecks);
  $("sp-close").addEventListener("click", () => closeSeat());
  mountGlossary();
  $("gl-btn").addEventListener("click", () => ($("glossary").dataset.open === "true" ? closeGlossary() : openGlossary()));
  $("gl-close").addEventListener("click", closeGlossary);
  $("setup-form").addEventListener("submit", submit);
  $("preset-btn").addEventListener("click", resetForm);
  $("pb-play").addEventListener("click", () => (state.playing ? pause() : play()));
  $("pb-step").addEventListener("click", step);
  $("pb-reset").addEventListener("click", () => { pause(); show(0, false); });
  $("pb-scrub").addEventListener("input", (e) => { pause(); show(Number(e.target.value), false); });
  for (const b of document.querySelectorAll(".speed button")) {
    b.addEventListener("click", () => {
      state.speed = Number(b.dataset.speed);
      for (const x of document.querySelectorAll(".speed button")) x.setAttribute("aria-pressed", String(x === b));
    });
  }
  $("d-close").addEventListener("click", closeDrawer);
  $("export").addEventListener("toggle", () => {
    if ($("export").open && !state.run) $("export").open = false;
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      if ($("export").open) { $("export").open = false; $("export-btn").focus(); }
      if (state.seat) { closeSeat(); return; }
      if (closeGlossary()) return;
      closeDrawer();
      return;
    }
    if (e.key === "?" && !e.target.closest("input, select, textarea")) { e.preventDefault(); openGlossary(); return; }
    const typing = e.target.closest("input, select, textarea, summary, a, button");
    if (typing || !state.presets || e.ctrlKey || e.metaKey || e.altKey) return;
    if (!state.run && e.key !== " " && e.key !== "k") return;
    if (e.key === " " || e.key === "k") { e.preventDefault(); state.playing ? pause() : play(); }
    else if (e.key === "ArrowRight") { e.preventDefault(); step(); }
  });
  document.addEventListener("click", (e) => {
    if ($("export").open && !e.target.closest("#export")) $("export").open = false;
    if (state.seat && !e.target.closest("#seat-pop, .av")) closeSeat(false);
  });
  window.addEventListener("scroll", () => { if (state.seat) renderSeat(); }, { passive: true });
}

// ------------------------------------------------------------------ metric drawers
// Plain <details>; open/closed is remembered so a new seed or policy keeps the layout.
const FOLD_KEY = "proebezeit.folds.v1";

function initFolds() {
  const folds = [...document.querySelectorAll("details.fold")];
  let saved = {};
  try { saved = JSON.parse(localStorage.getItem(FOLD_KEY) || "{}"); } catch { saved = {}; }
  for (const d of folds) if (typeof saved[d.dataset.key] === "boolean") d.open = saved[d.dataset.key];
  const sync = () => {
    const all = folds.every((d) => d.open);
    $("expand-all").textContent = all ? "Collapse all" : "Expand all";
    $("expand-all").setAttribute("aria-pressed", String(all));
  };
  for (const d of folds) {
    d.addEventListener("toggle", () => {
      try { localStorage.setItem(FOLD_KEY, JSON.stringify(Object.fromEntries(folds.map((x) => [x.dataset.key, x.open])))); } catch { /* private mode */ }
      sync();
      if (d.open && state.run) dash.render(state.i); // charts measure their width only when visible
    });
  }
  $("expand-all").addEventListener("click", () => {
    const open = !folds.every((d) => d.open);
    for (const d of folds) d.open = open;
  });
  sync();
}

init();
