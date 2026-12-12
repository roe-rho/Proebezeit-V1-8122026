// CV intake + human review (docs/02 Screens 1-2, docs/04 §3-4). The server owns every number and
// check; this page renders them and sends decisions (enums) and highlights (offsets), never text.
import { h, $, clear } from "./dom.js";
import { api, ApiError } from "./http.js";
import { readSelection } from "./highlighter.js";

const ENTRY_TYPES = [["job", "Job"], ["education", "Education"], ["certificate", "Certificate"],
  ["project", "Project"], ["skills_list", "Skills list"], ["other", "Other"]];
const EMPLOYMENT = [["unknown", "Not stated"], ["full_time", "Full-time"], ["part_time", "Part-time"],
  ["internship", "Internship"], ["apprenticeship", "Apprenticeship"], ["freelance", "Freelance"]];
const TYPE_ICON = { job: "i-briefcase", education: "i-graduation-cap", certificate: "i-award",
  project: "i-wrench", skills_list: "i-list-checks", other: "i-file-text" };
const CHECKS = [["lines_exist", "lines in entry"], ["quote_found", "title found"],
  ["dates_parsed", "dates read"], ["category_in_db", "category known"]];
const PROBLEM = {
  E_VERIFY_RANGE: "A cited line is outside this entry or hidden. Highlight the right line.",
  E_VERIFY_QUOTE: "No title found. Highlight the job title and choose “Use as title”.",
  E_DATE_PARSE: "No dates found. Highlight the dates and choose “Use as dates”.",
  E_DATE_ORDER: "The end date is before the start date. Highlight the correct dates.",
  E_KEYWORD: "Category not backed by a keyword in the title: kept as unverified, never used for speed.",
  W_YEAR_ONLY: "Year only: rule applied (start = January, end = December). Please check.",
  W_CLIPPED: "End date after the reference date: counted up to the reference date.",
  W_NO_CATEGORY: "No role category: this job adds no stage months.",
  W_OVERLAP: "Overlaps another entry.",
};
const FLAG_TAG = {
  hidden_color: ["amber", "i-eye-off", "hidden text · never sent to the AI"],
  tiny: ["amber", "i-eye-off", "tiny text · never sent to the AI"],
  off_page: ["amber", "i-eye-off", "outside the page · never sent to the AI"],
  unusual_chars: ["amber", "i-shield-alert", "unusual characters"],
  personal: ["", "i-user-round-x", "personal · not stored"],
  self_rating: ["", "i-info", "self-description, not evidence"],
};
const CHAIN = [["gate", "File check"], ["text", "Read text"], ["cache", "Cache"], ["ai", "Extraction"],
  ["review", "Review"]];

const state = { status: null, cats: [], view: null, focus: null, pen: "", industry: "software", job: null };

// ------------------------------------------------------------------ helpers
const ico = (name, extra = "") => h("i", { class: `ico ${name} ${extra}`.trim(), "aria-hidden": "true" });
const ym = (p) => (p ? `${String(p[1]).padStart(2, "0")}/${p[0]}` : "?");
const lines = (p) => (p ? (p[0] === p[1] ? `line ${p[0]}` : `lines ${p[0]}–${p[1]}`) : "");
const factor = (milli) => `×${(milli / 1000).toFixed(2)}`;
const catById = (id) => state.cats.find((c) => c.id === id);

function toast(text) {
  const t = h("div", { class: "toast", role: "status" }, text);
  document.body.append(t);
  setTimeout(() => t.remove(), 3600);
}

function fail(e) {
  toast(e instanceof ApiError ? `${e.message} (${e.code})` : "Something went wrong.");
}

function select(options, value, props) {
  const sel = h("select", props);
  for (const [v, label] of options) sel.append(h("option", { value: v, selected: v === value }, label));
  return sel;
}

function ask(title, text, okLabel) {
  const d = $("confirm-dialog");
  $("cd-title").textContent = title;
  $("cd-text").textContent = text;
  $("cd-ok").textContent = okLabel;
  d.returnValue = "cancel";
  d.showModal();
  return new Promise((resolve) => d.addEventListener("close", () => resolve(d.returnValue === "ok"), { once: true }));
}

