// Board lab: setup form -> POST /api/board/runs -> client-side playback of server frames.
import { h, icon, $ } from "./dom.js";
import { fmt1, fmt2, pct, int } from "./format.js";
import { Board } from "./board.js";
import { Dashboard } from "./dashboard.js";

const state = { presets: null, run: null, i: 0, playing: false, speed: 1, clock: 0, last: 0, opener: null };

// ------------------------------------------------------------------ api
async function api(path, options = {}) {
  const res = await fetch(path, { credentials: "same-origin", ...options });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(body.message || `Request failed (${res.status})`);
  return body;
}

// ------------------------------------------------------------------ setup form
function industry() {
  return state.presets.industries.find((x) => x.id === $("f-industry").value);
}

function numberInput(name, value, [min, max], label, disabled = false) {
  return h("input", { type: "number", name, value, min, max, step: 1, inputmode: "numeric", required: true,
    "aria-label": label, disabled });
}

function fillStageRows() {
  const ind = industry();
  const d = state.presets.defaults, L = state.presets.limits;
  const rows = ind.stages.map((st) => {
    const on = h("input", { type: "checkbox", name: "use", value: st.id, checked: st.is_default,
      "aria-label": `Use ${st.label}` });
    const tr = h("tr", { data: { stage: st.id, off: String(!st.is_default) } },
      h("td", {}, on),
      h("td", { class: "pos", text: String(st.position) }),
      h("td", { text: st.label }),
      h("td", {}, numberInput("wip", d.wip, L.wip, `${st.label} WIP limit`, !st.is_default)),
      h("td", {}, numberInput("workers", d.workers, L.workers, `${st.label} workers`, !st.is_default)),
      h("td", {}, numberInput("months", 0, L.months, `${st.label} demo CV months`, !st.is_default)),
    );
    on.addEventListener("change", () => {
      tr.dataset.off = String(!on.checked);
      for (const inp of tr.querySelectorAll("input[type=number]")) inp.disabled = !on.checked;
      fillCvSelect();
    });
    return tr;
  });
  $("stage-rows").replaceChildren(...rows);
  fillCvSelect();
}

function chosenStages() {
  return [...$("stage-rows").querySelectorAll("tr")]
    .filter((tr) => tr.querySelector("input[name=use]").checked)
    .map((tr) => ({
      stage_id: tr.dataset.stage,
      wip_limit: Number(tr.querySelector("input[name=wip]").value),
      workers: Number(tr.querySelector("input[name=workers]").value),
      demo_months: Number(tr.querySelector("input[name=months]").value),
    }));
}

function fillCvSelect() {
  const sel = $("f-cv");
  const prev = sel.value;
  const ind = industry();
  const ids = new Set(chosenStages().map((x) => x.stage_id));
  const opts = [h("option", { value: "", text: "None (synthetic seats only)" })];
  for (const st of ind.stages) if (ids.has(st.id)) opts.push(h("option", { value: st.id, text: st.label }));
  sel.replaceChildren(...opts);
  sel.value = ids.has(prev) ? prev : "";
  syncCvControls();
}

function syncCvControls() {
  const hasCv = $("f-cv").value !== "";
  $("f-rule").disabled = !hasCv;
  $("f-swarm").disabled = !hasCv;
  $("swarm-wrap").setAttribute("aria-disabled", String(!hasCv));
  if (!hasCv) $("f-swarm").checked = false;
  for (const inp of $("stage-rows").querySelectorAll("input[name=months]")) {
    const off = inp.closest("tr").dataset.off === "true";
    inp.disabled = off || !hasCv;
  }
}

function resetForm() {
  const d = state.presets.defaults;
  $("f-cards").value = d.cards;
  $("f-seed").value = d.seed;
  $("f-rule").value = d.rule_set;
  $("f-swarm").checked = false;
  fillStageRows();
  $("form-error").textContent = "";
}