// ------------------------------------------------------------------ status + profiles
async function loadStatus() {
  state.status = await api("/api/intake/status");
  state.cats = state.status.categories;
  const m = state.status.model;
  const chip = $("ai-status");
  const ok = m.ollama_up && m.model_ok && m.digest_ok;
  chip.className = `status chip ${ok ? "ok" : "bad"}`;
  chip.lastChild.textContent = ok ? `local AI ready · ${m.tag}` : m.ollama_up ? "local AI: model missing" : "local AI not running";
  const eng = clear($("engines"));
  for (const e of state.status.engines) {
    const disabled = e.id === "ollama" && !ok;
    eng.append(h("label", {}, h("input", { type: "radio", name: "engine", value: e.id, disabled,
      checked: (e.id === "ollama" && ok) || (e.id === "rules" && !ok) }), e.label,
      disabled ? h("span", { class: "note" }, "· start Ollama to use it") : null));
  }
  $("ref-date").value = state.status.today;
  const sl = clear($("samples"));
  const names = { "sample_de.txt": "German CV (text)", "sample_en_injection.txt": "English CV with injection text",
    "sample_twocol_hidden.pdf": "Two-column PDF with hidden text" };
  for (const s of state.status.samples) {
    sl.append(h("button", { class: "btn small", type: "button", on: { click: () => startSample(s) } },
      ico("i-file-text"), names[s] || s));
  }
  const pen = clear($("pen"));
  pen.append(h("option", { value: "" }, "No pen (fix only)"));
  for (const c of state.cats) pen.append(h("option", { value: c.id }, c.label));
}

async function loadProfiles() {
  const list = clear($("profiles"));
  const rows = await api("/api/intake/profiles");
  if (!rows.length) {
    list.append(h("li", { class: "empty" }, "No sealed profiles yet."));
    return;
  }
  for (const p of rows) {
    const roles = p.roles.map((r) => {
      const c = catById(r);
      return h("span", { class: `cat pen-${c ? c.pen : ""}` }, `${c ? c.label : r} · ${p.months[r]} mo`);
    });
    list.append(h("li", {},
      h("div", { class: "wid" }, p.worker_id),
      h("div", { class: "roles" }, roles.length ? roles : h("span", { class: "help" }, "no counted roles")),
      h("div", { class: "meta" }, `${p.review_status === "CONFIRMED_WITH_EDIT" ? "edited by reviewer" : "unedited"} · sealed ${(p.sealed_at || "").replace("T", " ").replace("Z", " UTC")} · sha256 ${(p.sha256 || "").slice(0, 8)}…`)));
  }
}

// ------------------------------------------------------------------ upload
function options() {
  const fd = new FormData();
  const eng = document.querySelector('input[name="engine"]:checked');
  fd.append("engine", eng ? eng.value : "rules");
  fd.append("reference_date", $("ref-date").value);
  if ($("skip-cache").checked) fd.append("skip_cache", "1");
  return fd;
}

async function startUpload(file) {
  if (!file) return;
  const fd = options();
  fd.append("file", file, file.name);
  await startJob("/api/intake/cv", fd);
}

async function startSample(name) {
  await startJob(`/api/intake/sample/${encodeURIComponent(name)}`, options());
}

async function startJob(path, fd) {
  $("up-error").hidden = true;
  try {
    const { job_id } = await api(path, { method: "POST", form: fd });
    state.job = { id: job_id, t0: performance.now() };
    pollJob();
  } catch (e) {
    showUploadError(e);
  }
}

function showUploadError(e) {
  const el = $("up-error");
  el.textContent = e instanceof ApiError ? `${e.message} · ${e.code}` : "Upload failed.";
  el.hidden = false;
}

function renderChain(job) {
  const chain = $("chain");
  chain.hidden = false;
  clear(chain);
  const stage = { rules: "ai", verify: "ai" }[job.stage] || job.stage;
  const idx = CHAIN.findIndex(([k]) => k === stage);
  const secs = Math.round((performance.now() - state.job.t0) / 1000);
  CHAIN.forEach(([key, label], i) => {
    let st = i < idx ? "done" : i === idx ? "active" : "todo";
    if (job.state === "done") st = "done";
    if (job.state === "error" && i === Math.max(idx, 0)) st = "error";
    const iconName = st === "done" ? "i-circle-check" : st === "error" ? "i-circle-x" : st === "active" ? "i-clock" : "i-circle-dashed";
    let note = "";
    if (key === "ai" && st === "active" && job.total) note = `entry ${Math.min(job.done + 1, job.total)} of ${job.total} · ${secs} s`;
    else if (st === "active") note = `${secs} s`;
    if (key === "cache" && job.cache_hit) note = "hit · AI skipped";
    chain.append(h("li", { "data-state": st }, ico(iconName), h("span", {}, label, note ? h("small", {}, note) : null)));
  });
}

async function pollJob() {
  if (!state.job) return;
  try {
    const job = await api(`/api/intake/jobs/${state.job.id}`);
    renderChain(job);
    if (job.state === "running") {
      setTimeout(pollJob, 700);
      return;
    }
    if (job.state === "error") {
      showUploadError(new ApiError(job.error, job.message));
      state.job = null;
      return;
    }
    state.job = null;
    location.hash = `cv=${job.cv_id}`;
  } catch (e) {
    showUploadError(e);
  }
}

function wireUpload() {
  const drop = $("drop");
  $("browse").addEventListener("click", (ev) => { ev.stopPropagation(); $("file").click(); });
  drop.addEventListener("click", () => $("file").click());
  drop.addEventListener("keydown", (ev) => {
    if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); $("file").click(); }
  });
  $("file").addEventListener("change", () => startUpload($("file").files[0]));
  drop.addEventListener("dragover", (ev) => { ev.preventDefault(); drop.dataset.over = "true"; });
  drop.addEventListener("dragleave", () => { drop.dataset.over = "false"; });
  drop.addEventListener("drop", (ev) => {
    ev.preventDefault();
    drop.dataset.over = "false";
    startUpload(ev.dataTransfer.files[0]);
  });
  document.addEventListener("paste", (ev) => {
    if ($("view-upload").hidden) return;
    const item = [...(ev.clipboardData?.files || [])][0];
    if (item) startUpload(item);
  });
}

// ------------------------------------------------------------------ review: transcript
function entryAt(n) {
  const es = state.view.entries.filter((e) => e.line_start <= n && n <= e.line_end);
  return es.find((e) => e.status !== "rejected") || es[0] || null;
}

function renderTranscript() {
  const box = clear($("transcript"));
  const focus = state.view.entries.find((e) => e.entry_id === state.focus);
  const pen = focus && focus.category_pen ? `pen-${focus.category_pen}` : "pen-none";
  const inPair = (p, n) => p && p[0] <= n && n <= p[1];
  for (const ln of state.view.transcript.lines) {
    const e = entryAt(ln.n);
    const cls = ["nb-row"];
    if (ln.gap_before) cls.push("gap");
    if (ln.flags.includes("heading")) cls.push("heading");
    if (ln.flags.includes("personal")) cls.push("personal");
    if (ln.flags.some((f) => ["hidden_color", "tiny", "off_page", "unusual_chars"].includes(f))) cls.push("hidden");
    if (e) cls.push("in-entry", `st-${e.status}`);
    if (focus && focus.line_start <= ln.n && ln.n <= focus.line_end) {
      cls.push("focus");
      if (inPair(focus.title_lines, ln.n)) cls.push("cite-title", pen);
      if (inPair(focus.employer_lines, ln.n)) cls.push("cite-employer");
      if (inPair(focus.date_lines, ln.n)) cls.push("cite-dates");
    }
    const tags = ln.flags.filter((f) => FLAG_TAG[f]).map((f) => {
      const [tone, icon, text] = FLAG_TAG[f];
      return h("span", { class: `tag ${tone}`.trim() }, ico(icon), text);
    });
    box.append(h("div", { class: cls.join(" "), id: `ln-${ln.n}` },
      h("span", { class: "no" }, String(ln.n).padStart(2, "0")),
      h("span", { class: "br", "aria-hidden": "true" }),
      h("span", { class: "lt", "data-n": ln.n }, ln.text),
      h("span", { class: "tags" }, tags)));
  }
}