function readRequest() {
  const L = state.presets.limits;
  const stages = chosenStages();
  const cards = Number($("f-cards").value), seed = Number($("f-seed").value);
  const errors = [];
  if (stages.length < L.stages[0] || stages.length > L.stages[1]) errors.push(`Choose ${L.stages[0]}–${L.stages[1]} stages.`);
  if (!Number.isInteger(cards) || cards < L.cards[0] || cards > L.cards[1]) errors.push(`Cards must be ${L.cards[0]}–${L.cards[1]}.`);
  if (!Number.isInteger(seed) || seed < 0) errors.push("Seed must be a whole number ≥ 0.");
  for (const st of stages) {
    if (!(st.wip_limit >= L.wip[0] && st.wip_limit <= L.wip[1])) errors.push(`WIP limits must be ${L.wip[0]}–${L.wip[1]}.`);
    if (!(st.workers >= L.workers[0] && st.workers <= L.workers[1])) errors.push(`Workers must be ${L.workers[0]}–${L.workers[1]}.`);
    if (!(st.demo_months >= L.months[0] && st.demo_months <= L.months[1])) errors.push(`Months must be ${L.months[0]}–${L.months[1]}.`);
  }
  const cv = $("f-cv").value || null;
  return {
    errors: [...new Set(errors)],
    body: { industry_id: $("f-industry").value, stages, cards, seed, cv_stage: cv,
      rule_set: $("f-rule").value, swarming: cv !== null && $("f-swarm").checked },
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
  try {
    const run = await api("/api/board/runs", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
    });
    run.titles = industry().titles;
    run.size_hours = industry().size_hours;
    loadRun(run, body);
  } catch (e) {
    $("form-error").textContent = e.message;
  } finally {
    $("board").classList.remove("busy");
    btn.disabled = false;
    btn.textContent = "Run simulation";
  }
}

// ------------------------------------------------------------------ playback
const board = new Board($("board"), { onCard: openCard, onMore: openList, onRemove: removeColumn, onAdd: addColumn });
const dash = new Dashboard();
let dashPending = false;

function setStageOnBoard(stageId, on) {
  const tr = $("stage-rows").querySelector(`tr[data-stage="${stageId}"]`);
  const box = tr.querySelector("input[name=use]");
  box.checked = on;
  box.dispatchEvent(new Event("change"));
}

function removeColumn(stageId) {
  if (chosenStages().length <= 1) return;
  setStageOnBoard(stageId, false);
  rerun();
}

function addColumn(stageId) {
  setStageOnBoard(stageId, true);
  rerun();
}

function rerun() {
  $("board").classList.add("busy");
  $("setup-form").requestSubmit();
}

function loadRun(run, req) {
  pause();
  state.run = run;
  state.i = 0;
  state.clock = 0;
  const ind = industry();
  $("title").textContent = `${ind.label} board${run.swarming ? " · swarming on" : ""}`;
  const cvText = run.cv ? `demo CV worker in ${run.columns.find((c) => c.id === run.cv.home).label} (${run.cv.rule_set})` : "all seats synthetic";
  $("meta").textContent = `${run.columns.length} stages · ${run.cards} cards · ${cvText}`;
  const onBoard = new Set(run.columns.map((c) => c.id));
  board.mount(run, ind.stages.filter((st) => !onBoard.has(st.id)));
  dash.mount(run);
  const scrub = $("pb-scrub");
  scrub.max = String(run.frames.length - 1);
  for (const id of ["pb-reset", "pb-play", "pb-step", "pb-scrub"]) $(id).disabled = false;
  fillExport(run);
  show(0, false);
  void req;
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
  $("status").textContent = `seed ${run.seed} · event ${state.i} / ${run.frames.length - 1}`;
  if (state.i === run.frames.length - 1) pause();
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
  if (!state.run) return;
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
  state.opener = opener || document.activeElement;
  $("d-kicker").textContent = kicker;
  $("d-title").textContent = title;
  $("d-body").replaceChildren(body);
  $("drawer").dataset.open = "true";
  $("d-close").focus();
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
    ["workers", "Worker time", "hours per worker state"],
  ];
  $("export-list").replaceChildren(...items.map(([t, name, sub]) => h("li", {},
    h("a", { href: `/api/board/runs/${run.run_id}/csv?table=${t}`, download: "" }, name, h("small", { text: sub })))));
  $("export-btn").setAttribute("aria-disabled", "false");
}

// ------------------------------------------------------------------ wiring
async function init() {
  board.empty("Loading the board…");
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
  $("setup-sub").textContent = `Pull system, closed batch, horizon ${P.horizon_h} h`;
  $("setup").open = false;
  $("cfd-dcfd").addEventListener("change", () => state.run && dash.render(state.i));
  let resizeT;
  new ResizeObserver(() => { clearTimeout(resizeT); resizeT = setTimeout(() => state.run && dash.render(state.i), 120); }).observe(document.querySelector(".dash"));
  setTimeout(() => $("setup-form").requestSubmit(), 0);

  $("f-industry").addEventListener("change", fillStageRows);
  $("f-cv").addEventListener("change", syncCvControls);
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
      closeDrawer();
      return;
    }
    const typing = e.target.closest("input, select, textarea, summary, a, button");
    if (typing || !state.run || e.ctrlKey || e.metaKey || e.altKey) return;
    if (e.key === " " || e.key === "k") { e.preventDefault(); state.playing ? pause() : play(); }
    else if (e.key === "ArrowRight") { e.preventDefault(); step(); }
  });
  document.addEventListener("click", (e) => {
    if ($("export").open && !e.target.closest("#export")) $("export").open = false;
  });
}

init();