// ------------------------------------------------------------------ review: slips
async function act(entryId, body) {
  try {
    state.view = await api(`/api/intake/cv/${state.view.cv_id}/entries/${entryId}/action`, { method: "POST", json: body });
    renderReview();
    let next = entryId;
    if (body.action === "confirm" || body.action === "reject") { // keyboard review moves on
      const ids = state.view.entries.map((e) => e.entry_id);
      const after = [...ids.slice(ids.indexOf(entryId) + 1), ...ids.slice(0, ids.indexOf(entryId))];
      next = after.find((id) => state.view.entries.find((e) => e.entry_id === id).status === "proposed") || entryId;
      setFocus(next);
    }
    focusSlip(next);
  } catch (e) { fail(e); }
}

function slip(e) {
  const status = { proposed: ["proposed", "i-circle-dashed", "to decide"], confirmed: ["confirmed", "i-circle-check", "confirmed"],
    rejected: ["rejected", "i-circle-x", "rejected"] }[e.status];
  const blocked = e.blocking.length > 0;
  const datesLine = e.start_ym
    ? h("div", { class: "s-dates" }, ico("i-calendar"), ` ${ym(e.start_ym)} → ${e.ongoing ? "present" : ym(e.end_ym)}`,
        e.ongoing ? ` (counted to ${ym(e.end_ym)})` : "", " · ", h("span", { class: "months" }, `${e.months} month${e.months === 1 ? "" : "s"}`),
        e.entry_type === "job" ? "" : " · not counted (not a job)")
    : h("div", { class: "s-dates" }, ico("i-calendar"), " no dates");
  const cat = e.role_category_id
    ? h("span", { class: `cat pen-${e.category_pen} ${e.category_verified ? "" : "unverified"}`.trim(),
        title: e.category_verified ? "keyword found in the title" : "no keyword in the title: unverified" },
        e.category_label, e.category_verified ? "" : " · unverified")
    : h("span", { class: "help" }, "no category");
  const problems = [...e.error_codes.map((c) => ["err", c]), ...e.warnings.map((c) => ["warn", c])]
    .filter(([, c]) => PROBLEM[c] || c.startsWith("W_AI_FAILED"))
    .map(([tone, c]) => h("li", { class: tone }, ico(tone === "err" ? "i-circle-x" : "i-triangle-alert"),
      c.startsWith("W_AI_FAILED") ? `The AI answer was not usable (${c.split(":")[1]}); the rules proposed this entry.` : PROBLEM[c]));
  // a failed check is shown red only when it is a problem for this entry type (it has an error
  // code); otherwise it reads as "not applicable", e.g. no dates on a skills list
  const failing = { quote_found: ["E_VERIFY_QUOTE"], dates_parsed: ["E_DATE_PARSE", "E_DATE_ORDER"] };
  const checks = CHECKS.map(([k, label]) => {
    const ok = e.checks[k];
    const bad = !ok && (failing[k] ? failing[k].some((c) => e.error_codes.includes(c)) : true);
    const na = { quote_found: "no title (not needed)", dates_parsed: "no dates (not needed)" }[k];
    return h("li", { class: ok ? "ok" : bad ? "bad" : "na" }, ico(ok ? "i-check" : bad ? "i-x" : "i-circle-dashed"),
      ok || bad ? label : na);
  });
  const id = e.entry_id;
  const typeSel = select(ENTRY_TYPES, e.entry_type, { "aria-label": `Type of entry ${id}`, on: { change: (ev) => act(id, { action: "change_type", entry_type: ev.target.value }) } });
  const catSel = select([["none", "No category"], ...state.cats.map((c) => [c.id, c.label])], e.role_category_id || "none",
    { "aria-label": `Category of entry ${id}`, on: { change: (ev) => act(id, { action: "change_category", role_category_id: ev.target.value }) } });
  const empSel = select(EMPLOYMENT, e.employment_type, { "aria-label": `Employment of entry ${id}`, on: { change: (ev) => act(id, { action: "change_employment", employment_type: ev.target.value }) } });
  const actions = e.status === "proposed"
    ? [h("button", { class: "btn small primary", type: "button", disabled: blocked, title: blocked ? "Fix the problems first" : "",
          on: { click: () => act(id, { action: "confirm" }) } }, ico("i-check"), "Confirm"),
       h("button", { class: "btn small", type: "button", on: { click: () => act(id, { action: "reject" }) } }, ico("i-x"), "Reject entry")]
    : [h("button", { class: "btn small", type: "button", on: { click: () => act(id, { action: "reopen" }) } }, ico("i-rotate-ccw"), "Change decision")];
  const origin = { model: "proposed by the local AI", rules: "proposed by rules", reviewer: "added by you" }[e.origin];
  return h("li", { class: "slip", tabindex: "0", id: `slip-${id}`, "data-id": id, "data-status": e.status,
      "data-blocked": blocked && e.status === "proposed" ? "true" : "false", "aria-label": `Entry ${id}, ${status[2]}`,
      on: { focus: () => setFocus(id), click: () => setFocus(id) } },
    h("div", { class: "s-top" }, ico(TYPE_ICON[e.entry_type]), h("span", { class: "eid" }, id),
      h("button", { class: "s-lines", type: "button", on: { click: (ev) => { ev.stopPropagation(); setFocus(id); scrollToLine(e.line_start); } } },
        `◀ ${lines([e.line_start, e.line_end])}`),
      h("span", { class: `state ${status[0]}` }, ico(status[1]), status[2])),
    e.title_text
      ? h("div", { class: "s-title" }, e.title_text)
      : h("div", { class: "s-title missing" }, e.entry_type === "skills_list" ? "Skills list (never counted as experience)" : "No title"),
    e.employer_text && e.employer_text !== e.title_text ? h("div", { class: "s-employer" }, ico("i-building-2"), " ", e.employer_text) : null,
    datesLine,
    h("div", { class: "s-cat" }, cat),
    h("ul", { class: "checks", "aria-label": "Checks" }, checks),
    problems.length ? h("ul", { class: "problems" }, problems) : null,
    h("div", { class: "s-fields" },
      h("label", {}, "Type", typeSel), h("label", {}, "Category", catSel), h("label", {}, "Employment", empSel)),
    h("div", { class: "s-actions" }, actions, h("span", { class: "origin" }, `${origin}${e.edited ? " · edited" : ""}`)));
}

function renderSlips() {
  const ol = clear($("slips"));
  for (const e of state.view.entries) ol.append(slip(e));
  if (!state.view.entries.length) ol.append(h("li", { class: "empty" }, "No entries found. Highlight an entry in the CV and choose “Add as new entry”."));
  const n = state.view.entries.length;
  const decided = state.view.entries.filter((e) => e.status !== "proposed").length;
  $("sl-count").textContent = `${decided} of ${n} decided`;
}

function setFocus(id) {
  if (state.focus === id) return;
  state.focus = id;
  renderTranscript();
}

function focusSlip(id) {
  const el = $(`slip-${id}`);
  if (el) el.focus({ preventScroll: true });
}

function scrollToLine(n) {
  const row = $(`ln-${n}`);
  if (row) row.scrollIntoView({ block: "center", behavior: "auto" });
}

// ------------------------------------------------------------------ review: receipt
function receipt() {
  const v = state.view;
  const box = clear($("receipt"));
  const occ = Object.entries(v.matrix.occupations);
  box.append(h("h3", {}, "Documented experience (confirmed jobs only)"));
  if (occ.length) {
    const tb = h("tbody");
    for (const [id, m] of occ) {
      const c = catById(id);
      tb.append(h("tr", {}, h("td", {}, h("span", { class: `cat pen-${c ? c.pen : ""}` }, c ? c.label : id)),
        h("td", { class: "n" }, m.months), h("td", { class: "n" }, m.recency_months ?? "–"),
        h("td", { class: "dots", title: `evidence level ${m.evidence_level} of 3` }, "●".repeat(m.evidence_level) + "○".repeat(3 - m.evidence_level)),
        h("td", { class: "n" }, m.corroboration_count)));
    }
    box.append(h("table", {}, h("thead", {}, h("tr", {}, h("th", {}, "Role"), h("th", {}, "Months"),
      h("th", {}, "Months since"), h("th", {}, "Evidence"), h("th", {}, "Entries naming it"))), tb));
    box.append(h("p", { class: "rule" }, `Variety: ${v.matrix.variety_count} role${v.matrix.variety_count === 1 ? "" : "s"} · concentration (HHI) ${(v.matrix.variety_hhi_ppm / 1e6).toFixed(2)} (1.00 = one role)`));
  } else {
    box.append(h("p", { class: "help" }, "Nothing counted yet: confirm job entries with a verified category."));
  }
  if (v.matrix.unverified.length) {
    const labels = v.matrix.unverified.map((u) => {
      const [kind, ref] = u.split(":");
      if (kind === "category") return `${(catById(ref) || {}).label || ref} (category without keyword)`;
      if (kind === "undated") return `${ref}: job without dates`;
      return `${ref}: skills list (self-described)`;
    });
    box.append(h("div", { class: "unverified" }, h("strong", {}, "Unverified · not used for speed: "), labels.join(" · ")));
  }
  // stage fits per industry
  box.append(h("h3", {}, "Stage fit on the board (rule set mild-v1)"));
  const tabs = h("div", { class: "ind-tabs", role: "tablist", "aria-label": "Industry" });
  for (const ind of v.stages) {
    tabs.append(h("button", { type: "button", role: "tab", "aria-selected": String(ind.industry_id === state.industry),
      on: { click: () => { state.industry = ind.industry_id; receipt(); } } },
      `${ind.label} · ${ind.eligible} of ${ind.total}`));
  }
  box.append(tabs);
  const ind = v.stages.find((i) => i.industry_id === state.industry) || v.stages[0];
  const tb = h("tbody");
  for (const st of ind.stages) {
    tb.append(h("tr", {}, h("td", {}, h("span", { class: `cat pen-${st.pen}` }, st.label), st.is_default ? h("span", { class: "help" }, " · default board") : null),
      h("td", { class: "n" }, st.months), h("td", { class: `st-${st.status}` }, st.status.toLowerCase()),
      h("td", { class: "n" }, factor(st.factor_milli["mild-v1"]))));
  }
  box.append(h("table", {}, h("thead", {}, h("tr", {}, h("th", {}, "Stage"), h("th", {}, "Months"), h("th", {}, "Status"), h("th", {}, "Speed factor"))), tb));
  box.append(h("p", { class: "rule" }, "Speed factor: below 1 = faster than base. Eligible needs at least 3 months; no evidence = novice ×1.25. A setting of the simulation, not a judgement of the person."));
}

// ------------------------------------------------------------------ review: whole page
function renderReview() {
  const v = state.view;
  const ex = v.extractor;
  $("rv-title").textContent = v.sealed ? "Sealed profile" : "Review CV";
  $("rv-meta").textContent = `${ex.name === "rules" ? "rules only (no AI)" : ex.model_tag}${ex.cache_hit ? " · from cache" : ""} · ${v.transcript.word_count} words · ${v.transcript.source} · reference date ${v.reference_date}`;
  const att = $("attention");
  att.hidden = v.attention_lines.length === 0;
  att.dataset.ack = String(v.acknowledged);
  $("attention-text").textContent = v.acknowledged
    ? `You acknowledged ${v.attention_lines.length} line(s) of hidden or unusual text (lines ${v.attention_lines.join(", ")}). They were never sent to the AI.`
    : `This CV contains ${v.attention_lines.length} line(s) of hidden or unusual text (lines ${v.attention_lines.join(", ")}). They are marked in amber, shown only to you and never sent to the AI. Read them before sealing.`;
  $("ack").hidden = v.acknowledged;
  renderTranscript();
  renderSlips();
  receipt();
  const stamp = $("stamp");
  stamp.dataset.sealed = String(!!v.sealed);
  stamp.textContent = v.sealed ? `SEALED · ${v.sealed.worker_id} · sha256 ${v.sealed.sha256.slice(0, 6)}…${v.sealed.sha256.slice(-4)}` : "NOT YET SEALED";
  const blockers = v.blockers.filter((b) => b !== "sealed").map((b) => {
    if (b.startsWith("undecided:")) return `${b.split(":")[1]} entr${b.split(":")[1] === "1" ? "y" : "ies"} still to decide`;
    if (b === "hidden_text_not_acknowledged") return "acknowledge the hidden text";
    return b;
  });
  $("blockers").textContent = v.sealed ? `Sealed ${v.sealed.sealed_at.replace("T", " ").replace("Z", " UTC")} · ${v.review_status === "CONFIRMED_WITH_EDIT" ? "edited" : "unedited"}`
    : blockers.length ? `Before sealing: ${blockers.join(" · ")}` : `Ready · ${v.review_status === "CONFIRMED_WITH_EDIT" ? "with your edits" : "no edits"}`;
  $("seal").disabled = !!v.sealed || blockers.length > 0;
  $("seal").hidden = !!v.sealed;
  $("reject-cv").hidden = !!v.sealed;
  renderExport();
}

function renderExport() {
  const list = clear($("export-list"));
  const v = state.view;
  $("export-btn").setAttribute("aria-disabled", String(!v));
  if (!v) return;
  const items = [["entries.csv", "Entries", "line ranges, types, months · no CV text"],
    ["matrix.csv", "Profile matrix", "months, recency, evidence"],
    ["stage_fits.csv", "Stage fits", "all industries and rule sets"],
    ["audit.jsonl", "Audit log", "hash-chained, codes and line numbers only"]];
  for (const [file, label, note] of items) {
    list.append(h("li", {}, h("a", { href: `/api/intake/cv/${v.cv_id}/export/${file}`, download: file },
      label, h("small", {}, note))));
  }
}

async function loadReview(cvId) {
  try {
    state.view = await api(`/api/intake/cv/${cvId}`);
  } catch (e) {
    fail(e);
    location.hash = "";
    return;
  }
  $("view-upload").hidden = true;
  $("view-review").hidden = false;
  const first = state.view.entries.find((e) => e.status === "proposed") || state.view.entries[0];
  state.focus = first ? first.entry_id : null;
  renderReview();
}

// ------------------------------------------------------------------ highlight popover
function closePop() {
  $("hl-pop").hidden = true;
}

function openPop(sel) {
  const v = state.view;
  if (!v || v.sealed) return;
  const pop = $("hl-pop");
  const acts = clear($("hl-actions"));
  const range = { line_start: sel.line_start, line_end: sel.line_end, start_utf16: sel.start_utf16, end_utf16: sel.end_utf16 };
  const focus = v.entries.find((e) => e.entry_id === state.focus);
  const pen = $("pen").value || null;
  $("hl-what").textContent = `“${sel.preview}” · ${lines([sel.line_start, sel.line_end])}`;
  const send = async (path, json) => {
    closePop();
    try {
      state.view = await api(path, { method: "POST", json });
      window.getSelection().removeAllRanges();
      renderReview();
    } catch (e) { fail(e); }
  };
  if (focus && focus.status !== "rejected") {
    const inside = focus.line_start <= sel.line_start && sel.line_end <= focus.line_end;
    const base = `/api/intake/cv/${v.cv_id}/entries/${focus.entry_id}/fix`;
    if (inside) {
      const penLabel = pen ? ` · ${catById(pen).label}` : "";
      acts.append(h("button", { class: "btn", type: "button", on: { click: () => send(base, { field: "title", highlight: range, role_category_id: pen }) } }, `Use as title of ${focus.entry_id}${penLabel}`));
      acts.append(h("button", { class: "btn", type: "button", on: { click: () => send(base, { field: "employer", highlight: range }) } }, `Use as employer of ${focus.entry_id}`));
      acts.append(h("button", { class: "btn", type: "button", on: { click: () => send(base, { field: "dates", highlight: range }) } }, `Use as dates of ${focus.entry_id}`));
    }
    acts.append(h("button", { class: "btn", type: "button", on: { click: () => send(base, { field: "whole_entry", highlight: range }) } }, `Make ${lines([sel.line_start, sel.line_end])} the lines of ${focus.entry_id}`));
  }
  acts.append(h("button", { class: "btn", type: "button", on: { click: () => send(`/api/intake/cv/${v.cv_id}/entries`, { highlight: range, entry_type: "job", role_category_id: pen }) } }, ico("i-plus"), "Add as new job entry"));
  pop.hidden = false;
  const r = sel.rect;
  pop.style.left = `${Math.min(window.scrollX + r.left, window.scrollX + document.documentElement.clientWidth - 320)}px`;
  pop.style.top = `${window.scrollY + r.bottom + 8}px`;
  acts.firstChild.focus();
}

function wireReview() {
  const tr = $("transcript");
  const onSelect = () => {
    const sel = readSelection(tr);
    if (sel) openPop(sel);
  };
  tr.addEventListener("mouseup", () => setTimeout(onSelect, 0));
  tr.addEventListener("keyup", (ev) => { if (ev.shiftKey) onSelect(); });
  $("hl-cancel").addEventListener("click", closePop);
  document.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape" && !$("hl-pop").hidden) { closePop(); tr.focus(); }
  });
  document.addEventListener("mousedown", (ev) => {
    if (!$("hl-pop").hidden && !$("hl-pop").contains(ev.target) && !tr.contains(ev.target)) closePop();
  });
  $("slips").addEventListener("keydown", (ev) => {
    if (!ev.target.classList.contains("slip")) return;
    if (ev.key === "Enter") { // confirm the focused entry; blocked or decided entries ignore it
      const e = state.view.entries.find((x) => x.entry_id === ev.target.dataset.id);
      if (e && e.status === "proposed" && !e.blocking.length) {
        ev.preventDefault();
        act(e.entry_id, { action: "confirm" });
      }
      return;
    }
    if (!["ArrowDown", "ArrowUp"].includes(ev.key)) return;
    ev.preventDefault();
    const sib = ev.key === "ArrowDown" ? ev.target.nextElementSibling : ev.target.previousElementSibling;
    if (sib && sib.classList.contains("slip")) sib.focus();
  });
  $("pen").addEventListener("change", () => { state.pen = $("pen").value; });
  $("ack").addEventListener("click", async () => {
    try {
      state.view = await api(`/api/intake/cv/${state.view.cv_id}/acknowledge`, { method: "POST", json: {} });
      renderReview();
    } catch (e) { fail(e); }
  });
  $("seal").addEventListener("click", async () => {
    const ok = await ask("Seal this profile?", "The profile is fixed after sealing and gets a SHA-256 seal. Only months, evidence and stage fits go to the simulation; no CV text.", "Seal profile");
    if (!ok) return;
    try {
      state.view = await api(`/api/intake/cv/${state.view.cv_id}/seal`, { method: "POST", json: {} });
      renderReview();
      toast(`Sealed as ${state.view.sealed.worker_id}`);
    } catch (e) { fail(e); }
  });
  $("reject-cv").addEventListener("click", async () => {
    const ok = await ask("Reject this CV?", "The transcript, the entries and the audit log of this CV are deleted. Nothing is kept or cached.", "Reject CV");
    if (!ok) return;
    try {
      await api(`/api/intake/cv/${state.view.cv_id}/reject`, { method: "POST", json: {} });
      toast("CV rejected · nothing was kept");
      location.hash = "";
    } catch (e) { fail(e); }
  });
  $("back").addEventListener("click", () => { location.hash = ""; });
}

// ------------------------------------------------------------------ routing (hash: never sent to the server)
function route() {
  closePop();
  const m = /^#cv=([0-9a-f-]{36})$/.exec(location.hash);
  if (m) {
    loadReview(m[1]);
  } else {
    state.view = null;
    renderExport();
    $("view-review").hidden = true;
    $("view-upload").hidden = false;
    $("chain").hidden = true;
    loadProfiles().catch(fail);
  }
}

async function main() {
  wireUpload();
  wireReview();
  try {
    await loadStatus();
  } catch (e) { fail(e); }
  window.addEventListener("hashchange", route);
  route();
}

main();
